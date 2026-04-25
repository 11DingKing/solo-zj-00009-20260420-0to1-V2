from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from typing import Annotated, List, Optional
from datetime import datetime, timedelta, timezone, date
from dateutil.relativedelta import relativedelta

from ..database import get_db
from ..models import User, TrainingRecord, Exercise, Goal, GoalStatus, GoalType, AchievementType, Achievement, UserAchievement
from ..schemas import (
    TrainingRecordCreate, TrainingRecordResponse, ExerciseResponse, TrainingDayRecord
)
from ..auth import get_current_user
from ..redis_client import redis_client
from sqlalchemy import func

router = APIRouter(prefix="/records", tags=["训练记录"])


def record_to_response(record: TrainingRecord) -> TrainingRecordResponse:
    return TrainingRecordResponse(
        id=record.id,
        user_id=record.user_id,
        exercise_id=record.exercise_id,
        plan_day_exercise_id=record.plan_day_exercise_id,
        actual_sets=record.actual_sets,
        actual_reps=record.actual_reps,
        actual_km=record.actual_km,
        actual_minutes=record.actual_minutes,
        weight=record.weight,
        duration_minutes=record.duration_minutes,
        notes=record.notes,
        recorded_at=record.recorded_at,
        created_at=record.created_at,
        exercise=ExerciseResponse.model_validate(record.exercise) if record.exercise else None
    )


async def invalidate_stats_cache(user_id: int):
    await redis_client.delete_pattern(f"stats:{user_id}:*")


async def get_weekly_training_days(db: AsyncSession, user_id: int, start_date: date, end_date: date) -> int:
    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    
    result = await db.execute(
        select(TrainingRecord.recorded_at)
        .where(
            TrainingRecord.user_id == user_id,
            TrainingRecord.recorded_at >= start_dt,
            TrainingRecord.recorded_at <= end_dt
        )
        .distinct()
    )
    records = result.scalars().all()
    unique_days = set(r.date() for r in records)
    return len(unique_days)


async def get_monthly_duration(db: AsyncSession, user_id: int, start_date: date, end_date: date) -> int:
    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    
    result = await db.execute(
        select(TrainingRecord.duration_minutes)
        .where(
            TrainingRecord.user_id == user_id,
            TrainingRecord.recorded_at >= start_dt,
            TrainingRecord.recorded_at <= end_dt
        )
    )
    durations = result.scalars().all()
    return sum(d for d in durations if d)


async def get_consecutive_days(db: AsyncSession, user_id: int, start_date: date, end_date: date) -> int:
    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    
    result = await db.execute(
        select(TrainingRecord.recorded_at)
        .where(
            TrainingRecord.user_id == user_id,
            TrainingRecord.recorded_at >= start_dt,
            TrainingRecord.recorded_at <= end_dt
        )
        .order_by(TrainingRecord.recorded_at.desc())
        .distinct()
    )
    records = result.scalars().all()
    if not records:
        return 0
    
    unique_dates = sorted(set(r.date() for r in records))
    
    max_consecutive = 0
    current_consecutive = 1
    
    for i in range(1, len(unique_dates)):
        if (unique_dates[i] - unique_dates[i-1]).days == 1:
            current_consecutive += 1
            max_consecutive = max(max_consecutive, current_consecutive)
        else:
            current_consecutive = 1
    
    return max(max_consecutive, current_consecutive)


async def update_goal_progress(db: AsyncSession, goal: Goal) -> bool:
    if goal.status != GoalStatus.IN_PROGRESS.value:
        return False
    
    if goal.goal_type == GoalType.WEEKLY_COUNT.value:
        progress = await get_weekly_training_days(db, goal.user_id, goal.start_date, goal.end_date)
    elif goal.goal_type == GoalType.MONTHLY_DURATION.value:
        progress = await get_monthly_duration(db, goal.user_id, goal.start_date, goal.end_date)
    elif goal.goal_type == GoalType.CONSECUTIVE_DAYS.value:
        progress = await get_consecutive_days(db, goal.user_id, goal.start_date, goal.end_date)
    else:
        progress = 0
    
    goal.current_progress = progress
    
    if progress >= goal.target_value:
        goal.status = GoalStatus.COMPLETED.value
        goal.completed_at = datetime.now(timezone.utc)
        return True
    
    return False


async def update_user_goals(db: AsyncSession, user_id: int):
    result = await db.execute(
        select(Goal).where(
            Goal.user_id == user_id,
            Goal.status == GoalStatus.IN_PROGRESS.value
        )
    )
    goals = result.scalars().all()
    
    for goal in goals:
        await update_goal_progress(db, goal)
    
    await db.commit()


async def get_total_training_duration(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.coalesce(func.sum(TrainingRecord.duration_minutes), 0))
        .where(TrainingRecord.user_id == user_id)
    )
    return int(result.scalar_one() or 0)


async def get_max_consecutive_days_all_time(db: AsyncSession, user_id: int) -> int:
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


