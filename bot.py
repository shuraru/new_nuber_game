# -*- coding: utf-8 -*-
"""
Генератор номеров РФ — бот + веб-сервер в одном файле.
Запуск: python bot.py
Файлы: bot.py в корне, static/index.html в папке static, .env рядом.
"""

import os
import sys
import json
import hmac
import hashlib
import asyncio
import logging
import faulthandler
import traceback
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

BOT_TOKEN = (os.getenv("BOT_TOKEN") or "").strip().strip('"').strip("'")
WEBAPP_URL = (os.getenv("WEBAPP_URL") or "").strip().rstrip("/")
try:
    PORT = int((os.getenv("PORT") or "3000").strip() or "3000")
except ValueError:
    PORT = 3000
DATA_DIR = Path(os.getenv("DATA_DIR") or "data")
STATIC_DIR = Path(__file__).resolve().parent / "static"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("phonegen")

DATA_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "data.json"
CRASH_PATH = DATA_DIR / "crash.log"

# --- фиксация любой причины смерти в crash.log (папка переживает перезапуски) ---
def _crash(text: str):
    try:
        with open(CRASH_PATH, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass

def _excepthook(t, v, tb):
    _crash(traceback.format_exception(t, v, tb))
    sys.__excepthook__(t, v, tb)
sys.excepthook = _excepthook
try:
    faulthandler.enable(open(CRASH_PATH, "a"))
except Exception:
    pass

def _load_db():
    try:
        with open(DB_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"users": {}}

def _save_db():
    try:
        tmp = DB_PATH.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(DB, f, ensure_ascii=False)
        tmp.replace(DB_PATH)
    except Exception:
        pass

DB = _load_db()

def check_init_data(init_data: str) -> bool:
    """Проверка подписи Telegram Mini App initData."""
    if not init_data or not BOT_TOKEN:
        return False
    try:
        pairs = sorted(p for p in init_data.split("&") if p and not p.startswith("hash="))
        data_check = "\n".join(pairs)
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        recv = ""
        for p in init_data.split("&"):
            if p.startswith("hash="):
                recv = p[5:]
        return bool(recv) and calc == recv
    except Exception:
        return False

# ---------------- веб-сервер ----------------
from aiohttp import web

async def h_index(req):
    path = STATIC_DIR / "index.html"
    if path.exists():
        return web.FileResponse(path, headers={
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store",
        })
    return web.Response(status=404, text="index.html не найден: положи его в static/",
                        content_type="text/html", charset="utf-8")

async def h_static(req):
    name = req.match_info.get("name", "")
    if name != "index.html":
        return web.Response(status=404, text="not found")
    return await h_index(req)

async def h_root_info(req):
    return web.Response(status=200, text="OK", content_type="text/plain", charset="utf-8")

async def h_save(req):
    try:
        body = await req.json()
    except Exception:
        return web.json_response({"ok": False, "err": "bad json"}, status=400)
    uid = str(body.get("user") or "").strip()
    init = body.get("init") or ""
    if not uid or not check_init_data(init):
        return web.json_response({"ok": False, "err": "auth"}, status=401)
    state = body.get("state")
    if not isinstance(state, dict):
        return web.json_response({"ok": False, "err": "bad state"}, status=400)
    score = 0
    try:
        score = int(state.get("balance") or 0)
    except Exception:
        pass
    DB["users"][uid] = {
        "name": str(body.get("name") or "Игрок")[:40],
        "state": state,
        "score": score,
        "ts": int(time.time()),
    }
    _save_db()
    return web.json_response({"ok": True})

async def h_load(req):
    uid = str(req.query.get("user") or "").strip()
    init = req.query.get("init") or ""
    if not uid or not check_init_data(init):
        return web.json_response({"ok": False, "err": "auth"}, status=401)
    rec = DB.get("users", {}).get(uid)
    if rec and isinstance(rec.get("state"), dict):
        return web.json_response({"ok": True, "state": rec["state"]})
    return web.json_response({"ok": True, "state": None})

async def h_top(req):
    users = DB.get("users", {})
    rows = sorted(users.values(), key=lambda r: r.get("score", 0), reverse=True)[:20]
    return web.json_response({"ok": True, "top": [
        {"name": r.get("name", "Игрок"), "score": r.get("score", 0)} for r in rows
    ]})

import time  # noqa: E402

def build_app():
    app = web.Application(client_max_size=2 * 1024 * 1024)
    app.router.add_get("/", h_root_info)
    app.router.add_get("/static/index.html", h_index)
    app.router.add_get("/static/{name}", h_static)
    app.router.add_post("/api/save", h_save)
    app.router.add_get("/api/load", h_load)
    app.router.add_get("/api/top", h_top)
    return app

# ---------------- бот ----------------
async def run_bot():
    if not BOT_TOKEN:
        log.info("BOT_TOKEN не задан — работаю только как веб-сервер")
        await asyncio.Event().wait()
    while True:
        try:
            from aiogram import Bot, Dispatcher
            from aiogram.types import Message, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
            bot = Bot(BOT_TOKEN)
            dp = Dispatcher()
            url = (WEBAPP_URL + "/static/index.html") if WEBAPP_URL else None
            if url:
                kb = ReplyKeyboardMarkup(
                    keyboard=[[KeyboardButton(text="🎲 Открыть игру", web_app=WebAppInfo(url=url))]],
                    resize_keyboard=True,
                )
            else:
                kb = ReplyKeyboardMarkup(
                    keyboard=[[KeyboardButton(text="🎲 Открыть игру")]],
                    resize_keyboard=True,
                )

            @dp.message()
            async def on_message(m: Message):
                try:
                    await m.answer("Крути номера телефонов! 👇", reply_markup=kb)
                except Exception as e:
                    log.error("Не отправил ответ: %s", e)

            await bot.delete_webhook(drop_pending_updates=True)
            log.info("Бот запущен")
            await dp.start_polling(bot)
        except Exception as e:
            log.error("Ошибка бота (перезапуск через 10 с): %s", e)
            await asyncio.sleep(10)

async def main():
    app = build_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Веб-сервер запущен на порту %d", PORT)
    log.info("Ссылка на игру: %s", WEBAPP_URL or "(WEBAPP_URL не задан в .env)")

    loop = asyncio.get_event_loop()
    def _ah(loop, ctx):
        _crash("asyncio: " + "".join(traceback.format_exception(ctx.get("exception", None))))
    loop.set_exception_handler(_ah)

    tasks = []
    if BOT_TOKEN:
        tasks.append(asyncio.create_task(run_bot()))
    else:
        tasks.append(asyncio.create_task(asyncio.Event().wait()))
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
