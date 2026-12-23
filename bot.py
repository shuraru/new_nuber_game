import asyncio
import logging
import os

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PORT = int(os.getenv("PORT", "8080"))
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def build_webapp_url() -> str:
    if WEBAPP_URL:
        return WEBAPP_URL
    public = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if public:
        return public.rstrip("/") + "/static/index.html"
    return f"http://localhost:{PORT}/static/index.html"


async def handle_index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(
        os.path.join(STATIC_DIR, "index.html"),
        headers={
            "Cache-Control": "no-cache",
            "Cross-Origin-Resource-Policy": "cross-origin",
        },
    )


def make_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/static/index.html", handle_index)
    app.router.add_get("/static/", handle_index)
    app.router.add_static("/static/", STATIC_DIR)
    return app


async def main() -> None:
    if not TOKEN:
        raise SystemExit("Заполни BOT_TOKEN в .env")

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start(message: Message) -> None:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🎮 Играть", web_app=WebAppInfo(url=build_webapp_url()))]
            ]
        )
        await message.answer(
            "<b>Генератор номеров РФ</b>\n\n"
            "Крути номера, продавай, открывай кейсы и собирай телефоны.\n"
            "Жми кнопку ниже, чтобы играть 👇",
            reply_markup=kb,
        )

    runner = web.AppRunner(make_app())
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info("Static served on port %s, webapp url: %s", PORT, build_webapp_url())

    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
