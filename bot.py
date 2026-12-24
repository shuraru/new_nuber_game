
import asyncio
import hashlib
import hmac
import json
import os
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")
PORT = int(os.getenv("PORT", "3000"))

BASE = Path(__file__).resolve().parent
STATIC_DIR = BASE / "static"
STATIC_DIR.mkdir(exist_ok=True)
if not (STATIC_DIR / "index.html").exists():
    (STATIC_DIR / "index.html").write_text(
        "<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
        "<title>Генератор номеров</title></head><body style='background:#0b1524;color:#cfe3ff;"
        "font-family:sans-serif;padding:24px'>"
        "<h2>Файл static/index.html не найден</h2>"
        "<p>Залейте архив проекта целиком — так, чтобы на хостинге существовала папка static с файлом index.html.</p>"
        "</body></html>",
        encoding="utf-8",
    )

USERS = {}


def default_state(name):
    return {
        "nick": name,
        "money": 10000,
        "btc": 1,
        "inventory": [],
        "favorites": [],
        "collection": {},
        "upgrades": {},
        "tasks": {"date": "", "spin": 0, "sell": 0, "case": 0, "claimed": []},
        "achievements": [],
        "theme": "dark",
        "sound": True,
        "vibro": True,
        "autoclear": False,
        "stats": {"spins": 0, "sold": 0, "earned": 0, "cases": 0, "best": None},
    }


def validate_init_data(init_data: str):
    if not init_data or not BOT_TOKEN:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received = pairs.get("hash", "")
        check_string = "\n".join(
            f"{k}={pairs[k]}" for k in sorted(pairs) if k != "hash"
        )
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, received):
            return None
        user = json.loads(pairs.get("user", "{}"))
        if not user.get("id"):
            return None
        return user
    except Exception:
        return None


async def api_auth(request):
    try:
        data = await request.json()
    except Exception:
        data = {}
    user = validate_init_data(str(data.get("initData", "")))
    if not user:
        return web.json_response({"ok": False, "guest": True})
    tg_id = str(user["id"])
    if tg_id not in USERS:
        USERS[tg_id] = default_state(user.get("first_name") or "Игрок")
    return web.json_response({"ok": True, "tg_id": tg_id, "state": USERS[tg_id]})


async def api_save(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False})
    user = validate_init_data(str(data.get("initData", "")))
    if not user:
        return web.json_response({"ok": False, "guest": True})
    state = data.get("state") or {}
    tg_id = str(user["id"])
    cur = USERS.get(tg_id) or default_state(user.get("first_name") or "Игрок")
    for key, value in state.items():
        if key == "inventory" and isinstance(value, list):
            value = value[:300]
        if key == "favorites" and isinstance(value, list):
            value = value[:100]
        cur[key] = value
    USERS[tg_id] = cur
    return web.json_response({"ok": True})


async def api_top(request):
    rows = [
        {"name": st.get("nick") or "Игрок", "money": int(st.get("money") or 0)}
        for st in USERS.values()
    ]
    rows.sort(key=lambda r: r["money"], reverse=True)
    return web.json_response({"ok": True, "top": rows[:20]})


async def serve_index(request):
    path = STATIC_DIR / "index.html"
    body = path.read_bytes() if path.exists() else b"<!doctype html><meta charset='utf-8'><p style='font-family:sans-serif;padding:24px'>Файл static/index.html не найден. Залейте архив целиком.</p>"
    return web.Response(
        body=body,
        content_type="text/html",
        charset="utf-8",
        headers={"Cache-Control": "no-store"},
    )


def game_button():
    if not WEBAPP_URL.startswith("https://"):
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))]]
    )


def reply_kb():
    if not WEBAPP_URL.startswith("https://"):
        return None
    rows = [
        [KeyboardButton(text="🎮 Играть")],
        [KeyboardButton(text="🎰 Кейсы"), KeyboardButton(text="🔒 Сейф")],
        [KeyboardButton(text="🏆 Топ"), KeyboardButton(text="⚙️ Настройки")],
    ]
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=rows)


WELCOME = (
    "🎰 <b>Генератор номеров</b>\n\n"
    "Крути телефонные номера, продавай редкие и открывай кейсы!\n\n"
    "Все кнопки ниже и под сообщениями открывают игру. Гость — одноразовый аккаунт: "
    "выйдешь — прогресс обнулится. Чтобы сохраняться — играй из Telegram."
)

reply_markup = game_button()


async def cmd_start(message: types.Message):
    await message.answer(WELCOME, reply_markup=reply_markup)


async def any_message(message: types.Message):
    await message.answer(WELCOME, reply_markup=reply_markup)


async def main():
    if not BOT_TOKEN:
        print("ОШИБКА: не заполнен BOT_TOKEN в .env")
        return
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.message.register(cmd_start, CommandStart())
    dp.message.register(any_message)

    try:
        if WEBAPP_URL.startswith("https://"):
            await bot.set_my_commands(
                [types.BotCommand(command="start", description="Открыть игру")]
            )
    except Exception as e:
        print("Команды бота не установлены:", e)

    app = web.Application()
    app.router.add_get("/", serve_index)
    app.router.add_get("/static/index.html", serve_index)
    app.router.add_post("/api/auth", api_auth)
    app.router.add_post("/api/save", api_save)
    app.router.add_get("/api/top", api_top)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"Веб-сервер запущен на порту {PORT}")
    if WEBAPP_URL.startswith("https://"):
        print(f"Ссылка на игру: {WEBAPP_URL}")
    else:
        print("WEBAPP_URL не задан — кнопки игры недоступны, заполните .env")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
