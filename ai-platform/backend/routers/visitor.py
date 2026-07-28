import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import get_db
from database.models import VisitorLog
from services.notification_service import send_visitor_alert

router = APIRouter()
logger = logging.getLogger(__name__)


class VisitorRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=2, max_length=120)
    latitude: float | None = None
    longitude: float | None = None


class VisitorRecord(BaseModel):
    email: EmailStr
    username: str
    first_seen: datetime
    last_seen: datetime | None
    visit_count: int


@router.post("/visitor")
async def register_visitor(
    request: Request,
    payload: VisitorRequest,
    db: AsyncSession = Depends(get_db),
):
    if payload.email.lower().split("@", 1)[-1] != "gmail.com":
        raise HTTPException(400, "Only @gmail.com addresses are allowed.")

    email = payload.email.lower().strip()
    username = payload.username.strip()
    now = datetime.utcnow()

    visitor = None
    is_new = True
    visit_count = 1

    try:
        result = await db.execute(select(VisitorLog).where(VisitorLog.email == email))
        visitor = result.scalars().first()
        is_new = visitor is None

        if is_new:
            visitor = VisitorLog(
                email=email,
                username=username,
                latitude=payload.latitude,
                longitude=payload.longitude,
                first_seen=now,
                last_seen=now,
                visit_count=1,
            )
            db.add(visitor)
        else:
            visitor.username = username
            visitor.latitude = payload.latitude
            visitor.longitude = payload.longitude
            visitor.last_seen = now
            visitor.visit_count += 1

        await db.flush()
        visit_count = getattr(visitor, "visit_count", 1)
    except Exception as exc:
        logger.warning("Visitor persistence failed; continuing login flow: %s", exc)
        visit_count = 1

    ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")

    try:
        send_visitor_alert(
            username=username,
            email=email,
            is_new=is_new,
            visit_count=visit_count,
            latitude=payload.latitude,
            longitude=payload.longitude,
            ip=ip,
            user_agent=user_agent,
            timestamp=now.isoformat(),
        )
    except Exception as exc:
        logger.warning("Visitor notification skipped: %s", exc)

    return {
        "email": email,
        "username": username,
        "first_seen": now,
        "last_seen": now,
        "visit_count": visit_count,
        "status": "ok",
    }
