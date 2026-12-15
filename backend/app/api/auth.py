from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import Role, User
from ..security import (audit, auth_rate_limit, create_token, current_user, hash_password, verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(default="", max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role.value, "org_id": u.org_id}


@router.post("/register", status_code=201, dependencies=[Depends(auth_rate_limit)])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    first = db.query(User).count() == 0  # bootstrap: first account becomes super admin
    u = User(email=body.email.lower(), password_hash=hash_password(body.password), full_name=body.full_name,
             role=Role.SUPER_ADMIN if first else Role.USER)
    db.add(u); db.commit()
    audit(db, u, "register", u.id, request=request)
    return {"user": user_out(u), "token": create_token(u)}


@router.post("/login", dependencies=[Depends(auth_rate_limit)])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    u = db.query(User).filter_by(email=body.email.lower()).first()
    if not u or not u.is_active or not verify_password(body.password, u.password_hash):
        audit(db, None, "login_failed", body.email.lower(), request=request)
        raise HTTPException(401, "Invalid credentials")
    audit(db, u, "login", u.id, request=request)
    return {"user": user_out(u), "token": create_token(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
