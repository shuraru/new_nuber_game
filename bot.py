import os
import asyncio
import logging

from dotenv import load_dotenv
load_dotenv()

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

if not TOKEN:
    raise SystemExit("BOT_TOKEN не задан! Проверь .env")
if not WEBAPP_URL.startswith("https://"):
    raise SystemExit("WEBAPP_URL должен начинаться с https:// — проверь .env")

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


def menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=WEBAPP_URL))],
            [InlineKeyboardButton(text="🏆 Как играть", callback_data="help")],
        ]
    )


@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "🎰 <b>Генератор красивых номеров РФ</b>\n\n"
        "Крути номера, выполняй задания, продавай редкие:\n"
        "• 👑 Джекпот — все цифры одинаковые\n"
        "• 🔥 Эпические — ряды и палиндромы\n"
        "• 💠 Красивые — триплеты\n\n"
        "Вход в игру — через Telegram, топ ждёт!\n"
        "Нажимай «Играть» 👇",
        reply_markup=menu_keyboard(),
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "💰 Крутка стоит 100 ₽ (внутриигровых).\n"
        "💎 Чем реже номер — тем выше цена продажи.\n"
        "📋 Выполняй задания и получай бонусы.\n"
        "🏆 Топ лучших номеров — в приложении.",
        reply_markup=menu_keyboard(),
    )


@dp.callback_query()
async def any_callback(callback):
    await callback.message.answer(
        "💰 Крутка — 100 ₽. Редкий номер — дорогая продажа.\n"
        "Удачных круток!",
        reply_markup=menu_keyboard(),
    )
    await callback.answer()


@dp.message()
async def any_message(message: Message):
    await message.answer(
        "Нажми «Играть», чтобы открыть приложение 👇",
        reply_markup=menu_keyboard(),
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
