from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Annotated, List, Optional
from datetime import datetime, date, timezone, timedelta

from ..database import get_db
from ..models import User, Goal, GoalStatus, GoalType, TrainingRecord
from ..schemas import (
    GoalCreate, GoalResponse, GoalProgressItem, WeeklyGoalProgress
)
from ..auth import get_current_user
from ..redis_client import redis_client

router = APIRouter(prefix="/goals", tags=["运动目标"])


def goal_to_response(goal: Goal) -> GoalResponse:
    return GoalResponse(
        id=goal.id,
        user_id=goal.user_id,
        goal_type=goal.goal_type,
        target_value=goal.target_value,
        current_progress=goal.current_progress,
        start_date=goal.start_date,
        end_date=goal.end_date,
        status=goal.status,
        completed_at=goal.completed_at,
        created_at=goal.created_at,
        updated_at=goal.updated_at
    )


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


async def set_goal_expiry_redis(goal: Goal):
    end_dt = datetime.combine(goal.end_date, datetime.max.time())
    end_dt_utc = end_dt.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    ttl_seconds = int((end_dt_utc - now).total_seconds())
    
    if ttl_seconds > 0:
        key = f"goal:expiry:{goal.id}"
        await redis_client.redis.setex(key, ttl_seconds, str(goal.user_id))


@router.post("/", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
async def create_goal(
    goal_data: GoalCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    if goal_data.start_date >= goal_data.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="开始日期必须早于截止日期"
        )
    
    if goal_data.target_value <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="目标值必须大于0"
        )
    
    valid_types = [t.value for t in GoalType]
    if goal_data.goal_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的目标类型，有效值：{valid_types}"
        )
    
    new_goal = Goal(
        user_id=current_user.id,
        goal_type=goal_data.goal_type,
        target_value=goal_data.target_value,
        current_progress=0,
        start_date=goal_data.start_date,
        end_date=goal_data.end_date,
        status=GoalStatus.IN_PROGRESS.value
    )
    db.add(new_goal)
    await db.commit()
    await db.refresh(new_goal)
    
    await update_goal_progress(db, new_goal)
    await db.commit()
    
    if new_goal.status == GoalStatus.IN_PROGRESS.value:
        await set_goal_expiry_redis(new_goal)
    
    return goal_to_response(new_goal)


@router.get("/", response_model=List[GoalResponse])
async def get_goals(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    status: Optional[str] = None
):
    query = select(Goal).where(Goal.user_id == current_user.id)
    
    if status:
        valid_statuses = [s.value for s in GoalStatus]
        if status not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无效的状态，有效值：{valid_statuses}"
            )
        query = query.where(Goal.status == status)
    
    result = await db.execute(
        query.order_by(Goal.created_at.desc())
    )
    goals = result.scalars().all()
    return [goal_to_response(g) for g in goals]


@router.get("/weekly-progress", response_model=WeeklyGoalProgress)
async def get_weekly_progress(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(Goal).where(
            Goal.user_id == current_user.id,
            Goal.status == GoalStatus.IN_PROGRESS.value
        )
    )
    goals = result.scalars().all()
    
    progress_items: List[GoalProgressItem] = []
    total_progress = 0.0
    
    for goal in goals:
        await update_goal_progress(db, goal)
        progress_percentage = min(100.0, (goal.current_progress / goal.target_value) * 100) if goal.target_value > 0 else 0.0
        
        progress_items.append(GoalProgressItem(
            goal_id=goal.id,
            goal_type=goal.goal_type,
            target_value=goal.target_value,
            current_progress=goal.current_progress,
            progress_percentage=round(progress_percentage, 1)
        ))
        total_progress += progress_percentage
    
    await db.commit()
    
    total_count = len(progress_items)
    avg_progress = round(total_progress / total_count, 1) if total_count > 0 else 0.0
    
    return WeeklyGoalProgress(
        in_progress_goals=progress_items,
        total_progress_percentage=avg_progress
    )


@router.get("/{goal_id}", response_model=GoalResponse)
async def get_goal(
    goal_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(Goal).where(
            Goal.id == goal_id,
            Goal.user_id == current_user.id
        )
    )
    goal = result.scalar_one_or_none()
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="目标不存在"
        )
    
    await update_goal_progress(db, goal)
    await db.commit()
    
    return goal_to_response(goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_goal(
    goal_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    result = await db.execute(
        select(Goal).where(
            Goal.id == goal_id,
            Goal.user_id == current_user.id
        )
    )
    goal = result.scalar_one_or_none()
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="目标不存在"
        )
    
    if goal.status == GoalStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已完成的目标不能删除"
        )
    
    await db.delete(goal)
    await db.commit()
    
    await redis_client.delete(f"goal:expiry:{goal_id}")
