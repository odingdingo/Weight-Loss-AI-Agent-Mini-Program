from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.domains.profile.models import User
from app.domains.profile.schemas import (
    ProfileAvatarUploadPolicyRequest,
    ProfileAvatarUploadPolicyResponse,
    UserCreate,
    UserRead,
    UserUpdate,
)
from app.domains.profile.service import UserService

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.post("/users", response_model=UserRead)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    return UserService(db).create_user(payload)


@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserRead)
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return UserService(db).update_user(current_user.id, payload)


@router.post("/me/avatar-upload-policy", response_model=ProfileAvatarUploadPolicyResponse)
def create_my_avatar_upload_policy(
    payload: ProfileAvatarUploadPolicyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return UserService(db).build_avatar_upload_policy(current_user.id, payload)


@router.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    return UserService(db).get_user(user_id)


@router.put("/users/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)):
    return UserService(db).update_user(user_id, payload)


@router.get("/users", response_model=list[UserRead])
def list_users(limit: int = 50, db: Session = Depends(get_db)):
    return UserService(db).list_users(limit)
