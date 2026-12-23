import os
import logging

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

# Токен: на хостинге задай BOT_TOKEN в настройках окружения,
# иначе впиши его прямо в переменную ниже
TOKEN = os.getenv("BOT_TOKEN", "9167141619:AAH9mQsKqSHj1yaSteKeZ4JJYoGGnJPgh1I")

# Адрес Mini App: твой HTTPS-домен со страницей phone_game.html
WEBAPP_URL = "https://bot-1797616597-7395-haxuvcex.bothost.tech"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

bot = Bot(token=TOKEN)
dp = Dispatcher()
