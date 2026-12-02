
import asyncio
import os

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    WebAppInfo,
)
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings


load_dotenv()

WEBAPP_URL = os.getenv(
    "WEBAPP_URL",
    "https://frolicking-centaur-716c31.netlify.app/"
).strip()


def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📝 Murojaat yuborish",
                    web_app=WebAppInfo(url=WEBAPP_URL)
                )
            ],
            [
                KeyboardButton(text="ℹ️ Yordam")
            ]
        ],
        resize_keyboard=True
    )


async def start(message: Message):
    await message.answer(
        "Assalomu alaykum! 👋\n\n"
        "Utility Service botiga xush kelibsiz.\n\n"
        "Elektr, gaz va suv bilan bog‘liq muammolaringizni "
        "saytimiz orqali yuborishingiz mumkin.\n\n"
        "Murojaat yuborish tugmasini bosing.",
        reply_markup=main_keyboard()
    )


async def help_command(message: Message):
    await message.answer(
        "ℹ️ Yordam\n\n"
        "📝 Murojaat yuborish tugmasini bosing.\n"
        "Ochilgan saytda xizmat turini tanlang, manzil va "
        "muammo tavsifini kiriting.\n\n"
        "Murojaatingiz tizimga yuboriladi."
    )


async def main():
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN kiritilmagan!")

    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL noto‘g‘ri!")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    dp = Dispatcher()

    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text="Murojaat",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    )

    dp.message.register(start, CommandStart())
    dp.message.register(help_command, Command("help"))
    dp.message.register(
        help_command,
        lambda message: message.text == "ℹ️ Yordam"
    )

    print("Utility Service yangi bot versiyasi ishga tushdi!")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
