from fastapi import APIRouter

from app.deps import CurrentUser, DbSession
from app.schemas.user import UserStatsResponse
from app.services import user_service

router = APIRouter(prefix="/user", tags=["user"])


@router.get(
    "/stats",
    response_model=UserStatsResponse,
    summary="현재 사용자 마이페이지 통계",
)
def get_my_stats(
    db: DbSession, current_user: CurrentUser
) -> UserStatsResponse:
    data = user_service.compute_user_stats(db, current_user)
    return UserStatsResponse(**data)
