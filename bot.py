import asyncio
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, WebAppInfo, KeyboardButton,
    ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton,
)

TOKEN = "9167141619:AAH9mQsKqSHj1yaSteKeZ4JJYoGGnJPgh1I"
WEBAPP_URL = "https://bot-1798018612-8063-haxuvcex.bothost.tech/"

bot = Bot(token=TOKEN)
dp = Dispatcher()

WELCOME = (
    "🎰 <b>Красивые номера</b>\n\n"
    "Крути номера телефонов, получай редкие комбинации "
    "(триплеты, зеркала, ряды), продавай их и собирай коллекцию!\n\n"
    "· Стартовый капитал — 5 000 ₽\n"
    "· Чем реже номер — тем дороже\n"
    "· Задания и топ игроков ждут тебя"
)


@dp.message(CommandStart())
async def cmd_start(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(
                text="🎮 Играть",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )],
            [KeyboardButton(text="ℹ️ Как играть")],
        ],
        resize_keyboard=True,
    )
    await message.answer(WELCOME, reply_markup=kb)


@dp.message(F.web_app_data)
async def webapp_data(message: Message):
    """Принимаем данные из мини-приложения (заготовка для бэкенда)."""
    await message.answer(f"Получено из приложения: {message.web_app_data.data}")


@dp.message(F.text == "ℹ️ Как играть")
async def how_to_play(message: Message):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="🎮 Открыть игру",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )]
        ]
    )
    await message.answer(
        "💡 <b>Как играть</b>\n\n"
        "1. Каждая прокрутка стоит 500 ₽\n"
        "2. Редкость номера: Обычный → Красивый → Элитный → Золотой → Платиновый\n"
        "3. Паттерны повышают цену: триплет, ряд, зеркало, двойные пары\n"
        "4. Продавай номера за 70% оценки или оставляй в коллекцию\n"
        "5. Выполняй задания и поднимайся в топе!",
        reply_markup=kb,
    )


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
