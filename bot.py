#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор номеров РФ — Telegram Mini App (бот + веб-сервер)."""
import asyncio, hashlib, hmac, json, logging, os
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton, ReplyKeyboardMarkup, WebAppInfo)
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN', '').strip()
WEBAPP_URL = os.getenv('WEBAPP_URL', '').strip().rstrip('/')
PORT = int(os.getenv('PORT', '3000') or '3000')

BASE = Path(__file__).resolve().parent
STATIC_DIR = BASE / 'static'
DATA_FILE = BASE / 'data.json'
STATIC_DIR.mkdir(exist_ok=True)

PLACEHOLDER = ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width, initial-scale=1">'
               '</head><body style="background:#12161c;color:#dfe6ee;font-family:Arial;'
               'padding:24px;text-align:center"><h2>Файл static/index.html не найден</h2>'
               '<p>Залейте архив на хостинг целиком: в нём должна быть папка static '
               'с файлом index.html.</p></body></html>')
if not (STATIC_DIR / 'index.html').exists():
    (STATIC_DIR / 'index.html').write_text(PLACEHOLDER, encoding='utf-8')

USERS = {}

def load_users():
    global USERS
    try:
        USERS = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    except Exception:
        USERS = {}

def save_users():
    try:
        DATA_FILE.write_text(json.dumps(USERS, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass

def check_init_data(init_data: str, token: str):
    if not init_data or not token:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:
        return None
    received_hash = pairs.pop('hash', None)
    if not received_hash:
        return None
    data_check_string = '\n'.join(f'{k}={v}' for k, v in sorted(pairs.items()))
    secret = hmac.new(b'WebAppData', token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, received_hash):
        return None
    try:
        return json.loads(pairs.get('user', '{}'))
    except Exception:
        return None

async def h_index(req):
    p = STATIC_DIR / 'index.html'
    return web.FileResponse(p, headers={'Content-Type': 'text/html; charset=utf-8'})

async def h_auth(req):
    try:
        body = await req.json()
    except Exception:
        return web.json_response({'ok': False, 'guest': True})
    user = check_init_data(body.get('initData', ''), BOT_TOKEN)
    if not user or not user.get('id'):
        return web.json_response({'ok': False, 'guest': True})
    uid = str(user['id'])
    name = (user.get('first_name') or user.get('username') or 'Игрок').strip()
    if uid not in USERS:
        USERS[uid] = {'name': name, 'money': 0}
    else:
        USERS[uid]['name'] = name
    save_users()
    return web.json_response({'ok': True, 'user_id': uid, 'name': name,
                              'state': USERS[uid].get('state') or {}})

async def h_state(req):
    try:
        body = await req.json()
    except Exception:
        return web.json_response({'ok': False}, status=400)
    uid = str(body.get('user_id', ''))
    if uid and uid in USERS:
        state = body.get('state') or {}
        USERS[uid]['state'] = state
        USERS[uid]['money'] = state.get('money', 0)
        save_users()
        return web.json_response({'ok': True})
    return web.json_response({'ok': False}, status=403)

async def h_top(req):
    top = sorted(USERS.items(), key=lambda kv: kv[1].get('money', 0), reverse=True)[:20]
    return web.json_response({'ok': True,
                              'top': [{'name': u.get('name', 'Игрок'),
                                       'money': u.get('money', 0)} for _, u in top]})

def build_app():
    app = web.Application(client_max_size=2 * 1024 * 1024)
    app.router.add_get('/', h_index)
    app.router.add_get('/static/index.html', h_index)
    app.router.add_post('/api/auth', h_auth)
    app.router.add_post('/api/state', h_state)
    app.router.add_get('/api/top', h_top)
    return app

WELCOME = ('🚗 <b>Генератор номеров РФ</b>\n\n'
           'Крути номера, продавай редкие, открывай кейсы и поднимайся в топе!\n'
           'Нажимай кнопку, чтобы открыть игру.')

def build_keyboard():
    if not WEBAPP_URL:
        return None, None
    inline = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text='🎮 Открыть игру', web_app=WebAppInfo(url=WEBAPP_URL))]])
    reply = ReplyKeyboardMarkup(keyboard=[[
        KeyboardButton(text='🎮 Играть', web_app=WebAppInfo(url=WEBAPP_URL))]],
        resize_keyboard=True)
    return inline, reply

dp = Dispatcher()

@dp.message(F.text)
async def any_text_message(message: types.Message):
    inline, reply = build_keyboard()
    if reply:
        await message.answer(WELCOME, reply_markup=reply)
    else:
        await message.answer(WELCOME)
    if inline:
        await message.answer('Игра здесь 👇', reply_markup=inline)

@dp.message()
async def fallback_message(message: types.Message):
    inline, _ = build_keyboard()
    if inline:
        await message.answer('Открывай игру кнопкой 👇', reply_markup=inline)
    else:
        await message.answer(WELCOME)

async def main():
    load_users()
    if not BOT_TOKEN:
        logging.warning('BOT_TOKEN не задан: запущен только веб-сервер')
    if not WEBAPP_URL:
        logging.warning('WEBAPP_URL не задан: кнопка-игра не будет открываться')
    if BOT_TOKEN:
        bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        asyncio.create_task(dp.start_polling(bot))
        logging.info('Бот запущен')
    runner = web.AppRunner(build_app())
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', PORT)
    await site.start()
    logging.info('Веб-сервер запущен на порту %s', PORT)
    if WEBAPP_URL:
        logging.info('Ссылка на игру: %s', WEBAPP_URL)
    await asyncio.Event().wait()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    asyncio.run(main())
