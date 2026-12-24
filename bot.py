# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + веб-сервер игры (номера ТЕЛЕФОНОВ)."""
import os, sys, json, time, hmac, hashlib, threading, traceback, faulthandler
import urllib.parse, asyncio, logging

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
STATIC_DIR = os.path.join(BASE, "static")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

CRASH = os.path.join(DATA_DIR, "crash.log")
try:
    faulthandler.enable(open(CRASH, "a", encoding="utf-8"))
except Exception:
    pass

def _hook(t, v, tb):
    try:
        with open(CRASH, "a", encoding="utf-8") as f:
            f.write("\n=== %s ===\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            traceback.print_exception(t, v, tb, file=f)
    except Exception:
        pass

sys.excepthook = _hook
threading.excepthook = lambda a: _hook(a.exc_type, a.exc_value, a.exc_traceback)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s,%(msecs)03d %(levelname)s %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S", stream=sys.stdout)
log = logging.getLogger("app")

def load_env():
    env = {}
    p = os.path.join(BASE, ".env")
    if os.path.exists(p):
        try:
            for line in open(p, encoding="utf-8-sig"):
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
        except Exception:
            pass
    return env

ENV = load_env()
BOT_TOKEN = (ENV.get("BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
PORT = int(ENV.get("PORT") or os.environ.get("PORT") or 3000)
WEBAPP_URL = (ENV.get("WEBAPP_URL") or os.environ.get("WEBAPP_URL") or "").rstrip("/")
STATE_FILE = os.path.join(DATA_DIR, "state.json")
_lock = threading.Lock()

def _read_states():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _write_states(d):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, STATE_FILE)

def verify_init_data(init_data):
    try:
        pairs = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        got = pairs.get("hash", "")
        if not got:
            return None
        dcs = "\n".join("%s=%s" % (k, v) for k, v in sorted(pairs.items()) if k != "hash")
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
        if calc != got:
            return None
        user = json.loads(pairs.get("user", "{}"))
        if not isinstance(user, dict) or not user.get("id"):
            return None
        return user
    except Exception:
        return None

async def h_index(req):
    return web.FileResponse(os.path.join(STATIC_DIR, "index.html"),
                            headers={"Cache-Control": "no-store"})

async def h_static(req):
    name = req.match_info.get("name", "")
    path = os.path.normpath(os.path.join(STATIC_DIR, name))
    if not path.startswith(STATIC_DIR) or not os.path.isfile(path):
        raise web.HTTPNotFound()
    return web.FileResponse(path, headers={"Cache-Control": "no-store"})

async def h_ping(req):
    return web.json_response({"ok": True, "ts": int(time.time())})

async def h_robots(req):
    return web.Response(text="User-agent: *\nDisallow: /\n")

async def h_auth(req):
    try:
        body = await req.json()
    except Exception:
        raise web.HTTPBadRequest()
    user = verify_init_data(body.get("data", ""))
    if user:
        name = user.get("username") or (str(user.get("first_name", "")) + " " + str(user.get("last_name", ""))).strip() or ("id" + str(user.get("id")))
        return web.json_response({"ok": True, "user": {"id": str(user["id"]), "name": name, "mode": "tg"}})
    return web.json_response({"ok": True, "user": {"id": "guest", "name": "Гость", "mode": "guest"}})

async def h_save(req):
    try:
        body = await req.json()
    except Exception:
        raise web.HTTPBadRequest()
    user = verify_init_data(body.get("data", ""))
    if not user:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    st = body.get("state")
    if not isinstance(st, dict):
        raise web.HTTPBadRequest()
    with _lock:
        states = _read_states()
        states[str(user["id"])] = {"name": user.get("username") or str(user.get("id")), "state": st, "ts": time.time()}
        _write_states(states)
    return web.json_response({"ok": True})

async def h_load(req):
    user = verify_init_data(req.query.get("data", ""))
    if not user:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    with _lock:
        rec = _read_states().get(str(user["id"]))
    return web.json_response({"ok": True, "state": (rec or {}).get("state")})

async def h_lb(req):
    with _lock:
        states = _read_states()
    rows = []
    for uid, rec in states.items():
        st = rec.get("state") or {}
        money = st.get("money", 0)
        try:
            money = float(money)
        except Exception:
            money = 0
        rows.append({"name": rec.get("name", "Игрок"), "money": money})
    rows.sort(key=lambda r: -r["money"])
    return web.json_response({"ok": True, "top": rows[:20]})

async def run_bot():
    from aiogram import Bot, Dispatcher
    from aiogram.filters import Command
    from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
    while True:
        try:
            bot = Bot(BOT_TOKEN)
            dp = Dispatcher()

            @dp.message(Command("start"))
            async def start(m: Message):
                kb = InlineKeyboardMarkup(inline_keyboard=[])
                rows = []
                if WEBAPP_URL:
                    rows.append([InlineKeyboardButton(text="📲 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))])
                    rows.append([InlineKeyboardButton(text="🌐 Открыть в браузере", url=WEBAPP_URL)])
                if rows:
                    kb.inline_keyboard = rows
                txt = "🎰 <b>Генератор номеров РФ</b>\n\nКрути номера телефонов, продавай их, открывай кейсы и собирай редкие комбинации!"
                if not kb.inline_keyboard:
                    txt += "\n\n⚠️ Не задан WEBAPP_URL в .env"
                await m.answer(txt, reply_markup=kb or None, parse_mode="HTML")

            @dp.message()
            async def any_msg(m: Message):
                kb = InlineKeyboardMarkup(inline_keyboard=[])
                if WEBAPP_URL:
                    kb.inline_keyboard = [[InlineKeyboardButton(text="📲 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))]]
                await m.answer("Нажми /start, чтобы открыть игру 🎰", reply_markup=kb or None)

            log.info("Бот запущен")
            log.info("Start polling")
            await dp.start_polling(bot)
        except Exception:
            log.exception("Ошибка polling (веб-сервер продолжает работать)")
            await asyncio.sleep(5)

async def main():
    app = web.Application(client_max_size=4 * 1024 * 1024)
    app.router.add_get("/", h_index)
    app.router.add_get("/index.html", h_index)
    app.router.add_get("/static/{name}", h_static)
    app.router.add_get("/ping", h_ping)
    app.router.add_get("/robots.txt", h_robots)
    app.router.add_post("/api/auth", h_auth)
    app.router.add_post("/api/save", h_save)
    app.router.add_get("/api/load", h_load)
    app.router.add_get("/api/leaderboard", h_lb)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Веб-сервер запущен на порту %d", PORT)
    if WEBAPP_URL:
        log.info("Ссылка на игру: %s", WEBAPP_URL)
    else:
        log.info("Ссылка на игру: http://localhost:%d (задай WEBAPP_URL в .env)", PORT)
    if not BOT_TOKEN:
        log.warning("BOT_TOKEN не задан — бот не запущен, работает только веб-сервер")
        await asyncio.Event().wait()
        return
    asyncio.create_task(run_bot())
    await asyncio.Event().wait()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
