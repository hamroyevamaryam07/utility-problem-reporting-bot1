
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram import Bot
from aiogram.enums import ParseMode

from app.config import settings
from app.database import get_db
from app.models import User, Role, Report, ReportStatus, UtilityType, StatusHistory

router = APIRouter(prefix="/api/v1/bot", tags=["Telegram Bot"])


class BotReportIn(BaseModel):
    telegram_id: int
    full_name: str
    utility_type: UtilityType
    address: str = Field(min_length=5, max_length=500)
    description: str = Field(min_length=5, max_length=5000)
    latitude: float | None = None
    longitude: float | None = None


@router.post("/reports", status_code=201)
async def bot_create_report(
    data: BotReportIn,
    x_bot_secret: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db)
):
    if not settings.bot_api_secret or x_bot_secret != settings.bot_api_secret:
        raise HTTPException(403, "Bot authentication failed")

    user = await db.scalar(
        select(User).where(User.telegram_id == data.telegram_id)
    )

    if not user:
        username = f"tg_{data.telegram_id}"
        user = User(
            full_name=data.full_name[:160],
            username=username,
            password_hash="TELEGRAM_ACCOUNT_NO_PASSWORD",
            role=Role.user,
            telegram_id=data.telegram_id
        )
        db.add(user)
        await db.flush()

    report = Report(
        user_id=user.id,
        utility_type=data.utility_type,
        address=data.address,
        description=data.description,
        latitude=data.latitude,
        longitude=data.longitude,
        status=ReportStatus.new
    )

    db.add(report)
    await db.flush()

    db.add(StatusHistory(
        report_id=report.id,
        changed_by_id=user.id,
        old_status=None,
        new_status="new",
        comment="Telegram bot orqali yuborildi"
    ))

    await db.commit()

    # Murojaatni Telegram guruhiga yuborish
    if settings.bot_token and settings.group_chat_id:
        bot = Bot(token=settings.bot_token)

        try:
            text = (
                f"<b>YANGI MUROJAAT №{report.id}</b>\n\n"
                f"<b>Ism:</b> {user.full_name}\n"
                f"<b>Telegram ID:</b> {data.telegram_id}\n"
                f"<b>Xizmat:</b> {data.utility_type.value}\n"
                f"<b>Manzil:</b> {data.address}\n"
                f"<b>Muammo:</b> {data.description}\n"
                f"<b>Holati:</b> Yangi"
            )

            if data.latitude is not None and data.longitude is not None:
                text += (
                    f"\n<b>Joylashuv:</b> "
                    f"{data.latitude}, {data.longitude}"
                )

            await bot.send_message(
                chat_id=settings.group_chat_id,
                text=text,
                parse_mode=ParseMode.HTML
            )

        finally:
            await bot.session.close()

    return {
        "id": report.id,
        "status": report.status.value
    }
