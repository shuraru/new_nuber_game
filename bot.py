import asyncio
import logging
import os

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton,
    MenuButtonWebApp, ReplyKeyboardMarkup, WebAppInfo,
)
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
WEBAPP_URL = (os.getenv("WEBAPP_URL") or "").strip().rstrip("/")

# Приводим к финальной странице автоматически
if WEBAPP_URL and not WEBAPP_URL.endswith("index.html"):
    WEBAPP_URL = WEBAPP_URL.rstrip("/") + "/static/index.html"


def wa():
    return WebAppInfo(url=WEBAPP_URL) if WEBAPP_URL else None


def reply_kb():
    if not WEBAPP_URL:
        return None
    def b(t):
        return KeyboardButton(text=t, web_app=wa())
    return ReplyKeyboardMarkup(
        keyboard=[
            [b("🎮 Играть")],
            [b("📦 Инвентарь"), b("🎁 Кейсы")],
            [b("🏆 Топ"), b("⚙ Настройки")],
        ],
        resize_keyboard=True,
    )


def inline_kb():
    if not WEBAPP_URL:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎮 Открыть игру", web_app=wa())
    ]])


HELLO = (
    "🎯 Генератор номеров РФ\n\n"
    "Крути номера тапом по экрану, продавай их, открывай кейсы, "
    "собирай телефоны в шкаф и забирай награды каждый день.\n\n"
    "Любая кнопка ниже открывает игру — заходи откуда угодно."
)

dp = Dispatcher()


async def send_game(msg, with_keyboard=False):
    ik = inline_kb()
    rk = reply_kb()
    if with_keyboard and rk:
        await msg.answer(HELLO, reply_markup=rk)
        if ik:
            await msg.answer("Или нажми сюда 👇", reply_markup=ik)
    elif ik:
        await msg.answer("🎮 Открыть игру можно отсюда 👇", reply_markup=ik)
    else:
        await msg.answer(
            "⚠ Не задан WEBAPP_URL в .env — открой README и впиши адрес страницы приложения."
        )


@dp.message(Command("start"))
async def cmd_start(msg):
    if WEBAPP_URL:
        try:
            await msg.bot.set_chat_menu_button(
                chat_id=msg.chat.id,
                menu_button=MenuButtonWebApp(text="🎮 Играть", web_app=wa()),
            )
        except Exception:
            pass
    await send_game(msg, with_keyboard=True)


@dp.message(Command("play", "game", "help"))
async def cmd_other(msg):
    await send_game(msg, with_keyboard=True)


@dp.message()
async def any_message(msg):
    # Любое сообщение в боте — это вход в приложение
    await send_game(msg, with_keyboard=True)


async def run_web():
    app = web.Application()
    async def idx(_):
        return web.FileResponse("static/index.html")
    app.router.add_get("/", idx)
    app.router.add_static("/static/", "static")
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8080)
    await site.start()
    logging.info("Web-сервер поднят на 0.0.0.0:8080")


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN не задан в .env")
    bot = Bot(BOT_TOKEN)
    await run_web()
    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
