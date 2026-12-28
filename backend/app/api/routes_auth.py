"""Authentication & RBAC user management routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.errors import AuthenticationError, ValidationError
from app.core.security import Role, create_access_token, hash_password, verify_password
from app.db.models import AuditLog, User
from app.db.session import get_db
from app.schemas.api import (
    LoginRequest,
    PasswordChangeRequest,
    TokenResponse,
    UserCreateRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user_out(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        username=u.username,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        last_login_at=u.last_login_at,
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.username == body.username.strip()))
    ip = request.client.host if request.client else ""
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        db.add(
            AuditLog(
                actor=body.username.strip()[:80],
                actor_role="anonymous",
                action="auth.login_failed",
                resource_type="user",
                status="denied",
                ip_address=ip,
            )
        )
        db.commit()
        raise AuthenticationError("Invalid username or password.")

    user.last_login_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            status="ok",
            ip_address=ip,
        )
    )
    db.commit()
    token, expires_in = create_access_token(user.username, user.role, user.id)
    return TokenResponse(access_token=token, expires_in=expires_in, user=_user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return _user_out(user)


@router.post("/change-password")
def change_password(
    body: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_password(body.current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role,
            action="auth.password_changed",
            resource_type="user",
            resource_id=str(user.id),
            status="ok",
        )
    )
    db.commit()
    return {"updated": True}


@router.get("/users", response_model=list[UserOut])
def list_users(_admin: User = Depends(require_role(Role.ADMIN)), db: Session = Depends(get_db)) -> list[UserOut]:
    users = list(db.scalars(select(User).order_by(User.id)).all())
    return [_user_out(u) for u in users]


@router.post("/users", response_model=UserOut)
def create_user(
    body: UserCreateRequest,
    admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> UserOut:
    username = body.username.strip()
    existing = db.scalar(select(User).where(User.username == username))
    if existing is not None:
        raise ValidationError(f"User '{username}' already exists.")
    u = User(
        username=username,
        password_hash=hash_password(body.password),
        role=body.role,
        is_active=True,
    )
    db.add(u)
    db.add(
        AuditLog(
            actor=admin.username,
            actor_role=admin.role,
            action="auth.user_created",
            resource_type="user",
            resource_id=username,
            status="ok",
            details_json={"role": body.role},
        )
    )
    db.commit()
    db.refresh(u)
    return _user_out(u)
