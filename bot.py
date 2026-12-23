import asyncio
import logging
import os
import socket

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import (KeyboardButton, ReplyKeyboardMarkup, WebAppInfo,
                           InlineKeyboardButton, InlineKeyboardMarkup)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PORT = int(os.getenv("PORT", "8080"))

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("phonegen")


def app_url() -> str:
    if WEBAPP_URL:
        return WEBAPP_URL
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return "http://%s:%d/static/index.html" % (ip, PORT)


URL = app_url()
WAPP = WebAppInfo(url=URL)


def main_kb() -> ReplyKeyboardMarkup:
    rows = []
    for t in ("Играть", "Инвентарь", "Кейсы", "Топ", "Настройки"):
        rows.append([KeyboardButton(text=t, web_app=WAPP)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, is_persistent=True)


async def start_cmd(message, bot: Bot):
    ik = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Играть", web_app=WAPP)]])
    await message.answer(
        "Генератор номеров РФ\nКрутите номера, продавайте их, открывайте кейсы и собирайте телефоны.",
        reply_markup=ik,
    )
    await message.answer("Все кнопки ниже открывают игру.", reply_markup=main_kb())


async def any_cmd(message):
    await message.answer("Открываю игру.", reply_markup=main_kb())


def make_app() -> web.Application:
    app = web.Application()

    async def index(_):
        return web.FileResponse("static/index.html")

    app.router.add_get("/", index)
    app.router.add_get("/static/index.html", index)
    app.router.add_static("/static/", "static")
    return app


async def main():
    if not BOT_TOKEN:
        raise SystemExit("Заполните BOT_TOKEN в .env")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.message.register(start_cmd, CommandStart())
    dp.message.register(any_cmd)

    app = make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("WebApp: %s", URL)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
