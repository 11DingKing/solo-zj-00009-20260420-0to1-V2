from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timezone, date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from .database import async_session_maker
from .models import Goal, GoalStatus
from .redis_client import redis_client


scheduler = AsyncIOScheduler()


async def check_expired_goals():
    async with async_session_maker() as session:
        today = date.today()
        
        result = await session.execute(
            select(Goal).where(
                Goal.status == GoalStatus.IN_PROGRESS.value,
                Goal.end_date < today
            )
        )
        expired_goals = result.scalars().all()
        
        for goal in expired_goals:
            goal.status = GoalStatus.EXPIRED.value
        
        if expired_goals:
            await session.commit()
        
        for goal in expired_goals:
            await redis_client.delete(f"goal:expiry:{goal.id}")


async def check_redis_expired_goals():
    keys = await redis_client.redis.keys("goal:expiry:*")
    
    for key in keys:
        ttl = await redis_client.redis.ttl(key)
        if ttl == -2:
            goal_id = int(key.split(":")[-1])
            async with async_session_maker() as session:
                result = await session.execute(
                    select(Goal).where(
                        Goal.id == goal_id,
                        Goal.status == GoalStatus.IN_PROGRESS.value
                    )
                )
                goal = result.scalar_one_or_none()
                if goal:
                    goal.status = GoalStatus.EXPIRED.value
                    await session.commit()


async def combined_check():
    await check_expired_goals()
    await check_redis_expired_goals()


def start_scheduler():
    scheduler.add_job(
        combined_check,
        trigger=IntervalTrigger(hours=1),
        id="check_expired_goals",
        replace_existing=True
    )
    scheduler.start()


def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
