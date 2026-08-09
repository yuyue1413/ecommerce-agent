from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.modules.users.schemas import ProfileResponse, ProfileUpdateRequest, UserPublic
from app.modules.memory.schemas import UserPreference, UserPreferenceListResponse, UserPreferenceUpsertRequest
from app.modules.users.auth_service import get_current_user, update_current_user_profile
from app.modules.memory.service import delete_user_preference, list_user_preferences, upsert_user_preference

router = APIRouter()


@router.get("/me", response_model=ProfileResponse)
async def me_api(current_user: UserPublic = Depends(get_current_user)) -> ProfileResponse:
    return ProfileResponse(user=current_user)


@router.patch("/me", response_model=ProfileResponse)
async def update_me_api(
    request: ProfileUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> ProfileResponse:
    return await update_current_user_profile(current_user.id, request)


@router.get("/me/preferences", response_model=UserPreferenceListResponse)
async def list_my_preferences_api(current_user: UserPublic = Depends(get_current_user)) -> UserPreferenceListResponse:
    rows = await list_user_preferences(user_id=UUID(current_user.id))
    return UserPreferenceListResponse(items=[UserPreference.model_validate(row) for row in rows])


@router.put("/me/preferences/{key}", response_model=UserPreference)
async def upsert_my_preference_api(
    key: str,
    request: UserPreferenceUpsertRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> UserPreference:
    row = await upsert_user_preference(
        user_id=UUID(current_user.id),
        key=key,
        value=request.value,
        confidence=request.confidence,
        source=request.source,
    )
    return UserPreference.model_validate(row)


@router.delete("/me/preferences/{key}")
async def delete_my_preference_api(key: str, current_user: UserPublic = Depends(get_current_user)) -> dict[str, bool]:
    deleted = await delete_user_preference(user_id=UUID(current_user.id), key=key)
    if not deleted:
        raise HTTPException(status_code=404, detail={"code": "PREFERENCE_NOT_FOUND", "message": "Preference not found"})
    return {"deleted": True}
