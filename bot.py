# -*- coding: utf-8 -*-
"""
Генератор номеров РФ — Telegram Mini App
Запуск: python bot.py
"""
import os
import json
import hmac
import hashlib
import logging
import asyncio
from pathlib import Path

from aiohttp import web
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)
from aiogram.filters import CommandStart

# ---------- настройки ----------
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")
PORT = int(os.getenv("PORT", "3000"))

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)          # бот сам создаёт папку static
DATA_FILE = BASE_DIR / "data.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("phonegen")

# ---------- хранилище ----------
if DATA_FILE.exists():
    try:
        DB = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        DB = {}
else:
    DB = {}
DB_LOCK = asyncio.Lock()


async def save_db():
    async with DB_LOCK:
        DATA_FILE.write_text(
            json.dumps(DB, ensure_ascii=False), encoding="utf-8"
        )


def get_user(uid: int):
    return DB.setdefault(str(uid), {"name": "Игрок", "state": {}, "bot": False})


# ---------- проверка подписи Telegram ----------
def validate_init_data(init_data: str) -> dict:
    """Стандартная проверка подписи initData. Возвращает dict пользователя или {}."""
    if not init_data:
        return {}
    try:
        pairs = [p.split("=", 1) for p in init_data.split("&") if "=" in p]
        received_hash = ""
        fields = []
        for k, v in pairs:
            if k == "hash":
                received_hash = v
            else:
                fields.append(k + "=" + v)
        fields.sort()
        data_check = "\n".join(fields)
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        if received_hash and hmac.compare_digest(calc, received_hash):
            for k, v in pairs:
                if k == "user":
                    return json.loads(v)
    except Exception:
        pass
    return {}


# ---------- веб-сервер ----------
async def handle_index(request):
    index = STATIC_DIR / "index.html"
    if index.exists():
        return web.Response(
            body=index.read_bytes(),
            content_type="text/html",
            charset="utf-8",
        )
    return web.Response(
        body=(
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Генератор номеров РФ</title></head>"
            "<body style='background:#0d1a12;color:#fff;font-family:sans-serif;"
            "display:flex;justify-content:center;align-items:center;height:100vh;"
            "text-align:center'><div><h2>Генератор номеров РФ</h2>"
            "<p>Файл static/index.html не найден.</p>"
            "<p>Залейте архив на хостинг целиком, вместе с папкой static.</p></div></body></html>"
        ),
        content_type="text/html",
        charset="utf-8",
    )


async def handle_auth(request):
    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    user = validate_init_data(payload.get("initData", ""))
    if not user:
        return web.json_response({"ok": False, "guest": True})
    uid = user.get("id")
    if not uid:
        return web.json_response({"ok": False, "guest": True})
    rec = get_user(uid)
    name = user.get("first_name") or "Игрок"
    if not rec.get("name") or rec["name"] == "Игрок":
        rec["name"] = name
    await save_db()
    return web.json_response(
        {
            "ok": True,
            "guest": False,
            "user": {"id": uid, "name": rec["name"]},
            "state": rec.get("state", {}),
        }
    )


async def handle_state(request):
    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"ok": False}, status=400)
    user = validate_init_data(payload.get("initData", ""))
    if not user or not user.get("id"):
        return web.json_response({"ok": False})
    uid = user["id"]
    rec = get_user(uid)
    rec["state"] = payload.get("state", {}) or {}
    await save_db()
    return web.json_response({"ok": True})


async def handle_leaderboard(request):
    rows = [
        {
            "name": rec.get("name", "Игрок"),
            "money": (rec.get("state", {}) or {}).get("money", 0),
        }
        for rec in DB.values()
        if rec.get("state")
    ]
    rows.sort(key=lambda r: r["money"], reverse=True)
    return web.json_response({"ok": True, "top": rows[:20]})


def build_app():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/index.html", handle_index)
    app.router.add_get("/static/index.html", handle_index)
    app.router.add_post("/api/auth", handle_auth)
    app.router.add_post("/api/state", handle_state)
    app.router.add_get("/api/leaderboard", handle_leaderboard)
    app["static"] = STATIC_DIR  # aiohttp не трогает, путь указывает на реальную папку
    if STATIC_DIR.exists():
        app.router.add_static("/static/", STATIC_DIR)
    return app


# ---------- бот ----------
def webapp_url():
    if not WEBAPP_URL:
        return ""
    return WEBAPP_URL if WEBAPP_URL.startswith("http") else "https://" + WEBAPP_URL


def play_url():
    url = webapp_url()
    if url and not url.endswith((".html", "/")):
        url += "/static/index.html"
    elif url and url.endswith("/"):
        url += "static/index.html"
    return url


def main_keyboard():
    url = play_url()
    rows = []
    if url:
        rows.append([KeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=url))])
    rows.append([KeyboardButton(text="📄 Меню")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def welcome_text(name: str) -> str:
    return (
        "<b>🎰 Генератор номеров РФ</b>\n\n"
        "Привет, <b>" + name + "</b>!\n"
        "Крути номер телефона, продавай редкие, открывай кейсы и поднимайся в топе.\n\n"
        "Нажми кнопку ниже, чтобы играть."
    )


async def send_play(message: Message):
    url = play_url()
    if url:
        try:
            await message.answer(
                "Нажми кнопку, чтобы открыть игру:",
                reply_markup=ReplyKeyboardMarkup(
                    keyboard=[[KeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=url))]],
                    resize_keyboard=True,
                ),
            )
        except Exception as e:
            log.warning("Кнопка не отправилась: %s", e)
            await message.answer("Открой игру: " + url)
    else:
        await message.answer(
            "Не задан WEBAPP_URL в .env — добавь адрес хостинга и перезапусти контейнер."
        )


async def cmd_start(message: Message, bot: Bot):
    try:
        user = DB.get(str(message.from_user.id))
        if user is None:
            user = get_user(message.from_user.id)
        name = user.get("name", "Игрок")
        await message.answer(welcome_text(name), reply_markup=main_keyboard())
        await send_play(message)
        await save_db()
    except Exception as e:
        log.exception("Ошибка в /start: %s", e)
        await message.answer("Нажми кнопку, чтобы открыть игру:")
        try:
            await send_play(message)
        except Exception:
            pass


async def any_message(message: Message):
    try:
        await send_play(message)
        await save_db()
    except Exception as e:
        log.exception("Ошибка ответа: %s", e)


# ---------- запуск ----------
async def start_web():
    runner = web.AppRunner(build_app())
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
    await site.start()
    log.info("Веб-сервер запущен на порту %s", PORT)


async def main():
    if not BOT_TOKEN:
        log.error("BOT_TOKEN не задан! Заполните .env")
        return
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    dp.message.register(cmd_start, CommandStart())
    dp.message.register(any_message, F.text)

    await start_web()
    log.info("Бот запущен. Ссылка на игру: %s", play_url() or "не задана")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        log.info("Остановлено")
