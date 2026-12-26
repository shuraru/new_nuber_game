# -*- coding: utf-8 -*-
# Генератор номеров РФ — бот + веб-сервер. Только стандартная библиотека Python.
import json, os, sys, time, hmac, hashlib, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.request, urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data')
STATIC = os.path.join(BASE, 'static')
os.makedirs(DATA, exist_ok=True)

def log(msg):
    print(time.strftime('%Y-%m-%d %H:%M:%S') + ' ' + str(msg), flush=True)

def crash(err):
    try:
        with open(os.path.join(DATA, 'crash.log'), 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S') + ' ' + err + '\n')
    except Exception:
        pass

def load_env():
    env = {}
    p = os.path.join(BASE, '.env')
    try:
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                for ln in f:
                    ln = ln.strip()
                    if ln and not ln.startswith('#') and '=' in ln:
                        k, v = ln.split('=', 1)
                        env[k.strip()] = v.strip()
    except Exception:
        pass
    for k in ('BOT_TOKEN', 'WEBAPP_URL', 'PORT'):
        if k in os.environ:
            env[k] = os.environ[k]
    return env

ENV = load_env()
TOKEN = ENV.get('BOT_TOKEN', '').strip()
WEBAPP_URL = ENV.get('WEBAPP_URL', '').strip()
try:
    PORT = int(ENV.get('PORT') or 3000)
except Exception:
    PORT = 3000

USERS_FILE = os.path.join(DATA, 'users.json')
LOCK = threading.Lock()

def load_users():
    try:
        with open(USERS_FILE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def save_users(u):
    tmp = USERS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(u, f, ensure_ascii=False)
    os.replace(tmp, USERS_FILE)

def default_state():
    return {'money': 0, 'btc': 0, 'safe': [], 'fav': [], 'phones': [],
            'up': {'auto': 0, 'luck': 0, 'asell': 0},
            'stats': {'spins': 0, 'earned': 0, 'best': 0, 'rar': [0, 0, 0, 0, 0, 0]},
            'tasks': {'day': '', 'done': []},
            'cal': {'claimed': ''},
            'alb': {}, 'ach': [], 'theme': 0}

def verify_init_data(init_data):
    if not init_data or not TOKEN:
        return None
    try:
        pairs = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        h = pairs.pop('hash', '')
        if not h:
            return None
        dcs = '\n'.join(k + '=' + pairs[k] for k in sorted(pairs))
        secret = hmac.new(b'WebAppData', TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
        if calc != h:
            return None
        user = json.loads(pairs.get('user', '{}'))
        if not user.get('id'):
            return None
        return user
    except Exception:
        return None

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a):
        pass

    def _send(self, code, body=b'', ctype='text/html; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_GET(self):
        try:
            path = urllib.parse.urlparse(self.path).path
            if path in ('/', '/index.html'):
                p = os.path.join(STATIC, 'index.html')
            elif path.startswith('/static/'):
                rel = path[len('/static/'):]
                p = os.path.normpath(os.path.join(STATIC, rel))
                if not p.startswith(STATIC):
                    return self._send(404, b'404')
            elif path == '/api/rating':
                with LOCK:
                    users = load_users()
                top = sorted(users.values(), key=lambda x: x.get('money', 0), reverse=True)[:50]
                out = [{'name': u.get('name', 'Игрок'), 'money': u.get('money', 0)} for u in top]
                return self._send(200, json.dumps(out, ensure_ascii=False).encode(), 'application/json')
            elif path == '/ping':
                return self._send(200, b'OK', 'text/plain')
            else:
                p = os.path.join(STATIC, path.lstrip('/'))
            if os.path.isfile(p):
                with open(p, 'rb') as f:
                    data = f.read()
                if p.endswith('.html'):
                    ctype = 'text/html; charset=utf-8'
                elif p.endswith('.css'):
                    ctype = 'text/css'
                elif p.endswith('.js'):
                    ctype = 'application/javascript'
                elif p.endswith('.png'):
                    ctype = 'image/png'
                elif p.endswith('.jpg') or p.endswith('.jpeg'):
                    ctype = 'image/jpeg'
                else:
                    ctype = 'application/octet-stream'
                self._send(200, data, ctype)
            else:
                self._send(404, b'404 page not found')
        except Exception:
            crash('GET error:\n' + traceback.format_exc())
            try:
                self._send(500, b'server error')
            except Exception:
                pass

    def do_POST(self):
        try:
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except Exception:
                n = 0
            raw = self.rfile.read(n) if n > 0 else b'{}'
            try:
                req = json.loads(raw.decode('utf-8'))
            except Exception:
                req = {}
            path = urllib.parse.urlparse(self.path).path

            if path == '/api/init':
                user = verify_init_data(req.get('initData', ''))
                if user:
                    uid = str(user.get('id'))
                    name = user.get('first_name') or 'Игрок'
                    with LOCK:
                        users = load_users()
                        st = users.get(uid)
                        if not isinstance(st, dict) or 'money' not in st:
                            st = default_state()
                            users[uid] = st
                            save_users(users)
                    resp = {'ok': True, 'guest': False, 'user': {'id': uid, 'name': name}, 'state': st}
                    return self._send(200, json.dumps(resp, ensure_ascii=False).encode(), 'application/json')
                resp = {'ok': True, 'guest': True, 'user': {'id': 'guest', 'name': 'Гость'}, 'state': None}
                return self._send(200, json.dumps(resp, ensure_ascii=False).encode(), 'application/json')

            if path == '/api/save':
                user = verify_init_data(req.get('initData', ''))
                if not user:
                    return self._send(200, json.dumps({'ok': False, 'guest': True}).encode(), 'application/json')
                uid = str(user.get('id'))
                st = req.get('state') or {}
                st['name'] = user.get('first_name') or 'Игрок'
                st['money'] = max(0, int(st.get('money', 0) or 0))
                with LOCK:
                    users = load_users()
                    users[uid] = st
                    save_users(users)
                return self._send(200, b'{"ok":true}', 'application/json')

            return self._send(404, b'404 page not found')
        except Exception:
            crash('POST error:\n' + traceback.format_exc())
            try:
                self._send(500, b'server error')
            except Exception:
                pass

def tg_api(method, params):
    data = json.dumps(params).encode()
    req = urllib.request.Request(
        'https://api.telegram.org/bot' + TOKEN + '/' + method,
        data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)

def poll_loop():
    offset = 0
    me = None
    while True:
        try:
            me = tg_api('getMe', {})
            log('Бот запущен: @' + me['result']['username'])
            break
        except Exception as e:
            crash('getMe: ' + repr(e))
            log('Не удалось подключиться к Telegram, повтор через 5 с: ' + repr(e))
            time.sleep(5)
    while True:
        try:
            r = tg_api('getUpdates', {'offset': offset, 'timeout': 30})
            for u in r.get('result', []):
                offset = max(offset, u['update_id'] + 1)
                msg = u.get('message') or {}
                chat_id = (msg.get('chat') or {}).get('id')
                if chat_id:
                    btn = {'inline_keyboard': [[{'text': '🎰 Открыть игру', 'web_app': {'url': WEBAPP_URL}}]]}
                    try:
                        tg_api('sendMessage', {'chat_id': chat_id,
                                               'text': 'Нажми кнопку, чтобы открыть игру 👇',
                                               'reply_markup': btn,
                                               'disable_web_page_preview': True})
                    except Exception:
                        crash('sendMessage:\n' + traceback.format_exc())
        except Exception:
            crash('polling:\n' + traceback.format_exc())
            time.sleep(5)

def main():
    log('Веб-сервер запущен на порту ' + str(PORT))
    log('Ссылка на игру: ' + (WEBAPP_URL or '(не задана в .env)'))
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), H)
    srv.daemon_threads = True
    if TOKEN:
        threading.Thread(target=poll_loop, daemon=True).start()
    else:
        log('BOT_TOKEN не задан — работает только веб-сервер')
    srv.serve_forever()

if __name__ == '__main__':
    try:
        main()
    except Exception:
        crash('FATAL:\n' + traceback.format_exc())
        print(traceback.format_exc(), flush=True)
        sys.exit(1)
