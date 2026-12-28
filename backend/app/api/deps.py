"""Authentication and RBAC FastAPI dependencies."""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security import Role, decode_access_token, has_role
from app.db.models import User
from app.db.session import get_db


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthenticationError("Missing Bearer authentication token.")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    user_id = payload.get("uid")
    user = db.get(User, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        raise AuthenticationError("User account not found or disabled.")
    return user


def require_role(required: Role) -> Callable[[User], User]:
    def _checker(user: User = Depends(get_current_user)) -> User:
        if not has_role(user.role, required):
            raise PermissionDeniedError(
                f"Role '{user.role}' cannot perform this action (requires '{required.value}')."
            )
        return user

    return _checker
