import os, sys, tempfile, threading, json, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from werkzeug.serving import make_server
import backend as appmod
from playwright.sync_api import sync_playwright

import logging
logging.getLogger('werkzeug').setLevel(logging.ERROR)
PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"

def start_server():
    tmp = tempfile.mkdtemp()
    app = appmod.create_app(db_path=os.path.join(tmp, "e2e.db"), dev_otp=True)
    srv = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

def api(method, path, token=None, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())

SHIM = "document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent='.hidden{display:none!important}';document.head.appendChild(s);});"

class Browser:
    def __init__(self, p):
        self.b = p.chromium.launch()
        self.ctx = self.b.new_context(locale="ar-EG", viewport={"width": 1400, "height": 900}, accept_downloads=True)
        self.ctx.add_init_script(SHIM)
        # لا إنترنت في بيئة الاختبار: نمنع الطلبات الخارجية (Tailwind/Fonts/Images)
        self.ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())
        self.errors = []
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: None if "tailwind is not defined" in str(e) else self.errors.append(f"PAGEERROR {self.page.url}: {e}"))
        self.page.on("console", lambda m: self.errors.append(f"CONSOLE {self.page.url}: {m.text}") if m.type == "error" and "ERR_FAILED" not in m.text and "Failed to load resource" not in m.text else None)
    def goto(self, path):
        self.page.goto(BASE + path, wait_until="load"); self.page.wait_for_timeout(350)
    def login_session(self, token, user):
        self.page.goto(BASE + "/404-x"); 
        self.page.evaluate("([t,u])=>{localStorage.setItem('healup_token',t);localStorage.setItem('healup_user',JSON.stringify(u))}", [token, user])
    def close(self): self.b.close()
