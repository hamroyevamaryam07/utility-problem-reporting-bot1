
import asyncio
import os

import httpx
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    MenuButtonWebApp,
    WebAppInfo
)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings


load_dotenv()

# RENDER BACKEND MANZILI
API_URL = os.getenv(
    "API_URL",
    "http://127.0.0.1:8000"
).rstrip("/") + "/api/v1/bot/reports"

# NETLIFY SAYT MANZILI
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()


class ReportForm(StatesGroup):
    utility = State()
    address = State()
    description = State()


# ASOSIY MENYU
def main_keyboard():
    kb = ReplyKeyboardBuilder()

    kb.button(
        text="📝 Murojaat yuborish",
        web_app=WebAppInfo(url=WEBAPP_URL)
    )

    kb.button(text="❓ Yordam")

    kb.adjust(1)

    return kb.as_markup(resize_keyboard=True)


# XIZMAT TURINI TANLASH
def utility_keyboard():
    kb = ReplyKeyboardBuilder()

    kb.button(text="⚡ Elektr")
    kb.button(text="🔥 Gaz")
    kb.button(text="💧 Suv")
    kb.button(text="❌ Bekor qilish")

    kb.adjust(2, 1, 1)

    return kb.as_markup(resize_keyboard=True)


# START
async def start(message: Message):
    await message.answer(
        "Assalomu alaykum! 👋\n\n"
        "Utility Service botiga xush kelibsiz.\n\n"
        "Elektr, gaz va suv bilan bog‘liq "
        "muammolaringizni bizga yuborishingiz mumkin.",
        reply_markup=main_keyboard()
    )


# MUROJAAT BOSHLASH
async def begin_report(message: Message, state: FSMContext):
    await state.set_state(ReportForm.utility)

    await message.answer(
        "Muammo turini tanlang:",
        reply_markup=utility_keyboard()
    )


# XIZMAT TURINI TANLASH
async def choose_utility(message: Message, state: FSMContext):

    mapping = {
        "⚡ Elektr": "electricity",
        "🔥 Gaz": "gas",
        "💧 Suv": "water",
        "Elektr": "electricity",
        "Gaz": "gas",
        "Suv": "water"
    }

    if message.text in ["❌ Bekor qilish", "Bekor qilish"]:
        await state.clear()
        await message.answer(
            "Murojaat bekor qilindi.",
            reply_markup=main_keyboard()
        )
        return

    if message.text not in mapping:
        await message.answer("Iltimos, menyudan tanlang.")
        return

    await state.update_data(
        utility_type=mapping[message.text]
    )

    await state.set_state(ReportForm.address)

    await message.answer(
        "📍 Muammo manzilini yozing:\n"
        "Viloyat, tuman, ko‘cha va uy raqami."
    )


# MANZIL
async def enter_address(message: Message, state: FSMContext):

    if not message.text or len(message.text.strip()) < 3:
        await message.answer("Iltimos, manzilni to‘liq yozing.")
        return

    await state.update_data(
        address=message.text.strip()
    )

    await state.set_state(ReportForm.description)

    await message.answer(
        "📝 Muammoni batafsil izohlang."
    )


# MUAMMO TAVSIFI VA BACKENDGA YUBORISH
async def enter_description(message: Message, state: FSMContext):

    if not message.text or len(message.text.strip()) < 5:
        await message.answer(
            "Izoh kamida 5 ta belgidan iborat bo‘lsin."
        )
        return

    data = await state.get_data()

    payload = {
        "telegram_id": message.from_user.id,
        "full_name": message.from_user.full_name or "Telegram user",
        "utility_type": data["utility_type"],
        "address": data["address"],
        "description": message.text.strip()
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:

            response = await client.post(
                API_URL,
                json=payload,
                headers={
                    "X-Bot-Secret": settings.bot_api_secret
                }
            )

            response.raise_for_status()

            result = response.json()
            report_id = result["id"]

        await message.answer(
            "✅ Murojaatingiz muvaffaqiyatli qabul qilindi!\n\n"
            f"📌 Murojaat raqami: #{report_id}",
            reply_markup=main_keyboard()
        )

    except Exception as error:

        print(f"Backend xatosi: {error}")

        await message.answer(
            "❌ Murojaat yuborilmadi.\n"
            "Iltimos, keyinroq qayta urinib ko‘ring.",
            reply_markup=main_keyboard()
        )

    await state.clear()


# YORDAM
async def help_command(message: Message):

    await message.answer(
        "📌 Yordam\n\n"
        "Murojaat yuborish tugmasini bosing.\n"
        "Sayt orqali elektr, gaz yoki suv muammosini "
        "yuborishingiz mumkin.\n\n"
        "Savollar bo‘lsa, administratorga murojaat qiling."
    )


# BEKOR QILISH
async def cancel(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(
        "Murojaat bekor qilindi.",
        reply_markup=main_keyboard()
    )


# BOTNI ISHGA TUSHIRISH
async def main():

    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN kiritilmagan!")

    if not settings.bot_api_secret:
        raise RuntimeError("BOT_API_SECRET kiritilmagan!")

    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL noto‘g‘ri yoki kiritilmagan!")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    dp = Dispatcher()

    # TELEGRAM MENU WEB APP
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text="Murojaat",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    )

    # HANDLERS
    dp.message.register(start, CommandStart())

    dp.message.register(
        cancel,
        Command("cancel")
    )

    dp.message.register(
        begin_report,
        F.text == "Murojaat yuborish"
    )

    dp.message.register(
        begin_report,
        F.text == "📝 Murojaat yuborish"
    )

    dp.message.register(
        help_command,
        F.text == "Yordam"
    )

    dp.message.register(
        help_command,
        F.text == "❓ Yordam"
    )

    dp.message.register(
        choose_utility,
        ReportForm.utility
    )

    dp.message.register(
        enter_address,
        ReportForm.address
    )

    dp.message.register(
        enter_description,
        ReportForm.description
    )

    print("Utility Service bot ishga tushdi!")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
