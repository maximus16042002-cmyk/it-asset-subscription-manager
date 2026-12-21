"""FastAPI dependencies for login and roles.

    CurrentUser   any signed-in, active user (Admin or Viewer)  -> read endpoints
    AdminUser     signed-in, active Admin                       -> create / change endpoints

Routers use them like:
    router = APIRouter(dependencies=[Depends(get_current_user)])   # whole router needs login
    @router.post(..., dependencies=[Depends(require_admin)])       # this action needs Admin
"""
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import UserRole
from app.errors import forbidden, is_valid_id, unauthorized
from app.models import User
from app.security import decode_access_token

# auto_error=False: we raise our own 401 in the usual JSON error format.
_bearer = HTTPBearer(auto_error=False, description="Paste the access_token from POST /auth/login")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None:
        raise unauthorized("Please sign in")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise unauthorized("Your session has expired. Please sign in again.") from None
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise unauthorized("Invalid login token. Please sign in again.") from None

    user = db.get(User, user_id) if is_valid_id(user_id) else None
    if user is None or not user.is_active:
        raise unauthorized("This account is not active. Please sign in again.")
    return user


def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != UserRole.ADMIN.value:
        raise forbidden("Only an Admin can make changes. Your account is read-only (Viewer).")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]

# Shorthand for router / decorator `dependencies=[...]` lists.
LOGIN = [Depends(get_current_user)]
ADMIN = [Depends(require_admin)]
