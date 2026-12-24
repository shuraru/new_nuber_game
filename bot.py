# -*- coding: utf-8 -*-
"""Генератор номеров РФ — Telegram Mini App (восстановленная сборка v15)."""
import asyncio, logging, os
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bot")

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (Message, ReplyKeyboardMarkup, KeyboardButton,
                           InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PUBLIC_URL = os.getenv("PUBLIC_URL", "").strip()
PORT = int(os.getenv("PORT", "8080"))

BASE = Path(__file__).resolve().parent
STATIC_DIR = BASE / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
INDEX = STATIC_DIR / "index.html"
if not INDEX.exists():
    INDEX.write_text(
        "<html><body style='background:#0d1117;color:#fff;font-family:sans-serif;"
        "display:flex;align-items:center;justify-content:center;height:100vh'>"
        "<div style='text-align:center'>Файл static/index.html не найден.<br>"
        "Перезалей архив на хостинг ЦЕЛИКОМ, вместе с папкой static.</div></body></html>",
        encoding="utf-8")

def game_url() -> str:
    u = WEBAPP_URL or PUBLIC_URL
    if u:
        if not u.startswith("http"):
            u = "https://" + u
        u = u.rstrip("/")
        if not u.endswith((".html", "/")):
            u += "/static/index.html"
        elif u.endswith("/"):
            u += "static/index.html"
        return u
    return f"https://localhost:{PORT}/static/index.html"

WELCOME = ("🎰 <b>Генератор номеров РФ</b>\n\n"
           "Крути номера, собирай коллекцию, открывай кейсы и луть телефоны.\n"
           "Жми кнопку ниже — игра откроется сразу, вход через Telegram автоматический.")

def game_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=game_url()))
    ]])

def menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=game_url()))]],
        resize_keyboard=True, is_persistent=True)

dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(m: Message):
    try:
        await m.answer(WELCOME, reply_markup=menu_kb())
        await m.answer("Нажми кнопку, чтобы открыть игру:", reply_markup=game_kb())
    except Exception as e:
        log.exception("start error: %s", e)

@dp.message()
async def any_message(m: Message):
    """Любое сообщение в боте открывает игру."""
    try:
        await m.answer("Нажми кнопку, чтобы открыть игру:", reply_markup=game_kb())
    except Exception as e:
        log.exception("msg error: %s", e)

@dp.errors()
async def on_err(ev):
    log.exception("handler error: %s", ev.exception)
    return True

async def serve_static():
    """Раздаём страницу игры сами — папка static создаётся автоматически."""
    from aiohttp import web as aw
    async def idx(req):
        return aw.FileResponse(INDEX)
    app = aw.Application()
    app.router.add_get("/static", idx)
    app.router.add_get("/static/", idx)
    app.router.add_get("/static/index.html", idx)
    app.router.add_get("/", idx)
    runner = aw.AppRunner(app)
    await runner.setup()
    await aw.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Страница игры: http://0.0.0.0:%s/static/index.html", PORT)

async def main():
    if not TOKEN:
        log.error("BOT_TOKEN пуст! Заполни .env и перезапусти контейнер.")
        return
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    url = game_url()
    if WEBAPP_URL or PUBLIC_URL:
        log.info("Ссылка на игру: %s", url)
    else:
        log.warning("WEBAPP_URL не задан — кнопки ведут на локальный адрес. "
                    "Укажи в .env WEBAPP_URL=https://твой-домен/static/index.html")
    await serve_static()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
