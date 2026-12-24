# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + веб-сервер (устойчивый к сбоям)."""
import os, json, hmac, hashlib, logging, asyncio, urllib.parse

PORT = int(os.getenv("PORT", "3000"))
TOKEN = os.getenv("BOT_TOKEN", "")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("numgen")
try:
    os.makedirs(os.getenv("DATA_DIR", "/app/data"), exist_ok=True)
except Exception:
    pass

try:
    from aiogram import Bot, Dispatcher
    from aiogram.types import Message
    from aiogram.filters import Command
    AI = True
except Exception as e:
    AI = False
    log.warning("aiogram недоступен: %s", e)

try:
    from aiohttp import web
    WEB = True
except Exception as e:
    WEB = False
    log.warning("aiohttp недоступен: %s", e)

DB_PATH = os.path.join(os.getenv("DATA_DIR", "/app/data"), "db.json")
_webapp_url = os.getenv("WEBAPP_URL", "").rstrip("/")

# ---------- «БД» ----------
def db_load():
    try:
        with open(DB_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"users": {}}

def db_save(d):
    try:
        with open(DB_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception as e:
        log.warning("db save: %s", e)

DB = db_load()

# ---------- проверка Telegram initData ----------
def verify_init_data(init_data: str) -> str | None:
    if not init_data or not TOKEN:
        return None
    try:
        pairs = sorted(urllib.parse.parse_qs(init_data, keep_blank_values=True).items())
        check = "\n".join(f"{k}={v[0]}" for k, v in pairs)
        secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        hh = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        data = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        if hh != data.get("hash"):
            return None
        user = json.loads(data.get("user", "{}"))
        return str(user.get("id", "")) or None
    except Exception:
        return None

# ---------- веб-сервер ----------
if WEB:
    from aiohttp import web as _w

    async def index(_):
        # отдаём игру с корня
        return _w.FileResponse(os.path.join("static", "index.html"))

    async def static_f(request):
        path = request.match_info.get("name", "index.html")
        fp = os.path.normpath(os.path.join("static", path))
        if not fp.startswith("static"):
            raise _w.HTTPNotFound()
        if not os.path.isfile(fp):
            raise _w.HTTPNotFound()
        return _w.FileResponse(fp)

    async def api_save(request):
        try:
            body = await request.json()
            tg_id = verify_init_data(body.get("initData", ""))
            if not tg_id:
                return _w.json_response({"ok": False}, status=401)
            state = body.get("state", {})
            DB["users"][tg_id] = {
                "state": state,
                "name": state.get("name") or f"Игрок {tg_id[-4:]}",
                "earned": int(state.get("earned", 0)),
            }
            db_save(DB)
            return _w.json_response({"ok": True})
        except Exception:
            return _w.json_response({"ok": False}, status=400)

    async def api_state(request):
        try:
            body = await request.json()
            tg_id = verify_init_data(body.get("initData", ""))
            if not tg_id:
                return _w.json_response({"ok": False}, status=401)
            u = DB["users"].get(tg_id, {})
            return _w.json_response({"ok": True, "state": u.get("state")})
        except Exception:
            return _w.json_response({"ok": False}, status=400)

    async def api_leaderboard(_):
        lb = sorted(
            ({"name": u.get("name", "Игрок"), "earned": u.get("earned", 0)}
             for u in DB["users"].values()),
            key=lambda x: x["earned"], reverse=True)[:20]
        return _w.json_response(lb)

    def make_app():
        app = _w.Application()
        app.router.add_get("/", index)
        app.router.add_get("/static/{name}", static_f)
        app.router.add_post("/api/save", api_save)
        app.router.add_post("/api/state", api_state)
        app.router.add_get("/api/leaderboard", api_leaderboard)
        return app

# ---------- бот ----------
async def bot_main():
    if not (AI and TOKEN):
        log.warning("Бот не запущен (нет aiogram или токена)")
        return
    bot = Bot(token=TOKEN)
    dp = Dispatcher()

    @dp.message(Command("start"))
    async def start(m: Message):
        url = _webapp_url or "https://" + os.getenv("HOST", "")
        btn = None
        try:
            from aiogram.types import WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
            btn = ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text="Открыть игру", web_app=WebAppInfo(url=url))]],
                resize_keyboard=True)
        except Exception:
            pass
        if btn:
            await m.answer("🎮 Генератор номеров РФ\nНажми «Открыть игру» — и крути номера!", reply_markup=btn)
        else:
            await m.answer(f"🎮 Генератор номеров РФ\nОткрой игру: {url}")

    log.info("Бот запущен")
    await dp.start_polling(bot, handle_as_tasks=True)

def main():
    async def run():
        tasks = []
        if WEB:
            runner = web.AppRunner(make_app())
            await runner.setup()
            site = web.TCPSite(runner, "0.0.0.0", PORT)
            await site.start()
            log.info("Веб-сервер запущен на порту %s", PORT)
            log.info("Ссылка на игру: %s", _webapp_url or "—")
        if AI and TOKEN:
            tasks.append(asyncio.create_task(bot_main()))
        if not tasks:
            log.info("Только веб-сервер (бот не настроен). Ожидание…")
        await asyncio.Event().wait()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
    except Exception:
        log.exception("Фатальная ошибка (продолжаем жить)")

if __name__ == "__main__":
    main()
