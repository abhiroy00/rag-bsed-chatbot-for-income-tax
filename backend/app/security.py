import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from .models import AuditLog, Role, User

bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.jwt_expire_minutes)
    return jwt.encode({"sub": user.id, "role": user.role.value, "exp": exp}, s.jwt_secret, algorithm=s.jwt_algorithm)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    s = get_settings()
    try:
        payload = jwt.decode(creds.credentials, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.get(User, payload["sub"])  # role is re-read from DB, never trusted from the token
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User inactive or not found")
    return user


def require_roles(*roles: Role):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles and user.role != Role.SUPER_ADMIN:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return user
    return dep


def audit(db: Session, user: User | None, action: str, target: str = "", detail: dict | None = None, request: Request | None = None):
    db.add(AuditLog(user_id=user.id if user else None, action=action, target=target, detail=detail or {},
                    ip=request.client.host if request and request.client else None))
    db.commit()


class RateLimiter:
    """In-memory sliding window per client IP. Use Redis-backed limiting when running multiple workers."""
    def __init__(self, per_minute: int | None = None):
        self.per_minute, self.hits = per_minute, defaultdict(deque)

    def __call__(self, request: Request):
        limit = self.per_minute or get_settings().rate_limit_per_minute
        key, now = request.client.host if request.client else "?", time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded")
        q.append(now)


rate_limit = RateLimiter()
auth_rate_limit = RateLimiter(10)  # brute-force protection on login/register
