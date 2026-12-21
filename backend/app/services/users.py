"""Login and user management."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import UserRole
from app.errors import conflict, is_valid_id, not_found, reject_nulls, unauthorized
from app.models import User
from app.schemas.user import UserCreate, UserUpdate
from app.security import burn_time_for_unknown_user, create_access_token, hash_password, verify_password


def login(db: Session, username: str, password: str) -> dict:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        burn_time_for_unknown_user(password)
        raise unauthorized("Wrong username or password")
    if not verify_password(password, user.password_hash):
        raise unauthorized("Wrong username or password")
    # Checked after the password, so a wrong password never reveals that an account exists.
    if not user.is_active:
        raise unauthorized("This account has been deactivated. Ask an Admin to re-enable it.")
    token, lifetime = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "expires_in": lifetime, "user": user}


def get_user_or_404(db: Session, user_pk: int) -> User:
    user = db.get(User, user_pk) if is_valid_id(user_pk) else None
    if user is None:
        raise not_found("User", user_pk)
    return user


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.username)))


def create_user(db: Session, payload: UserCreate) -> User:
    if db.scalar(select(User.id).where(User.username == payload.username)):
        raise conflict(f"Username '{payload.username}' is already taken", "username")
    user = User(username=payload.username, full_name=payload.full_name,
                password_hash=hash_password(payload.password), role=payload.role.value, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _active_admin_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User)
                     .where(User.role == UserRole.ADMIN.value, User.is_active.is_(True))) or 0


def update_user(db: Session, user_pk: int, payload: UserUpdate, acting_user: User) -> User:
    user = get_user_or_404(db, user_pk)
    changes = payload.model_dump(exclude_unset=True)
    reject_nulls(changes, nullable=())

    loses_admin = user.role == UserRole.ADMIN.value and user.is_active and (
        changes.get("role", UserRole.ADMIN) != UserRole.ADMIN or changes.get("is_active", True) is False)
    if loses_admin:
        # Guard rails so nobody can lock everyone out of the admin screens.
        if user.id == acting_user.id:
            raise conflict("You cannot remove your own Admin access or deactivate yourself", "role")
        if _active_admin_count(db) <= 1:
            raise conflict("At least one active Admin must remain", "role")

    if "password" in changes:
        user.password_hash = hash_password(changes.pop("password"))
    if "role" in changes:
        changes["role"] = changes["role"].value
    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user
