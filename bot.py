import os
import asyncio
import logging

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

# Токен: на хостинге задай BOT_TOKEN в настройках окружения,
# иначе впиши его прямо в переменную ниже
TOKEN = os.getenv("BOT_TOKEN", "9167141619:AAFOaX0D6mVq3mi-0lErZvP0Z7xv7w0E0JY")

# Адрес Mini App: твой HTTPS-домен со страницей phone_game.html
WEBAPP_URL = "https://bot-1797616597-7395-haxuvcex.bothost.tech"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


def menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎮 Играть",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ]
        ]
    )


@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "🎰 <b>Красивые номера телефонов</b>\n\n"
        "У тебя есть стартовый капитал — крути номера, "
        "выбивай редкие (триплеты, зеркала, ряды), "
        "коллекционируй и продавай!\n\n"
        "Нажми «Играть», чтобы начать 👇"
    )
    await message.answer(text, reply_markup=menu_keyboard())


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "💰 Крути номера — за крутку платишь.\n"
        "💎 Чем реже номер — тем дороже его можно продать.\n"
        "📦 Всё купленное лежит в инвентаре.\n"
        "🏆 Поднимайся в топе игроков!",
        reply_markup=menu_keyboard(),
    )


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
