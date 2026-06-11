"""Users Router"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.models import User
from schemas.schemas import UserResponse, UserUpdate
from services.auth_service import get_current_user, hash_password

router = APIRouter()


@router.get("/me", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse)
def update_profile(
    data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if data.name:
        current_user.name = data.name
    if data.password:
        current_user.hashed_password = hash_password(data.password)
    db.commit()
    db.refresh(current_user)
    return current_user
