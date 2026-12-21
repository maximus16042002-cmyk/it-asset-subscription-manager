"""User management. Every endpoint here is Admin-only."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import AdminUser, require_admin
from app.schemas.common import ListResponse
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services import users as service

router = APIRouter(prefix="/users", tags=["Users (Admin only)"], dependencies=[Depends(require_admin)])


@router.get("", response_model=ListResponse[UserOut], summary="List all users")
def list_users(db: Session = Depends(get_db)):
    items = service.list_users(db)
    return {"items": items, "count": len(items)}


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="Create a user")
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    return service.create_user(db, payload)


@router.patch("/{user_id}", response_model=UserOut,
              summary="Change name, role or active flag, or reset the password")
def update_user(user_id: int, payload: UserUpdate, admin: AdminUser, db: Session = Depends(get_db)):
    return service.update_user(db, user_id, payload, admin)
