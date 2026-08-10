from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from marketing_agent.infrastructure.auth.service import (
    AuthenticatedUser,
    AuthenticationError,
    AuthenticationService,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
auth_service = AuthenticationService()


class SignupRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=8, max_length=200)
    organization: str = Field(default="", max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class UpdateProfileRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    organization: str = Field(default="", max_length=200)
    job_title: str = Field(default="", max_length=160)
    bio: str = Field(default="", max_length=600)
    avatar_color: str = Field(default="#56CBB3", min_length=7, max_length=7)


def bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return authorization[7:].strip()


def require_user(token: str = Depends(bearer_token)) -> AuthenticatedUser:
    user = auth_service.user_for_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Your session has expired. Sign in again.")
    return user


@router.post("/signup", status_code=201)
def signup(request: SignupRequest) -> dict:
    try:
        token, user = auth_service.signup(**request.model_dump())
    except AuthenticationError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"token": token, "user": serialize_user(user)}


@router.post("/login")
def login(request: LoginRequest) -> dict:
    try:
        token, user = auth_service.login(**request.model_dump())
    except AuthenticationError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    return {"token": token, "user": serialize_user(user)}


@router.get("/me")
def current_user(user: AuthenticatedUser = Depends(require_user)) -> dict:
    return serialize_user(user)


@router.patch("/profile")
def update_profile(
    request: UpdateProfileRequest,
    user: AuthenticatedUser = Depends(require_user),
) -> dict:
    try:
        updated = auth_service.update_profile(user.id, **request.model_dump())
    except AuthenticationError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return serialize_user(updated)


@router.post("/logout", status_code=204)
def logout(token: str = Depends(bearer_token)) -> None:
    auth_service.logout(token)


def serialize_user(user: AuthenticatedUser) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "organization": user.organization,
        "job_title": user.job_title,
        "bio": user.bio,
        "avatar_color": user.avatar_color,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }
