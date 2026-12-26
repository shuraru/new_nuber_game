import os, json, time, hmac, hashlib, asyncio, logging, traceback
import urllib.parse
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.filters import CommandStart

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
PORT = int(os.getenv("PORT", "3000"))
WEBAPP_URL = os.getenv("WEBAPP_URL", f"http://localhost:{PORT}").strip()
DATA_DIR = Path(os.getenv("DATA_DIR", "/app/data"))
STATIC_DIR = Path(__file__).resolve().parent / "static"

DATA_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("phonegen")
_fh = logging.FileHandler(DATA_DIR / "crash.log", encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
log.addHandler(_fh)

DB_PATH = DATA_DIR / "users.json"

def load_db():
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_db(db):
    try:
        tmp = str(DB_PATH) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False)
        os.replace(tmp, DB_PATH)
    except Exception as e:
        log.error("save_db error: %s", e)

DB = load_db()
SESSIONS = {}

def verify_init_data(init_data, token):
    if not token:
        return None
    try:
        pairs = sorted(p for p in init_data.split("&") if p and not p.startswith("hash="))
        dcs = "\n".join(pairs)
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        h = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
        data = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        if h != data.get("hash", ""):
            return None
        user = json.loads(data.get("user", "{}"))
        uid = user.get("id")
        if not uid:
            return None
        name = user.get("first_name") or user.get("username") or "Игрок"
        return {"id": str(uid), "name": name}
    except Exception as e:
        log.error("verify_init_data: %s", e)
        return None

def auth_token_for(uid):
    return hashlib.sha256((str(uid) + ":" + BOT_TOKEN).encode()).hexdigest()[:40]

async def api_auth(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    user = verify_init_data(body.get("initData", ""), BOT_TOKEN)
    if not user:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    token = auth_token_for(user["id"])
    SESSIONS[token] = user["id"]
    rec = DB.setdefault(user["id"], {"name": user["name"], "earned": 0, "spins": 0, "state": None})
    rec["name"] = user["name"]
    save_db(DB)
    return web.json_response({"ok": True, "token": token, "user": {"id": user["id"], "name": user["name"]}})

def get_uid(request):
    h = request.headers.get("Authorization", "")
    if not h.startswith("Bearer "):
        return None
    token = h[7:]
    return SESSIONS.get(token)

async def api_state_get(request):
    uid = get_uid(request)
    if not uid:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    rec = DB.get(uid) or {}
    return web.json_response({"ok": True, "state": rec.get("state"), "earned": rec.get("earned", 0), "spins": rec.get("spins", 0)})

async def api_state_post(request):
    uid = get_uid(request)
    if not uid:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    rec = DB.setdefault(uid, {"name": "Игрок", "earned": 0, "spins": 0, "state": None})
    rec["state"] = body.get("state")
    try:
        rec["earned"] = max(rec.get("earned", 0), int(body.get("earned", 0)))
        rec["spins"] = max(rec.get("spins", 0), int(body.get("spins", 0)))
    except Exception:
        pass
    save_db(DB)
    return web.json_response({"ok": True})

async def api_leaderboard(request):
    items = sorted(
        ({"name": r.get("name", "Игрок"), "earned": r.get("earned", 0), "spins": r.get("spins", 0)} for r in DB.values()),
        key=lambda x: x.get("earned", 0), reverse=True)[:50]
    return web.json_response({"ok": True, "items": items})

async def hello(request):
    return web.Response(text="OK", content_type="text/plain")

async def robots(request):
    return web.Response(text="", status=204)

async def index(request):
    p = STATIC_DIR / "index.html"
    if p.exists():
        return web.FileResponse(p)
    return web.Response(text="index.html не найден в папке static", status=404, content_type="text/plain", charset="utf-8")

async def static_files(request):
    name = request.match_info.get("name", "")
    p = (STATIC_DIR / name).resolve()
    if not str(p).startswith(str(STATIC_DIR.resolve())) or not p.is_file():
        raise web.HTTPNotFound()
    return web.FileResponse(p)

def make_app():
    app = web.Application(client_max_size=2 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/robots.txt", robots)
    app.router.add_get("/favicon.ico", robots)
    app.router.add_get("/static/{name}", static_files)
    app.router.add_post("/api/auth", api_auth)
    app.router.add_get("/api/state", api_state_get)
    app.router.add_post("/api/state", api_state_post)
    app.router.add_get("/api/leaderboard", api_leaderboard)
    return app

dp = Dispatcher()
bot = None

@dp.message(CommandStart())
async def cmd_start(m: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎰 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))
    ]])
    try:
        await m.answer("🎁 Генератор номеров РФ\n\nТапай — крутится номер телефона, продавай редкие и открывай кейсы с телефонами!", reply_markup=kb)
    except Exception as e:
        log.error("answer error: %s", e)

async def polling_loop():
    global bot
    bot = Bot(BOT_TOKEN)
    while True:
        try:
            me = await bot.get_me()
            log.info("Бот запущен")
            log.info("Start polling for @%s", me.username)
            await dp.start_polling(bot, handle_signals=False)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.error("Polling error: %s\n%s", e, traceback.format_exc())
            await asyncio.sleep(5)

async def main():
    app = make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Веб-сервер запущен на порту %s", PORT)
    log.info("Ссылка на игру: %s", WEBAPP_URL)
    if not BOT_TOKEN:
        log.error("BOT_TOKEN не задан в .env — бот не запустится, веб-сервер работает")
        await asyncio.Event().wait()
    await polling_loop()

if __name__ == "__main__":
    asyncio.run(main())
