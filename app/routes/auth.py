
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import User, Role
from app.schemas import RegisterIn, LoginIn, TokenOut, UserOut
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def verify_telegram_init_data(init_data: str) -> dict:
    if not settings.bot_token:
        raise HTTPException(500, "Telegram BOT_TOKEN sozlanmagan")

    try:
        parsed_data = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed_data.pop("hash", None)

        if not received_hash:
            raise ValueError("Hash mavjud emas")

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(parsed_data.items())
        )

        secret_key = hmac.new(
            b"WebAppData",
            settings.bot_token.encode(),
            hashlib.sha256,
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Telegram imzosi noto'g'ri")

        user_data = json.loads(parsed_data.get("user", "{}"))

        auth_date = int(parsed_data.get("auth_date", "0"))
        current_time = int(datetime.now(timezone.utc).timestamp())

        if (
            not auth_date
            or current_time - auth_date > 86400
            or auth_date > current_time + 60
        ):
            raise ValueError("Telegram ma'lumotlari eskirgan")

        if not user_data.get("id"):
            raise ValueError("Telegram user ID topilmadi")

        return user_data

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            401,
            "Telegram WebApp tekshiruvidan o'tmadi"
        )


@router.post("/telegram", response_model=TokenOut)
async def telegram_login(
    data: dict,
    db: AsyncSession = Depends(get_db),
):
    init_data = data.get("init_data")

    if not isinstance(init_data, str) or not init_data:
        raise HTTPException(400, "Telegram init_data yuborilmadi")

    telegram_user = verify_telegram_init_data(init_data)
    telegram_id = int(telegram_user["id"])

    full_name = str(data.get("full_name", "")).strip()
    phone = str(data.get("phone", "")).strip()

    if len(full_name) < 2 or len(full_name) > 160:
        raise HTTPException(400, "Ism-familiyani to'g'ri kiriting")

    if len(phone) < 7 or len(phone) > 30:
        raise HTTPException(400, "Telefon raqamini to'g'ri kiriting")

    user = await db.scalar(
        select(User).where(User.telegram_id == telegram_id)
    )

    if not user:
        user = User(
            full_name=full_name,
            username=f"tg_{telegram_id}",
            password_hash=hash_password(secrets.token_urlsafe(32)),
            telegram_id=telegram_id,
            phone=phone,
            role=Role.user,
        )
        db.add(user)
    else:
        if not user.is_active:
            raise HTTPException(403, "Hisob faol emas")

        user.full_name = full_name
        user.phone = phone

    await db.commit()
    await db.refresh(user)

    return {"access_token": create_access_token(user.id)}


@router.post("/register", response_model=UserOut, status_code=201)
async def register(
    data: RegisterIn,
    db: AsyncSession = Depends(get_db),
):
    exists = await db.scalar(
        select(User).where(User.username == data.username)
    )

    if exists:
        raise HTTPException(409, "Bu username band")

    user = User(
        full_name=data.full_name,
        username=data.username,
        password_hash=hash_password(data.password),
        phone=data.phone,
        role=Role.user,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return user


@router.post("/login", response_model=TokenOut)
async def login(
    data: LoginIn,
    db: AsyncSession = Depends(get_db),
):
    user = await db.scalar(
        select(User).where(User.username == data.username)
    )

    if (
        not user
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(401, "Login yoki parol noto'g'ri")

    return {"access_token": create_access_token(user.id)}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user
