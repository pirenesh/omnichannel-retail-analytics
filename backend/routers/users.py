from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from backend.database.database import get_db
from backend.models.user import User, RoleEnum
from backend.schemas.user import UserResponse
from backend.utils.auth import get_current_active_user, require_role

router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)

@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_active_user)):
    return current_user

@router.get("/", response_model=List[UserResponse])
def read_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: User = Depends(require_role([RoleEnum.admin]))):
    users = db.query(User).offset(skip).limit(limit).all()
    return users
