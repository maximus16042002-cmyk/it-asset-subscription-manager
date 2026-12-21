from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentUser
from app.schemas.user import LoginRequest, TokenResponse, UserOut
from app.services import users as service

router = APIRouter(prefix="/auth", tags=["Login"])


@router.post("/login", response_model=TokenResponse,
             summary="Sign in with username + password; returns a Bearer token")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return service.login(db, payload.username, payload.password)


@router.get("/me", response_model=UserOut, summary="The signed-in user (checks that the token is still valid)")
def me(user: CurrentUser):
    return user