async def check_achievements_for_user(db: AsyncSession, user_id: int):
    result = await db.execute(select(Achievement))
    all_achievements = result.scalars().all()
    
    total_duration = await get_total_training_duration(db, user_id)
    max_consecutive = await get_max_consecutive_days_all_time(db, user_id)
    completed_goals = await get_completed_goals_count(db, user_id)
    total_records = await get_total_records_count(db, user_id)
    
    for achievement in all_achievements:
        if achievement.achievement_type == AchievementType.TOTAL_DURATION.value:
            await check_and_unlock_achievement(db, user_id, achievement, total_duration)
        elif achievement.achievement_type == AchievementType.CONSECUTIVE_DAYS.value:
            await check_and_unlock_achievement(db, user_id, achievement, max_consecutive)
        elif achievement.achievement_type == AchievementType.COMPLETED_GOALS.value:
            await check_and_unlock_achievement(db, user_id, achievement, completed_goals)
        elif achievement.achievement_type == AchievementType.TOTAL_RECORDS.value:
            await check_and_unlock_achievement(db, user_id, achievement, total_records)
    
    await db.commit()


@router.get("/", response_model=List[TrainingRecordResponse])
async def get_records(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    query = select(TrainingRecord).where(TrainingRecord.user_id == current_user.id)
    
    if start_date:
        start_dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        query = query.where(TrainingRecord.recorded_at >= start_dt)
    if end_date:
        end_dt = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)
        end_dt = end_dt + timedelta(days=1)
        query = query.where(TrainingRecord.recorded_at < end_dt)
    
    result = await db.execute(
        query.options(selectinload(TrainingRecord.exercise))
        .order_by(TrainingRecord.recorded_at.desc())
    )
    records = result.scalars().all()
    return [record_to_response(r) for r in records]


@router.get("/days/{date_str}", response_model=TrainingDayRecord)
async def get_records_by_date(
    date_str: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    try:
        target_date = datetime.fromisoformat(date_str).replace(
            hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc
        )
        next_date = target_date + timedelta(days=1)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="日期格式错误，请使用 YYYY-MM-DD"
        )
    
    result = await db.execute(
        select(TrainingRecord)
        .where(
            TrainingRecord.user_id == current_user.id,
            TrainingRecord.recorded_at >= target_date,
            TrainingRecord.recorded_at < next_date
        )
        .options(selectinload(TrainingRecord.exercise))
        .order_by(TrainingRecord.recorded_at)
    )
    records = result.scalars().all()
    
    return TrainingDayRecord(
        recorded_at=target_date,
        has_training=len(records) > 0,
        records=[record_to_response(r) for r in records]
    )


@router.post("/", response_model=TrainingRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_record(
    record_data: TrainingRecordCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    new_record = TrainingRecord(
        user_id=current_user.id,
        exercise_id=record_data.exercise_id,
        plan_day_exercise_id=record_data.plan_day_exercise_id,
        actual_sets=record_data.actual_sets,
        actual_reps=record_data.actual_reps,
        actual_km=record_data.actual_km,
        actual_minutes=record_data.actual_minutes,
        weight=record_data.weight,
        duration_minutes=record_data.duration_minutes,
        notes=record_data.notes,
        recorded_at=record_data.recorded_at
    )
    db.add(new_record)
    await db.commit()
    
    result = await db.execute(
        select(TrainingRecord)
        .where(TrainingRecord.id == new_record.id)
        .options(selectinload(TrainingRecord.exercise))
    )
    record = result.scalar_one()
    
    await update_user_goals(db, current_user.id)
    await check_achievements_for_user(db, current_user.id)
    await invalidate_stats_cache(current_user.id)
    
    return record_to_response(record)


@router.get("/{record_id}", response_model=TrainingRecordResponse)
async def get_record(
    record_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(TrainingRecord)
        .where(
            TrainingRecord.id == record_id,
            TrainingRecord.user_id == current_user.id
        )
        .options(selectinload(TrainingRecord.exercise))
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="训练记录不存在"
        )
    return record_to_response(record)


@router.put("/{record_id}", response_model=TrainingRecordResponse)
async def update_record(
    record_id: int,
    record_data: TrainingRecordCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(TrainingRecord)
        .where(
            TrainingRecord.id == record_id,
            TrainingRecord.user_id == current_user.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="训练记录不存在"
        )
    
    for key, value in record_data.model_dump().items():
        if hasattr(record, key) and key != "created_at":
            setattr(record, key, value)
    
    await db.commit()
    
    result = await db.execute(
        select(TrainingRecord)
        .where(TrainingRecord.id == record_id)
        .options(selectinload(TrainingRecord.exercise))
    )
    updated_record = result.scalar_one()
    
    await invalidate_stats_cache(current_user.id)
    
    return record_to_response(updated_record)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_record(
    record_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(TrainingRecord)
        .where(
            TrainingRecord.id == record_id,
            TrainingRecord.user_id == current_user.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="训练记录不存在"
        )
    
    await db.delete(record)
    await db.commit()
    
    await invalidate_stats_cache(current_user.id)
