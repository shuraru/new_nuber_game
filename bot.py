# -*- coding: utf-8 -*-
"""PhoneGen bot — любая кнопка бота открывает игру."""
import os, logging, asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()

if not WEBAPP_URL:
    render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if render_url:
        WEBAPP_URL = render_url.rstrip("/") + "/static/index.html"

logging.basicConfig(level=logging.INFO)
bot = Bot(BOT_TOKEN)
dp = Dispatcher()


def game_kb() -> types.ReplyKeyboardMarkup:
    """Все кнопки бота ведут в одно и то же приложение."""
    rows = [
        [types.KeyboardButton(text="🎮 Играть", web_app=types.WebAppInfo(url=WEBAPP_URL))],
        [types.KeyboardButton(text="📦 Инвентарь", web_app=types.WebAppInfo(url=WEBAPP_URL)),
         types.KeyboardButton(text="🎁 Кейсы", web_app=types.WebAppInfo(url=WEBAPP_URL))],
        [types.KeyboardButton(text="🏆 Топ", web_app=types.WebAppInfo(url=WEBAPP_URL)),
         types.KeyboardButton(text="⚙️ Настройки", web_app=types.WebAppInfo(url=WEBAPP_URL))],
    ]
    return types.ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


@dp.message(Command("start"))
async def cmd_start(m: types.Message):
    if not WEBAPP_URL:
        await m.answer("Задай WEBAPP_URL в .env — адрес страницы игры.")
        return
    await m.answer("Нажми любую кнопку — откроется игра. Крутка — тап по экрану.", reply_markup=game_kb())


@dp.message()
async def any_message(m: types.Message):
    """Любое сообщение/кнопка — открываем игру."""
    if not WEBAPP_URL:
        await m.answer("Задай WEBAPP_URL в .env — адрес страницы игры.")
        return
    await m.answer("Открываю игру 👇", reply_markup=game_kb())


async def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN не задан в .env")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
