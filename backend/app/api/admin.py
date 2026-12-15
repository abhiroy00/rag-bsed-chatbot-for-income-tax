from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import AuditLog, Role, TaxConfiguration, UsageRecord, User, UserFeedback
from ..security import audit, rate_limit, require_roles

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(rate_limit)])
super_admin = require_roles()          # SUPER_ADMIN always passes
staff = require_roles(Role.ADMIN)


@router.get("/users")
def users(user: User = Depends(staff), db: Session = Depends(get_db)):
    return [{"id": u.id, "email": u.email, "role": u.role.value, "is_active": u.is_active, "org_id": u.org_id}
            for u in db.query(User).order_by(User.created_at)]


class RoleIn(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


@router.patch("/users/{uid}")
def update_user(uid: str, body: RoleIn, request: Request, actor: User = Depends(super_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if body.role is not None:
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
    db.commit()
    audit(db, actor, "user_update", uid, body.model_dump(mode="json"), request)
    return {"id": u.id, "role": u.role.value, "is_active": u.is_active}


@router.get("/audit-logs")
def audit_logs(user: User = Depends(super_admin), db: Session = Depends(get_db)):
    return [{"at": a.created_at, "user": a.user_id, "action": a.action, "target": a.target, "ip": a.ip}
            for a in db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200)]


@router.get("/analytics")
def analytics(user: User = Depends(super_admin), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=30)
    q = db.query(UsageRecord.kind, func.count()).filter(UsageRecord.created_at >= since).group_by(UsageRecord.kind)
    fb = dict(db.query(UserFeedback.rating, func.count()).group_by(UserFeedback.rating).all())
    return {"usage_30d": dict(q.all()), "users": db.query(User).count(), "feedback": {"up": fb.get(1, 0), "down": fb.get(-1, 0)}}


class TaxConfigIn(BaseModel):
    tax_year: str
    config: dict
    source_reference: str
    verified: bool = False


@router.post("/tax-configs", status_code=201)
def add_tax_config(body: TaxConfigIn, request: Request, user: User = Depends(super_admin), db: Session = Depends(get_db)):
    """Stores a new tax configuration. Only a super admin may mark it verified (after checking official sources)."""
    ver = db.query(TaxConfiguration).filter_by(tax_year=body.tax_year).count() + 1
    row = TaxConfiguration(tax_year=body.tax_year, version=ver, config=body.config,
                           source_reference=body.source_reference, verified=body.verified,
                           verified_by=user.id if body.verified else None)
    db.add(row); db.commit()
    audit(db, user, "tax_config_add", row.id, {"tax_year": body.tax_year, "verified": body.verified}, request)
    return {"id": row.id, "version": ver, "verified": row.verified}


@router.get("/tax-configs")
def list_tax_configs(user: User = Depends(staff), db: Session = Depends(get_db)):
    return [{"id": r.id, "tax_year": r.tax_year, "version": r.version, "verified": r.verified,
             "source_reference": r.source_reference, "created_at": r.created_at}
            for r in db.query(TaxConfiguration).order_by(TaxConfiguration.tax_year.desc(), TaxConfiguration.version.desc())]


@router.post("/tax-configs/{cid}/verify")
def verify_tax_config(cid: str, request: Request, user: User = Depends(super_admin), db: Session = Depends(get_db)):
    r = db.get(TaxConfiguration, cid)
    if not r:
        raise HTTPException(404, "Not found")
    if not r.source_reference.strip():
        raise HTTPException(422, "Cannot verify a configuration without an official source reference")
    r.verified, r.verified_by = True, user.id
    db.commit()
    audit(db, user, "tax_config_verify", cid, request=request)
    return {"id": r.id, "verified": True}


@router.get("/settings")
def settings(user: User = Depends(staff), db: Session = Depends(get_db)):
    """Non-secret runtime configuration for the settings screen."""
    from ..config import get_settings
    s = get_settings()
    return {"env": s.app_env, "llm": {"provider": "apisfreellm", "base_url": s.apisfreellm_base_url,
            "model": s.apisfreellm_model, "api_key_set": bool(s.apisfreellm_api_key), "timeout_s": s.llm_timeout_seconds,
            "max_retries": s.llm_max_retries}, "embedding_model": s.embedding_model,
            "rag": {"min_relevance": s.min_relevance_score, "top_k": s.retrieval_top_k, "context_sources": s.context_top_n},
            "limits": {"max_upload_mb": s.max_upload_mb, "rate_limit_per_minute": s.rate_limit_per_minute},
            "jwt_secret_is_default": s.jwt_secret == "CHANGE-ME-IN-PRODUCTION"}
