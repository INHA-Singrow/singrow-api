from fastapi import APIRouter

from app.deps import CurrentUser, DbSession
from app.schemas.user import CurrentUserResponse, UserStatsResponse
from app.services import user_service

router = APIRouter(prefix="/user", tags=["user"])


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    summary="현재 로그인 사용자 정보 조회",
)
def get_me(current_user: CurrentUser) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=current_user.id,
        name=current_user.nickname,
        email=current_user.email,
    )


@router.get(
    "/stats",
    response_model=UserStatsResponse,
    summary="챌린지 통계 조회",
)
def get_my_stats(
    db: DbSession, current_user: CurrentUser
) -> UserStatsResponse:
    data = user_service.compute_user_stats(db, current_user)
    return UserStatsResponse(**data)
