# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + мини-приложение."""
import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup,
    InlineKeyboardButton, WebAppInfo, MenuButtonWebApp, BotCommand,
)
from aiogram.utils.web_app import safe_parse_webapp_init_data
from aiogram.utils import markdown as md

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
PORT = int(os.getenv("PORT", "3000"))
RAW_URL = os.getenv("WEBAPP_URL", "").strip()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("phonegen")

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(STATIC_DIR, exist_ok=True)  # бот сам создаёт папку — контейнер не падает
INDEX_PATH = os.path.join(STATIC_DIR, "index.html")
if not os.path.exists(INDEX_PATH):
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset='utf-8'>"
                "<body style='background:#0f1420;color:#e8ecf4;font-family:sans-serif;"
                "display:flex;align-items:center;justify-content:center;height:100vh;margin:0'>"
                "<div>Файл static/index.html не найден. Перезалей архив целиком.</div></body>")


def game_url():
    u = RAW_URL
    if not u:
        return None
    if not u.startswith("http"):
        u = "https://" + u
    if "/static/" not in u:
        u = u.rstrip("/") + "/static/index.html"
    return u


def game_button(url):
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=url))
    ]])


def main_keyboard(url):
    if not url:
        return None
    wa = WebAppInfo(url=url)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎮 Играть", web_app=wa)],
            [KeyboardButton(text="📦 Инвентарь", web_app=wa),
             KeyboardButton(text="🎁 Кейсы", web_app=wa)],
            [KeyboardButton(text="🏆 Топ", web_app=wa),
             KeyboardButton(text="⚙️ Настройки", web_app=wa)],
        ],
        resize_keyboard=True,
    )


dp = Dispatcher()


@dp.message(F.text)
async def any_message(message: Message):
    url = game_url()
    kb = game_button(url)
    if kb is None:
        await message.answer("Не задан WEBAPP_URL в .env — открой настройки контейнера и пропиши адрес игры.")
        return
    mk = main_keyboard(url)
    try:
        await message.answer(
            "🎰 <b>Генератор номеров РФ</b>\nНажми кнопку, чтобы открыть игру:",
            reply_markup=mk,
        )
    except Exception:
        log.exception("Не удалось отправить сообщение")
    if mk:
        try:
            await message.answer("Меню снизу — быстрый вход в игру.", reply_markup=mk)
        except Exception:
            pass


# ---------- веб-сервер ----------

USERS = {}   # tg_id -> {"name": str, "state": dict}
LB = {}      # tg_id -> {"name": str, "earned": int}


def json_error(text, status=400):
    return web.json_response({"ok": False, "error": text}, status=status)


def parse_user(body):
    """Возвращает (tg_id, name) из проверенной initData либо (None, None) для гостя."""
    init = (body or {}).get("initData", "")
    if not init:
        return None, None
    try:
        parsed = safe_parse_webapp_init_data(token=BOT_TOKEN, init_data=init)
    except Exception:
        return None, None
    if parsed.user is None:
        return None, None
    return parsed.user.id, (parsed.user.full_name or f"Игрок {parsed.user.id}")


async def h_index(request):
    return web.FileResponse(INDEX_PATH, headers={"Cache-Control": "no-store"})


async def h_auth(request):
    body = await request.json()
    tg_id, name = parse_user(body)
    if tg_id is None:
        return json_error("not_telegram", 401)
    rec = USERS.setdefault(tg_id, {"name": name, "state": None})
    if rec["name"] != name:
        rec["name"] = name
    return web.json_response({"ok": True, "user": {"id": tg_id, "name": name},
                              "state": rec["state"]})


async def h_save(request):
    body = await request.json()
    tg_id, name = parse_user(body)
    if tg_id is None:
        return json_error("not_telegram", 401)
    state = body.get("state")
    if not isinstance(state, dict):
        return json_error("bad_state")
    USERS[tg_id] = {"name": name, "state": state}
    return web.json_response({"ok": True})


async def h_leaderboard(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    tg_id, name = parse_user(body)
    if tg_id is not None:
        try:
            earned = int(body.get("earned", 0))
        except (TypeError, ValueError):
            earned = 0
        LB[tg_id] = {"name": (body.get("name") or name or "Игрок")[:24], "earned": earned}
    top = sorted(LB.values(), key=lambda x: x["earned"], reverse=True)[:20]
    return web.json_response({"ok": True, "top": [
        {"name": e["name"], "earned": e["earned"]} for e in top
    ]})


def make_app():
    app = web.Application(client_max_size=1024 * 1024)
    app.router.add_get("/", h_index)
    app.router.add_get("/static/index.html", h_index)
    app.router.add_post("/api/auth", h_auth)
    app.router.add_post("/api/save", h_save)
    app.router.add_post("/api/leaderboard", h_leaderboard)
    app.router.add_static("/static/", STATIC_DIR)
    return app


async def run_web():
    app = make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Веб-сервер запущен на порту %s", PORT)


async def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN не задан в .env")
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    url = game_url()
    if url:
        log.info("Ссылка на игру: %s", url)
        try:
            await bot.set_my_commands([BotCommand(command="start", description="Открыть игру")])
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
                text="🎮 Играть", web_app=WebAppInfo(url=url)))
        except Exception:
            log.exception("Не удалось настроить меню бота")
    else:
        log.warning("WEBAPP_URL не задан — кнопки в боте не будут открывать игру")
    await run_web()
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
