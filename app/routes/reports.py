
from pathlib import Path
from uuid import uuid4
from html import escape

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram import Bot
from aiogram.enums import ParseMode

from app.config import settings
from app.database import get_db
from app.models import (
    User, Role, Report, ReportStatus,
    StatusHistory, UtilityType
)
from app.schemas import ReportCreate, ReportOut, StatusUpdate, AssignmentIn
from app.security import get_current_user, require_roles

import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


async def send_report_to_group(report, user):
    """Yangi murojaatni Telegram guruhiga yuborish."""

    if not settings.bot_token or not settings.group_chat_id:
        logger.error("BOT_TOKEN yoki GROUP_CHAT_ID sozlanmagan")
        return

    bot = Bot(token=settings.bot_token)

    try:
        text = (
            f"<b>🆕 YANGI MUROJAAT №{report.id}</b>\n\n"
            f"<b>Ism:</b> {escape(user.full_name or 'Noma’lum')}\n"
            f"<b>Telefon:</b> {escape(user.phone or 'Kiritilmagan')}\n"
            f"<b>Xizmat:</b> {escape(str(report.utility_type.value))}\n"
            f"<b>Manzil:</b> {escape(report.address)}\n"
            f"<b>Muammo:</b> {escape(report.description)}\n"
            f"<b>Holati:</b> Yangi"
        )

        if report.latitude is not None and report.longitude is not None:
            text += (
                f"\n<b>Joylashuv:</b> "
                f"{report.latitude}, {report.longitude}"
            )

        if report.image_path:
            image_file = Path(settings.upload_dir) / Path(report.image_path).name

            if image_file.exists():
                from aiogram.types import FSInputFile

                await bot.send_photo(
                    chat_id=settings.group_chat_id,
                    photo=FSInputFile(image_file),
                    caption=text,
                    parse_mode=ParseMode.HTML
                )
            else:
                await bot.send_message(
                    chat_id=settings.group_chat_id,
                    text=text + "\n\n⚠️ Rasm fayli topilmadi.",
                    parse_mode=ParseMode.HTML
                )
        else:
            await bot.send_message(
                chat_id=settings.group_chat_id,
                text=text,
                parse_mode=ParseMode.HTML
            )

        logger.info("Murojaat %s Telegram guruhiga yuborildi", report.id)

    except Exception:
        logger.exception("Telegram guruhiga murojaat yuborilmadi: %s", report.id)

    finally:
        await bot.session.close()


@router.post("", response_model=ReportOut, status_code=201)
async def create_report(
    data: ReportCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    report = Report(
        user_id=user.id,
        **data.model_dump(),
        status=ReportStatus.new
    )

    db.add(report)
    await db.flush()

    db.add(StatusHistory(
        report_id=report.id,
        changed_by_id=user.id,
        old_status=None,
        new_status=ReportStatus.new.value,
        comment="Murojaat yaratildi"
    ))

    await db.commit()
    await db.refresh(report)

    await send_report_to_group(report, user)

    return report


@router.post("/with-image", response_model=ReportOut, status_code=201)
async def create_report_with_image(
    utility_type: UtilityType = Form(...),
    address: str = Form(...),
    description: str = Form(...),
    latitude: float | None = Form(default=None),
    longitude: float | None = Form(default=None),
    image: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    image_path = None

    if image and image.filename:
        allowed = {"image/jpeg", "image/png", "image/webp"}

        if image.content_type not in allowed:
            raise HTTPException(
                400,
                "Faqat JPG, PNG yoki WEBP rasm yuboring"
            )

        content = await image.read()

        if len(content) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, "Rasm hajmi limitdan katta")

        ext = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp"
        }[image.content_type]

        folder = Path(settings.upload_dir)
        folder.mkdir(parents=True, exist_ok=True)

        filename = f"{uuid4().hex}{ext}"
        (folder / filename).write_bytes(content)

        image_path = f"/uploads/{filename}"

    report = Report(
        user_id=user.id,
        utility_type=utility_type,
        address=address,
        description=description,
        latitude=latitude,
        longitude=longitude,
        image_path=image_path,
        status=ReportStatus.new
    )

    db.add(report)
    await db.flush()

    db.add(StatusHistory(
        report_id=report.id,
        changed_by_id=user.id,
        old_status=None,
        new_status=ReportStatus.new.value,
        comment="Murojaat yaratildi"
    ))

    await db.commit()
    await db.refresh(report)

    await send_report_to_group(report, user)

    return report


@router.get("", response_model=list[ReportOut])
async def list_reports(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    query = select(Report).order_by(Report.created_at.desc())

    if user.role == Role.user:
        query = query.where(Report.user_id == user.id)
    elif user.role == Role.technician:
        query = query.where(Report.assigned_to_id == user.id)

    result = await db.scalars(query.limit(300))
    return list(result.all())


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    report = await db.get(Report, report_id)

    if not report:
        raise HTTPException(404, "Murojaat topilmadi")

    if user.role == Role.user and report.user_id != user.id:
        raise HTTPException(403, "Bu murojaat sizga tegishli emas")

    if user.role == Role.technician and report.assigned_to_id != user.id:
        raise HTTPException(403, "Bu murojaat sizga biriktirilmagan")

    return report


@router.patch("/{report_id}/status", response_model=ReportOut)
async def update_status(
    report_id: int,
    data: StatusUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(
        require_roles(Role.operator, Role.technician, Role.admin)
    )
):
    report = await db.get(Report, report_id)

    if not report:
        raise HTTPException(404, "Murojaat topilmadi")

    if user.role == Role.technician and report.assigned_to_id != user.id:
        raise HTTPException(403, "Bu murojaat sizga biriktirilmagan")

    old = report.status.value
    report.status = data.status

    db.add(StatusHistory(
        report_id=report.id,
        changed_by_id=user.id,
        old_status=old,
        new_status=data.status.value,
        comment=data.comment
    ))

    await db.commit()
    await db.refresh(report)

    return report


@router.post("/{report_id}/assign", response_model=ReportOut)
async def assign_report(
    report_id: int,
    data: AssignmentIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(Role.operator, Role.admin))
):
    report = await db.get(Report, report_id)
    technician = await db.get(User, data.technician_id)

    if not report:
        raise HTTPException(404, "Murojaat topilmadi")

    if not technician or technician.role != Role.technician or not technician.is_active:
        raise HTTPException(400, "Faol technician topilmadi")

    report.assigned_to_id = technician.id
    old = report.status.value

    if report.status == ReportStatus.new:
        report.status = ReportStatus.accepted

    db.add(StatusHistory(
        report_id=report.id,
        changed_by_id=user.id,
        old_status=old,
        new_status=report.status.value,
        comment=f"{technician.full_name} mutaxassisga biriktirildi"
    ))

    await db.commit()
    await db.refresh(report)

    return report


@router.get("/{report_id}/history")
async def report_history(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    report = await db.get(Report, report_id)

    if not report:
        raise HTTPException(404, "Murojaat topilmadi")

    if user.role == Role.user and report.user_id != user.id:
        raise HTTPException(403, "Ruxsat yo'q")

    if user.role == Role.technician and report.assigned_to_id != user.id:
        raise HTTPException(403, "Ruxsat yo'q")

    result = await db.scalars(
        select(StatusHistory)
        .where(StatusHistory.report_id == report_id)
        .order_by(StatusHistory.created_at)
    )

    return [
        {
            "id": h.id,
            "old_status": h.old_status,
            "new_status": h.new_status,
            "comment": h.comment,
            "created_at": h.created_at
        }
        for h in result.all()
    ]
