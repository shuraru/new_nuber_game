import asyncio
import hashlib
import hmac
import json
import os
from urllib.parse import parse_qsl

from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, WebAppInfo

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PORT = int(os.getenv("PORT", "3000"))
DATA_FILE = "data.json"
STATIC_DIR = "static"

players = {}


def load_data():
    global players
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                players = json.load(f)
        else:
            players = {}
    except Exception:
        players = {}


def save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(players, f, ensure_ascii=False)
    except Exception as e:
        print("save error:", e)


WELCOME = (
    "🎮 Добро пожаловать в «Генератор номеров РФ»!\n\n"
    "Крути номера телефонов, продавай их, открывай кейсы с редкими телефонами "
    "и поднимайся в топе игроков.\n\n"
    "Жми кнопку ниже, чтобы играть!"
)

bot = None
dp = Dispatcher()


async def any_message(message: types.Message):
    kb = None
    if WEBAPP_URL:
        kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="🎮 Открыть игру", web_app=WebAppInfo(url=WEBAPP_URL))]],
            resize_keyboard=True,
        )
    try:
        await message.answer(WELCOME, reply_markup=kb)
    except Exception as e:
        print("tg error:", e)


def validate_init_data(init_data: str):
    try:
        received = dict(parse_qsl(init_data, keep_blank_values=True))
        hash_value = received.pop("hash", "")
        check_string = "\n".join(k + "=" + received[k] for k in sorted(received))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
        if calc != hash_value:
            return None
        user = json.loads(received.get("user", "{}"))
        uid = user.get("id")
        if uid is None:
            return None
        return {
            "id": uid,
            "name": user.get("first_name") or "Игрок",
            "username": user.get("username", ""),
        }
    except Exception:
        return None


async def index_handler(request):
    path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.isfile(path):
        return web.Response(
            status=200,
            text="Файл static/index.html не найден. Залей архив целиком.",
            content_type="text/html",
            charset="utf-8",
        )
    return web.FileResponse(path)


async def static_handler(request):
    fname = request.match_info["fname"]
    if "/" in fname or fname.startswith("."):
        return web.Response(status=404, text="Не найдено")
    path = os.path.join(STATIC_DIR, fname)
    if not os.path.isfile(path):
        return web.Response(status=404, text="Не найдено: " + fname)
    return web.FileResponse(path)


async def api_auth(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    u = validate_init_data(body.get("initData", "")) if body.get("initData") else None
    if u is None:
        return web.json_response({"ok": True, "guest": True, "state": {}})
    key = str(u["id"])
    load_data()
    return web.json_response({"ok": True, "guest": False, "user": u, "state": players.get(key, {})})


async def api_save(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False}, status=400)
    u = validate_init_data(body.get("initData", "")) if body.get("initData") else None
    if u is None:
        return web.json_response({"ok": False, "guest": True})
    key = str(u["id"])
    state = body.get("state", {})
    if isinstance(state, dict):
        state["name"] = u["name"]
        state["money"] = max(0, int(state.get("money", 0)))
        state["btc"] = max(0.0, float(state.get("btc", 0)))
        players[key] = state
        save_data()
    return web.json_response({"ok": True})


async def api_leaderboard(request):
    load_data()
    rows = []
    for uid, st in players.items():
        try:
            money = int(st.get("money", 0))
        except Exception:
            money = 0
        rows.append({"name": st.get("nick") or st.get("name") or "Игрок", "money": money})
    rows.sort(key=lambda r: -r["money"])
    return web.json_response({"ok": True, "top": rows[:20]})


async def make_app():
    app = web.Application(client_max_size=1024 * 1024)
    app.router.add_get("/", index_handler)
    app.router.add_get("/static/{fname}", static_handler)
    app.router.add_post("/api/auth", api_auth)
    app.router.add_post("/api/save", api_save)
    app.router.add_get("/api/leaderboard", api_leaderboard)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print("Веб-сервер запущен на порту", PORT)
    if WEBAPP_URL:
        print("Ссылка на игру:", WEBAPP_URL)


async def main():
    load_data()
    os.makedirs(STATIC_DIR, exist_ok=True)
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(
                "<!doctype html><html><head><meta charset='utf-8'>"
                "<title>Генератор номеров РФ</title></head><body>"
                "<p style='font-family:sans-serif;color:#ddd;padding:20px'>"
                "Игра ещё не загружена: файл static/index.html отсутствует. "
                "Залей архив проекта целиком и перезапусти контейнер.</p></body></html>"
            )
    print("Бот запущен" if BOT_TOKEN else "BOT_TOKEN не задан — работает только веб-сервер")
    tasks = [make_app()]
    if bot and BOT_TOKEN:
        tasks.append(dp.start_polling(bot))
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
