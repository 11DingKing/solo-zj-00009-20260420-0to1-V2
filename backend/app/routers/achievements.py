from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Annotated, List
from datetime import datetime, timezone

from ..database import get_db
from ..models import User, Achievement, UserAchievement, TrainingRecord, Goal, GoalStatus, AchievementType
from ..schemas import AchievementResponse
from ..auth import get_current_user

router = APIRouter(prefix="/achievements", tags=["成就系统"])


def achievement_to_response(
    achievement: Achievement,
    is_unlocked: bool = False,
    unlocked_at: datetime = None
) -> AchievementResponse:
    return AchievementResponse(
        id=achievement.id,
        name=achievement.name,
        description=achievement.description,
        achievement_type=achievement.achievement_type,
        requirement_value=achievement.requirement_value,
        icon_key=achievement.icon_key,
        created_at=achievement.created_at,
        is_unlocked=is_unlocked,
        unlocked_at=unlocked_at
    )


async def get_total_training_duration(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.coalesce(func.sum(TrainingRecord.duration_minutes), 0))
        .where(TrainingRecord.user_id == user_id)
    )
    return int(result.scalar_one() or 0)


async def get_max_consecutive_days(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(TrainingRecord.recorded_at)
        .where(TrainingRecord.user_id == user_id)
        .order_by(TrainingRecord.recorded_at)
        .distinct()
    )
    records = result.scalars().all()
    if not records:
        return 0
    
    unique_dates = sorted(set(r.date() for r in records))
    
    max_consecutive = 1
    current_consecutive = 1
    
    for i in range(1, len(unique_dates)):
        if (unique_dates[i] - unique_dates[i-1]).days == 1:
            current_consecutive += 1
            max_consecutive = max(max_consecutive, current_consecutive)
        else:
            current_consecutive = 1
    
    return max_consecutive


async def get_completed_goals_count(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count(Goal.id))
        .where(
            Goal.user_id == user_id,
            Goal.status == GoalStatus.COMPLETED.value
        )
    )
    return int(result.scalar_one() or 0)


async def get_total_records_count(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count(TrainingRecord.id))
        .where(TrainingRecord.user_id == user_id)
    )
    return int(result.scalar_one() or 0)


async def check_and_unlock_achievement(
    db: AsyncSession,
    user_id: int,
    achievement: Achievement,
    current_value: int
) -> bool:
    result = await db.execute(
        select(UserAchievement).where(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement.id
        )
    )
    already_unlocked = result.scalar_one_or_none()
    if already_unlocked:
        return False
    
    if current_value >= achievement.requirement_value:
        new_ua = UserAchievement(
            user_id=user_id,
            achievement_id=achievement.id,
            unlocked_at=datetime.now(timezone.utc)
        )
        db.add(new_ua)
        return True
    
    return False


async def check_achievements_for_user(db: AsyncSession, user_id: int) -> List[Achievement]:
    result = await db.execute(select(Achievement))
    all_achievements = result.scalars().all()
    
    unlocked_achievements: List[Achievement] = []
    
    total_duration = await get_total_training_duration(db, user_id)
    max_consecutive = await get_max_consecutive_days(db, user_id)
    completed_goals = await get_completed_goals_count(db, user_id)
    total_records = await get_total_records_count(db, user_id)
    
    for achievement in all_achievements:
        unlocked = False
        
        if achievement.achievement_type == AchievementType.TOTAL_DURATION.value:
            unlocked = await check_and_unlock_achievement(db, user_id, achievement, total_duration)
        elif achievement.achievement_type == AchievementType.CONSECUTIVE_DAYS.value:
            unlocked = await check_and_unlock_achievement(db, user_id, achievement, max_consecutive)
        elif achievement.achievement_type == AchievementType.COMPLETED_GOALS.value:
            unlocked = await check_and_unlock_achievement(db, user_id, achievement, completed_goals)
        elif achievement.achievement_type == AchievementType.TOTAL_RECORDS.value:
            unlocked = await check_and_unlock_achievement(db, user_id, achievement, total_records)
        
        if unlocked:
            unlocked_achievements.append(achievement)
    
    if unlocked_achievements:
        await db.commit()
    
    return unlocked_achievements


@router.get("/", response_model=List[AchievementResponse])
async def get_all_achievements(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(select(Achievement).order_by(Achievement.id))
    achievements = result.scalars().all()
    
    result = await db.execute(
        select(UserAchievement).where(UserAchievement.user_id == current_user.id)
    )
    user_achievements = result.scalars().all()
    
    unlocked_dict = {ua.achievement_id: ua for ua in user_achievements}
    
    responses: List[AchievementResponse] = []
    for achievement in achievements:
        ua = unlocked_dict.get(achievement.id)
        responses.append(achievement_to_response(
            achievement,
            is_unlocked=ua is not None,
            unlocked_at=ua.unlocked_at if ua else None
        ))
    
    return responses


@router.get("/unlocked", response_model=List[AchievementResponse])
async def get_unlocked_achievements(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(UserAchievement)
        .where(UserAchievement.user_id == current_user.id)
        .order_by(UserAchievement.unlocked_at.desc())
    )
    user_achievements = result.scalars().all()
    
    responses: List[AchievementResponse] = []
    for ua in user_achievements:
        result = await db.execute(
            select(Achievement).where(Achievement.id == ua.achievement_id)
        )
        achievement = result.scalar_one()
        responses.append(achievement_to_response(
            achievement,
            is_unlocked=True,
            unlocked_at=ua.unlocked_at
        ))
    
    return responses
