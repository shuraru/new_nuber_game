# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + веб-приложение. v19"""
import asyncio, os, logging
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import (Message, InlineKeyboardMarkup, InlineKeyboardButton,
                           ReplyKeyboardMarkup, KeyboardButton, WebAppInfo,
                           BotCommand, MenuButtonWebApp)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def load_env(path=".env"):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
    except FileNotFoundError:
        pass

load_env()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
try:
    PORT = int(os.getenv("PORT", "8080"))
except ValueError:
    PORT = 8080

def page_url() -> str:
    raw = os.getenv("WEBAPP_URL", "").strip()
    if not raw:
        raw = os.getenv("RENDER_EXTERNAL_URL", "").strip() or f"http://localhost:{PORT}"
    raw = raw.rstrip("/")
    if raw.endswith(".html"):
        return raw
    if raw.endswith("/static"):
        return raw + "/index.html"
    return raw + "/static/index.html"

# --- страховка: папка static обязана существовать, иначе aiohttp падает ---
FALLBACK = ("<!doctype html><meta charset='utf-8'>"
            "<body style='background:#0b0e14;color:#e8edf5;font-family:sans-serif;"
            "display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<div style='text-align:center'>🎮 Генератор номеров РФ<br><br>"
            "Файл static/index.html не найден.<br>Залей архив целиком, вместе с папкой static."
            "</div></body>")
os.makedirs("static", exist_ok=True)
if not os.path.exists("static/index.html"):
    with open("static/index.html", "w", encoding="utf-8") as f:
        f.write(FALLBACK)

SAFE_EXT = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
            ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".ico": "image/x-icon"}

async def serve(req: web.Request):
    tail = (req.match_info.get("tail") or "index.html").lstrip("/")
    if not tail:
        tail = "index.html"
    path = os.path.normpath(os.path.join("static", tail))
    if not path.startswith(os.path.abspath("static")) or not os.path.isfile(path):
        return web.Response(status=404, text="404")
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        body = f.read()
    return web.Response(body=body, content_type=SAFE_EXT.get(ext, "application/octet-stream"))

async def start_web():
    app = web.Application()
    app.router.add_get("/", serve)
    app.router.add_get("/static/{tail:.*}", serve)
    try:
        app.router.add_static("/static/", "static")
    except Exception as e:
        logging.warning("add_static пропущен: %s (страницу отдаёт ручной роут)", e)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info("Веб-сервер поднят на порту %s", PORT)

bot = Bot(TOKEN) if TOKEN else None
dp = Dispatcher()

WELCOME = ("🎰 <b>Генератор номеров РФ</b>\n\n"
           "Крути номера, продавай их, открывай кейсы и собирай шкаф телефонов.\n"
           "Нажми кнопку ниже, чтобы играть!")

def main_kb():
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text="🎮 Играть"), KeyboardButton(text="📦 Инвентарь")],
        [KeyboardButton(text="🎰 Кейсы"), KeyboardButton(text="🏆 Топ")],
        [KeyboardButton(text="⚙️ Настройки")]
    ])

def open_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=page_url()))
    ]])

@dp.message()
async def any_message(m: Message):
    """Отвечает на /start и вообще на любое сообщение — кнопкой в игру."""
    try:
        await m.answer(WELCOME, reply_markup=main_kb())
    except Exception:
        logging.exception("не отправил приветствие")
    try:
        await m.answer("Нажми кнопку, чтобы открыть игру:", reply_markup=open_kb())
    except Exception:
        logging.exception("не отправил кнопку игры")

async def main():
    if not TOKEN:
        raise SystemExit("Заполни BOT_TOKEN в .env")
    try:
        await bot.set_my_commands([BotCommand(command="start", description="Открыть игру")])
    except Exception:
        pass
    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Играть", web_app=WebAppInfo(url=page_url())))
    except Exception:
        pass
    await start_web()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
