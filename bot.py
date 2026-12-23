import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, WebAppInfo
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not TOKEN:
        print("Заполни BOT_TOKEN в файле .env")
        return
    if not WEBAPP_URL:
        print("ВНИМАНИЕ: WEBAPP_URL не задан — кнопка «Играть» не откроет мини-приложение")

    bot = Bot(TOKEN)
    dp = Dispatcher()

    def game_keyboard() -> ReplyKeyboardMarkup:
        if WEBAPP_URL:
            button = KeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=WEBAPP_URL))
        else:
            button = KeyboardButton(text="🎮 Играть")
        return ReplyKeyboardMarkup(keyboard=[[button]], resize_keyboard=True)

    @dp.message(CommandStart())
    async def cmd_start(message: Message) -> None:
        await message.answer(
            "Добро пожаловать в «Генератор номеров»!\n"
            "Жми «Играть» — и крути номера.",
            reply_markup=game_keyboard(),
        )

    @dp.message(F.web_app_data)
    async def from_webapp(message: Message) -> None:
        await message.answer("Принято!")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
