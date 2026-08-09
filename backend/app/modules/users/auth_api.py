from fastapi import APIRouter

from app.modules.users.schemas import AuthTokenResponse, LoginRequest, RegisterRequest
from app.modules.users.auth_service import login_user, register_user

router = APIRouter()


@router.post("/register", response_model=AuthTokenResponse)
async def register_api(request: RegisterRequest) -> AuthTokenResponse:
    return await register_user(request)


@router.post("/login", response_model=AuthTokenResponse)
async def login_api(request: LoginRequest) -> AuthTokenResponse:
    return await login_user(request)
