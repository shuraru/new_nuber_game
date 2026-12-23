import os
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)


def load_env():
    if os.path.exists(".env"):
        with open(".env", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


load_env()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()

bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
dp = Dispatcher()


def play_keyboard():
    if WEBAPP_URL:
        btn = KeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=WEBAPP_URL))
        return ReplyKeyboardMarkup(
            keyboard=[[btn]], resize_keyboard=True, input_field_placeholder="Команды бота"
        )
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="🎮 Играть")]], resize_keyboard=True)


@dp.message(CommandStart())
async def cmd_start(message: Message):
    if not WEBAPP_URL:
        await message.answer(
            "Игра готова, но адрес страницы не настроен.\n"
            "Открой .env на хостинге и впиши:\n"
            "WEBAPP_URL=https://адрес-твоего-хостинга/static/index.html\n"
            "Затем перезапусти контейнер и нажми /start снова."
        )
        return
    await message.answer(
        "👋 Генератор мобильных номеров\n\n"
        "Тапай по экрану — крути номера, продавай их, открывай кейсы и собирай шкаф телефонов.\n"
        "Заходи 7 дней подряд — на 7-й день получишь iPhone SE.",
        reply_markup=play_keyboard(),
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Как играть:\n"
        "• Тап по экрану — крутка номера (100 ₽)\n"
        "• Продавай номера в инвентаре или через автопродажу\n"
        "• Кейсы — шанс на дорогие номера и телефоны\n"
        "• Шкаф — вставляй симки в телефоны\n"
        "• 7 дней входа — iPhone SE\n\n"
        "Заходи через кнопку 🎮 Играть."
    )


@dp.message(F.web_app_data)
async def web_app_data(message: Message):
    await message.answer("Принято!")


@dp.message()
async def fallback(message: Message):
    if message.text == "🎮 Играть":
        await cmd_start(message)
        return
    await message.answer("Нажми /start или кнопку 🎮 Играть.")


async def main():
    if not BOT_TOKEN:
        raise SystemExit("Впиши BOT_TOKEN в файл .env")
    if bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
