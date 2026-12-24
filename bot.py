# -*- coding: utf-8 -*-
"""Генератор номеров РФ — бот + веб-сервер (aiohttp + aiogram 3).
Веб-сервер живёт всегда: игра доступна, даже если polling упал.
Любая причина смерти пишется в data/crash.log."""
import asyncio, hashlib, hmac, json, logging, os, time, traceback
import urllib.parse
from aiohttp import web, ClientSession
from aiogram import Bot, Dispatcher
from aiogram.types import Message, WebAppInfo
from aiogram.filters import Command

DATA_DIR = os.environ.get("DATA_DIR", "/app/data")
PORT = int(os.environ.get("PORT", "3000"))
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs("static", exist_ok=True)

crash = logging.getLogger("crash")
_fh = logging.FileHandler(os.path.join(DATA_DIR, "crash.log"), encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
crash.addHandler(_fh)
crash.setLevel(logging.INFO)

USERS_FILE = os.path.join(DATA_DIR, "users.json")


def load_users():
    try:
        with open(USERS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(users):
    tmp = USERS_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(users, f, ensure_ascii=False)
        os.replace(tmp, USERS_FILE)
    except Exception:
        crash.exception("save_users failed")


def verify_tg(init_data):
    """Проверка подписи initData по стандарту Telegram Mini Apps."""
    if not init_data:
        return None
    try:
        pairs = sorted(s for s in init_data.split("&") if s and not s.startswith("hash="))
        d = {}
        for p in init_data.split("&"):
            if "=" in p:
                k, v = p.split("=", 1)
                d[k] = urllib.parse.unquote(v)
        if BOT_TOKEN:
            secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
            calc = hmac.new(secret, "\n".join(pairs).encode(), hashlib.sha256).hexdigest()
            if d.get("hash") != calc:
                return None
        user = json.loads(d.get("user", "{}"))
        tg_id = int(user.get("id", 0))
        if not tg_id:
            return None
        name = (user.get("first_name") or "Игрок")[:32]
        return {"uid": "tg%d" % tg_id, "name": name}
    except Exception:
        crash.exception("verify_tg failed")
        return None


def default_profile(uid, name):
    return {
        "uid": uid, "name": name,
        "balance": 553_535_986, "btc": 25,
        "spins": 0, "earned": 0,
        "best": "", "best_price": 0,
        "created": int(time.time()),
    }


# ---------- HTTP API ----------

async def auth_h(request):
    try:
        b = await request.json()
    except Exception:
        return web.json_response({"error": "bad json"}, status=400)
    users = load_users()
    info = verify_tg(b.get("initData", ""))
    if info:
        uid, name = info["uid"], info["name"]
    else:
        raw = "".join(ch for ch in str(b.get("guest", "")) if ch.isalnum())[:40]
        uid = ("g" + raw) if raw else "g%s%d" % (int(time.time()), __import__("random").randrange(1000, 9999))
        name = "Гость " + uid[-4:]
    u = users.get(uid) or default_profile(uid, name)
    u["name"] = name
    users[uid] = u
    save_users(users)
    return web.json_response({"ok": True, "uid": uid, "profile": u})


async def save_h(request):
    try:
        b = await request.json()
        users = load_users()
        u = users.get(b.get("uid"))
        if not u:
            return web.json_response({"ok": False})
        for k in ("balance", "btc", "spins", "earned", "best", "best_price"):
            if k in b:
                try:
                    u[k] = b[k]
                except Exception:
                    pass
        save_users(users)
        return web.json_response({"ok": True})
    except Exception:
        crash.exception("save failed")
        return web.json_response({"ok": False})


async def board_h(request):
    users = load_users()
    top = sorted(users.values(), key=lambda x: x.get("best_price", 0), reverse=True)[:10]
    return web.json_response([
        {"name": t.get("name", "?"), "best": t.get("best", ""),
         "best_price": t.get("best_price", 0), "balance": t.get("balance", 0)}
        for t in top
    ])


async def index_h(request):
    path = os.path.join("static", "index.html")
    if not os.path.exists(path):
        return web.Response(text="index.html не найден в static/", status=404, encoding="utf-8")
    return web.FileResponse(path, headers={"Cache-Control": "no-store"})


async def static_h(request):
    name = request.match_info["name"]
    if "/" in name or ".." in name or name.startswith("."):
        return web.Response(status=404)
    path = os.path.join("static", name)
    if not os.path.exists(path):
        return web.Response(status=404)
    return web.FileResponse(path, headers={"Cache-Control": "no-store"})


# ---------- Бот ----------

async def run_bot():
    if not BOT_TOKEN:
        crash.info("BOT_TOKEN пуст: бот не запущен, работает только веб-сервер")
        print("BOT_TOKEN не задан: работает только веб-сервер")
        return
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    @dp.message(Command("start"))
    async def start_cmd(m: Message):
        kb = None
        if WEBAPP_URL:
            kb = m.bot.default  # не используется, см. ниже
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        b = InlineKeyboardBuilder()
        if WEBAPP_URL:
            b.button(text="🎮 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))
            b.adjust(1)
        await m.answer(
            "🔢 <b>Генератор номеров РФ</b>\n\nТапай по экрану — крути номера!\n"
            "Собирай редкие, продавай, открывай кейсы.",
            reply_markup=b.as_markup() if WEBAPP_URL else None
        )

    @dp.message()
    async def any_msg(m: Message):
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        b = InlineKeyboardBuilder()
        if WEBAPP_URL:
            b.button(text="🎮 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))
            b.adjust(1)
        await m.answer("Открывай игру и крути номера! 🎰", reply_markup=b.as_markup() if WEBAPP_URL else None)

    try:
        await dp.start_polling(bot, skip_updates=True)
    except Exception as e:
        crash.error("polling stopped: %r | %s" % (e, traceback.format_exc()[-800:]))
        print("Polling остановлен:", repr(e))


# ---------- Запуск ----------

def make_app():
    app = web.Application()
    app.router.add_get("/", index_h)
    app.router.add_get("/static/{name}", static_h)
    app.router.add_post("/api/auth", auth_h)
    app.router.add_post("/api/save", save_h)
    app.router.add_get("/api/leaderboard", board_h)
    return app


async def main():
    print("Веб-сервер запущен на порту", PORT)
    if WEBAPP_URL:
        print("Ссылка на игру:", WEBAPP_URL)
    print("Бот запущен")
    webapp = web.AppRunner(make_app())
    await webapp.setup()
    site = web.TCPSite(webapp, "0.0.0.0", PORT)
    await site.start()
    try:
        await run_bot()
    except Exception:
        crash.exception("run_bot crashed")
    print("Бот остановлен")
    asyncio.get_event_loop().run_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        crash.exception("fatal")
        traceback.print_exc()
        raise
