
import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import httpx

from app.config import settings


API_URL = os.getenv(
    "API_URL",
    "http://127.0.0.1:8000"
).rstrip("/") + "/api/v1/bot/reports"


class ReportForm(StatesGroup):
    utility = State()
    address = State()
    description = State()


def main_keyboard():
    kb = ReplyKeyboardBuilder()
    kb.button(text="📝 Murojaat yuborish")
    kb.button(text="ℹ️ Yordam")
    kb.adjust(1)
    return kb.as_markup(resize_keyboard=True)


def utility_keyboard():
    kb = ReplyKeyboardBuilder()
    kb.button(text="⚡ Elektr")
    kb.button(text="🔥 Gaz")
    kb.button(text="💧 Suv")
    kb.button(text="❌ Bekor qilish")
    kb.adjust(2, 1, 1)
    return kb.as_markup(resize_keyboard=True)


async def start(message: Message):
    await message.answer(
        "Assalomu alaykum! Utility Service botiga xush kelibsiz.\n"
        "Elektr, gaz yoki suv muammosi bo‘yicha murojaat yuborishingiz mumkin.",
        reply_markup=main_keyboard(),
    )


async def begin_report(message: Message, state: FSMContext):
    await state.set_state(ReportForm.utility)
    await message.answer(
        "Muammo turini tanlang:",
        reply_markup=utility_keyboard()
    )


async def choose_utility(message: Message, state: FSMContext):
    mapping = {
        "⚡ Elektr": "electricity",
        "🔥 Gaz": "gas",
        "💧 Suv": "water"
    }

    if message.text == "❌ Bekor qilish":
        await state.clear()
        await message.answer(
            "Murojaat bekor qilindi.",
            reply_markup=main_keyboard()
        )
        return

    if message.text not in mapping:
        await message.answer("Iltimos, menyudagi xizmatlardan birini tanlang.")
        return

    await state.update_data(utility_type=mapping[message.text])
    await state.set_state(ReportForm.address)
    await message.answer("Muammo manzilini yozing (viloyat, tuman, ko‘cha, uy).")


async def enter_address(message: Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 3:
        await message.answer("Iltimos, manzilni to‘liq yozing.")
        return

    await state.update_data(address=message.text.strip())
    await state.set_state(ReportForm.description)
    await message.answer("Muammoni batafsil izohlang.")


async def enter_description(message: Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 5:
        await message.answer("Izoh kamida 5 belgidan iborat bo‘lsin.")
        return

    data = await state.get_data()

    payload = {
        "telegram_id": message.from_user.id,
        "full_name": message.from_user.full_name or "Telegram user",
        "utility_type": data["utility_type"],
        "address": data["address"],
        "description": message.text.strip(),
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                API_URL,
                json=payload,
                headers={"X-Bot-Secret": settings.bot_api_secret},
            )

        response.raise_for_status()
        report_id = response.json()["id"]

        await message.answer(
            f"✅ Murojaatingiz qabul qilindi!\n"
            f"Raqami: <b>#{report_id}</b>",
            reply_markup=main_keyboard(),
        )

    except Exception as error:
        print(f"Murojaat yuborishda xato: {error}")
        await message.answer(
            "Murojaat yuborilmadi. Keyinroq qayta urinib ko‘ring."
        )

    await state.clear()


async def help_command(message: Message):
    await message.answer(
        "Murojaat yuborish uchun 📝 Murojaat yuborish tugmasini bosing."
    )


async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=main_keyboard())


async def main():
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN kiritilmagan!")

    bot = Bot(
        settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    dp = Dispatcher()

    dp.message.register(start, CommandStart())
    dp.message.register(cancel, Command("cancel"))
    dp.message.register(begin_report, F.text == "📝 Murojaat yuborish")
    dp.message.register(help_command, F.text == "ℹ️ Yordam")
    dp.message.register(choose_utility, ReportForm.utility)
    dp.message.register(enter_address, ReportForm.address)
    dp.message.register(enter_description, ReportForm.description)

    print("Telegram bot ishga tushdi...")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

