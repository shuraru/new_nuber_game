# -*- coding: utf-8 -*-
# Генератор номеров РФ (телефоны) — сервер: веб-игра + Telegram-бот
# Только стандартная библиотека: сборка не может упасть на установке зависимостей.
import os, sys, json, time, hmac, hashlib, threading, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
os.makedirs(DATA, exist_ok=True)
USERS_FILE = os.path.join(DATA, "users.json")
CRASH_FILE = os.path.join(DATA, "crash.log")

def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S") + " " + str(msg), flush=True)

def crash(msg):
    try:
        with open(CRASH_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + str(msg) + "\n")
    except Exception:
        pass

def fail(step):
    import traceback
    err = traceback.format_exc()
    crash("=== ОШИБКА [" + step + "] ===\n" + err)
    lines = err.strip().splitlines()
    log("ОШИБКА [" + step + "]: " + (lines[-1] if lines else step))

def read_env():
    cfg = {"BOT_TOKEN": "", "WEBAPP_URL": "https://bot-1798018612-8063-haxuvcex.bothost.tech", "PORT": "3000"}
    envp = os.path.join(BASE, ".env")
    if os.path.exists(envp):
        try:
            for line in open(envp, encoding="utf-8"):
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line: continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            fail(".env")
    for k in list(cfg.keys()):
        if os.environ.get(k): cfg[k] = os.environ[k]
    return cfg

CFG, TOKEN = {}, ""
try:
    CFG = read_env(); TOKEN = CFG.get("BOT_TOKEN", "")
    if not TOKEN: crash("В .env нет BOT_TOKEN — бот-часть отключена, игра работает")
except Exception: fail("config")

LOCK = threading.Lock()

def load_users():
    try:
        with open(USERS_FILE, encoding="utf-8") as f: return json.load(f)
    except Exception: return {}

def save_users(d):
    try:
        tmp = USERS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, USERS_FILE)
    except Exception: crash("save_users")

def tg_api(method, params=None):
    if not TOKEN: return None
    try:
        url = "https://api.telegram.org/bot" + TOKEN + "/" + method
        req = urllib.request.Request(url) if params is None else urllib.request.Request(
            url, data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=35) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        log("tg_api " + method + ": " + repr(e)); return None

def _user_from_initdata(init_data):
    try:
        return json.loads(dict(p.split("=",1) for p in init_data.split("&") if "=" in p).get("user", "{}"))
    except Exception:
        return {}

def verify_initdata(init_data):
    try:
        pairs = sorted(p for p in init_data.split("&") if p and not p.startswith("hash="))
        secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        h = hmac.new(secret, "\n".join(pairs).encode(), hashlib.sha256).hexdigest()
        given = dict(p.split("=",1) for p in init_data.split("&") if "=" in p).get("hash","")
        return hmac.compare_digest(h, given)
    except Exception:
        return False

def polling_loop():
    offset = 0
    while True:
        try:
            params = urllib.parse.urlencode({"timeout": 30, "offset": offset,
                "allowed_updates": json.dumps(["message"])})
            r = tg_api("getUpdates?" + params)
            if not r or not r.get("ok"):
                time.sleep(5); continue
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                chat = (msg.get("chat") or {}).get("id")
                if not chat: continue
                kb = {"inline_keyboard": [[{"text": "Открыть игру", "web_app": {"url": CFG.get("WEBAPP_URL","")}}]]}
                tg_api("sendMessage", {"chat_id": chat, "text": "Генератор номеров РФ — крутите номер и зарабатывайте!",
                                       "reply_markup": kb})
        except Exception:
            fail("polling")
        time.sleep(1)

def start_polling():
    if not TOKEN:
        log("Бот-часть отключена: нет токена в .env"); return
    me = tg_api("getMe")
    if me and me.get("ok"):
        log("Бот запущен: @" + me["result"].get("username", "?"))
        threading.Thread(target=polling_loop, daemon=True).start()
    else:
        log("getMe не ответил — проверьте токен. Игра (веб) работает без бота.")

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        log("%s [%s] %s" % (self.client_address[0], time.strftime("%d/%b/%Y:%H:%M:%S"), fmt % args))
    def _send(self, code, body, ctype):
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except Exception: pass
    def _json(self, obj):
        self._send(200, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")
    def do_GET(self):
        try:
            if self.path in ("/", "/index.html", "/static/index.html"):
                p = os.path.join(BASE, "static", "index.html")
                self._send(200, open(p, "rb").read() if os.path.exists(p) else b"<h1>static/index.html not found</h1>",
                           "text/html; charset=utf-8")
            elif self.path == "/api/ping":
                self._json({"ok": True, "time": int(time.time())})
            elif self.path == "/api/rating":
                users = load_users()
                top = sorted(users.values(), key=lambda u: u.get("earned", 0), reverse=True)[:50]
                self._json({"ok": True, "top": [{"name": u.get("name","Игрок"), "earned": u.get("earned",0)} for u in top]})
            else:
                self._send(404, b'{"ok":false}', "application/json")
        except Exception:
            fail("GET " + self.path)
            try: self._send(500, b'{"ok":false}', "application/json")
            except Exception: pass
    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
            try: data = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            except Exception: data = {}
            if self.path == "/api/login":
                if data.get("initData") and TOKEN and verify_initdata(data["initData"]):
                    usr = _user_from_initdata(data["initData"])
                    uid = "tg" + str(usr.get("id", 0))
                    with LOCK:
                        users = load_users()
                        u = users.get(uid, {"money": 500, "btc": 0, "earned": 0})
                        u["name"] = (usr.get("first_name") or "Игрок")[:32]
                        users[uid] = u; save_users(users)
                    self._json({"ok": True, "user": u})
                else:
                    self._json({"ok": True, "guest": True})
            elif self.path == "/api/save":
                if data.get("initData") and TOKEN and verify_initdata(data["initData"]):
                    usr = _user_from_initdata(data["initData"])
                    uid = "tg" + str(usr.get("id", 0))
                    with LOCK:
                        users = load_users()
                        users[uid] = {"name": (usr.get("first_name") or data.get("name","Игрок"))[:32],
                                      "money": int(data.get("money",0)), "btc": int(data.get("btc",0)),
                                      "earned": int(data.get("earned",0))}
                        save_users(users)
                    self._json({"ok": True})
                else:
                    self._json({"ok": False, "guest": True})
            else:
                self._send(404, b'{"ok":false}', "application/json")
        except Exception:
            fail("POST " + self.path)
            try: self._send(500, b'{"ok":false}', "application/json")
            except Exception: pass

def main():
    log("=== СТАРТ ===")
    log("Python " + sys.version.split()[0])
    port = int(CFG.get("PORT", "3000"))
    log("Веб-сервер запущен на порту " + str(port))
    log("Ссылка на игру: " + CFG.get("WEBAPP_URL", ""))
    start_polling()
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        fail("main"); time.sleep(3)
        try: main()
        except BaseException:
            fail("main-restart"); time.sleep(3)
