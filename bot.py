# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + веб-сервер в одном файле."""
import asyncio
import hashlib
import hmac
import json
import os
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

BASE = Path(__file__).resolve().parent
STATIC_DIR = BASE / "static"
DATA_FILE = BASE / "data.json"

load_dotenv(BASE / ".env")
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PORT = int(os.getenv("PORT", "3000"))

STUB = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>Генератор номеров РФ</title></head>
<body style="background:#101b14;color:#e8f5ec;font-family:sans-serif;
display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
<div style="text-align:center;padding:20px">
<h2>Файл static/index.html не найден</h2>
<p>Залейте архив на хостинг целиком (кнопка «Залить новый архив») и перезапустите контейнер.</p>
</div></body></html>"""


def ensure_static() -> None:
    STATIC_DIR.mkdir(exist_ok=True)
    idx = STATIC_DIR / "index.html"
    if not idx.exists() or idx.stat().st_size < 200:
        idx.write_text(STUB, encoding="utf-8")


def validate_init_data(init_data: str) -> dict | None:
    """Проверяет подпись Telegram WebApp initData."""
    if not init_data:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:
        return None
    if "hash" not in pairs:
        return None
    received_hash = pairs.pop("hash")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if BOT_TOKEN and not hmac.compare_digest(calc, received_hash):
        return None
    try:
        user = json.loads(pairs.get("user", "{}"))
    except Exception:
        user = {}
    uid = user.get("id")
    if not uid:
        return None
    name = (user.get("first_name") or "").strip() or "Игрок"
    return {"id": uid, "name": name}


def load_db() -> dict:
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"users": {}}


def save_db(db: dict) -> None:
    DATA_FILE.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")


async def h_index(request: web.Request) -> web.FileResponse:
    ensure_static()
    resp = web.FileResponse(STATIC_DIR / "index.html")
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    return resp


async def h_auth(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    info = validate_init_data(str(body.get("initData", "")))
    if info is None:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    db = load_db()
    u = db["users"].setdefault(str(info["id"]), {})
    u["name"] = info["name"]
    u.setdefault("money", 0)
    save_db(db)
    return web.json_response({"ok": True, "id": info["id"], "name": info["name"]})


async def h_state_save(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False}, status=400)
    info = validate_init_data(str(body.get("initData", "")))
    if info is None:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    data = body.get("data")
    if not isinstance(data, dict):
        return web.json_response({"ok": False}, status=400)
    db = load_db()
    u = db["users"].setdefault(str(info["id"]), {})
    u["name"] = info["name"]
    u["data"] = data
    u["money"] = int(data.get("money", 0) or 0)
    u["btc"] = float(data.get("btc", 0) or 0)
    save_db(db)
    return web.json_response({"ok": True})


async def h_state_load(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False}, status=400)
    info = validate_init_data(str(body.get("initData", "")))
    if info is None:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    db = load_db()
    u = db["users"].get(str(info["id"]), {})
    return web.json_response({"ok": True, "name": u.get("name", "Игрок"),
                              "data": u.get("data")})


async def h_leaderboard(request: web.Request) -> web.Response:
    db = load_db()
    rows = []
    for uid, u in db["users"].items():
        money = u.get("money", 0)
        if money > 0:
            rows.append({"name": u.get("name", "Игрок"), "money": money})
    rows.sort(key=lambda r: -r["money"])
    return web.json_response({"ok": True, "top": rows[:20]})


async def run_web() -> None:
    ensure_static()
    app = web.Application()
    app.router.add_get("/", h_index)
    app.router.add_get("/index.html", h_index)
    app.router.add_static("/static/", STATIC_DIR)
    app.router.add_post("/api/auth", h_auth)
    app.router.add_post("/api/state", h_state_save)
    app.router.add_post("/api/state-load", h_state_load)
    app.router.add_get("/api/leaderboard", h_leaderboard)

    async def h_404(request: web.Request) -> web.Response:
        resp = web.Response(status=404)
        resp.content_type = "text/html"
        resp.charset = "utf-8"
        resp.text = "<meta charset='utf-8'>Страница не найдена"
        return resp

    app.router.add_route("*", "/{tail:.*}", h_404)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"Веб-сервер запущен на порту {PORT}", flush=True)
    print(f"Ссылка на игру: {WEBAPP_URL or 'не задана (WEBAPP_URL в .env)'}", flush=True)
    while True:
        await asyncio.sleep(3600)


async def run_bot(bot: Bot, dp: Dispatcher) -> None:
    @dp.message(CommandStart())
    async def cmd_start(message: Message) -> None:
        await send_game(message, "Привет! Это «Генератор номеров РФ» — крути номера, продавай и собирай коллекцию.")

    @dp.message(F.text)
    async def any_text(message: Message) -> None:
        await send_game(message, "Нажимай на кнопку — игра откроется прямо здесь.")

    async def send_game(message: Message, text: str) -> None:
        kb_reply = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="🎮 Играть")]],
            resize_keyboard=True,
        )
        if WEBAPP_URL:
            kb_inline = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="🎮 Открыть игру", url=WEBAPP_URL)
            ]])
            await message.answer(text, reply_markup=kb_inline)
            await message.answer("Игра запускается кнопкой ниже 👇", reply_markup=kb_reply)
        else:
            await message.answer(
                text + "\n\nВеб-ссылка не настроена: пропишите WEBAPP_URL в .env и перезапустите контейнер.",
                reply_markup=kb_reply,
            )

    print("Бот запущен", flush=True)
    await dp.start_polling(bot)


async def main() -> None:
    ensure_static()
    if not BOT_TOKEN:
        print("ВНИМАНИЕ: BOT_TOKEN не задан в .env — работает только веб-сервер.", flush=True)
        await run_web()
        return
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    asyncio.create_task(run_web())
    await run_bot(bot, dp)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
