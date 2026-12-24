# -*- coding: utf-8 -*-
"""Генератор номеров РФ — Telegram-бот + мини-приложение."""
import asyncio
import hashlib
import hmac
import json
import os
import urllib.parse

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, ReplyKeyboardMarkup, WebAppInfo,
)
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PORT = int(os.getenv("PORT", "3000"))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)

FALLBACK_HTML = (
    "<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    "<title>Генератор номеров РФ</title>"
    "<style>body{background:#0d1117;color:#e8eef5;font-family:sans-serif;"
    "display:flex;align-items:center;justify-content:center;height:100dvh;"
    "margin:0;text-align:center;padding:24px;box-sizing:border-box}"
    "div{max-width:420px}</style></head><body><div>"
    "<h2>Файл static/index.html не найден</h2>"
    "<p>Бот работает, но страница игры не залилась на хостинг. "
    "Перезалей архив целиком, включая папку static, и перезапусти контейнер.</p>"
    "</div></body></html>"
)


def game_url() -> str:
    u = WEBAPP_URL.rstrip("/")
    if not u:
        return ""
    if u.endswith(".html"):
        return u
    return u + "/static/index.html"


def verify_init_data(init_data: str):
    """Проверяет подпись initData из Telegram WebApp."""
    if not init_data or not BOT_TOKEN:
        return None
    try:
        pairs = sorted(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        d = dict(pairs)
        if "hash" not in d:
            return None
        check = "\n".join(f"{k}={v}" for k, v in pairs if k != "hash")
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        h = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if h != d["hash"]:
            return None
        return json.loads(d.get("user", "{}"))
    except Exception:
        return None


async def handle_auth(request):
    try:
        data = await request.json()
    except Exception:
        data = {}
    user = verify_init_data(data.get("initData", ""))
    if user:
        return web.json_response({
            "ok": True,
            "user": {
                "id": user.get("id"),
                "name": user.get("first_name") or user.get("username") or "Игрок",
            },
        })
    return web.json_response({"ok": False})


async def handle_root(request):
    raise web.HTTPFound("/static/index.html")


async def handle_fallback(request):
    return web.Response(text=FALLBACK_HTML, content_type="text/html")


def build_web_app():
    app = web.Application()
    app.router.add_get("/", handle_root)
    app.router.add_get("/static", handle_fallback)
    app.router.add_get("/static/", handle_fallback)
    app.router.add_post("/api/auth", handle_auth)
    app.router.add_static("/static/", STATIC_DIR)
    return app


bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML)) if BOT_TOKEN else None
dp = Dispatcher()

def open_kb():
    u = game_url()
    if not u:
        return None
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=u))]],
        resize_keyboard=True,
    )

def open_inline():
    u = game_url()
    if not u:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=u))]
    ])

WELCOME = "🎰 <b>Генератор номеров РФ</b>\n\nНажми кнопку, чтобы открыть игру:"


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    try:
        await message.answer(WELCOME, reply_markup=open_inline() or open_kb())
    except Exception:
        pass


@dp.message()
async def any_message(message: types.Message):
    try:
        await message.answer(WELCOME, reply_markup=open_inline() or open_kb())
    except Exception:
        pass


async def main():
    if not BOT_TOKEN:
        print("!! BOT_TOKEN не задан в .env — бот не запущен, работает только веб-сервер")
    app = build_web_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
    await site.start()
    print(f"Веб-сервер запущен на порту {PORT}. Ссылка на игру: {game_url() or '(задай WEBAPP_URL в .env)'}")

    if bot:
        try:
            await bot.set_my_commands([
                types.BotCommand(command="start", description="Открыть игру"),
            ])
        except Exception:
            pass
        await bot.delete_webhook(drop_pending_updates=False)
        print("Бот запущен: любая кнопка и любое сообщение ведут в игру")
        await dp.start_polling(bot)
    else:
        while True:
            await asyncio.sleep(3600)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
