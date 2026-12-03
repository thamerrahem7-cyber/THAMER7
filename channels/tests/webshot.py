import os, sys, threading, time, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake")); sys.path.insert(0, os.path.dirname(HERE))
sys.argv = ["shots.py", "ar", "/tmp/ignore"]
exec(open(os.path.join(HERE, "shots.py")).read().split("s = FakeSession()")[0])
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from THAMER7.web.api import Api
api = Api(e2.engine)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _go(self, m):
        u = urlparse(self.path); q = dict((k, v[0]) for k, v in parse_qs(u.query).items())
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if m == "POST" else b""
        code, ct, data = api.handle(m, u.path, q, body, self.headers.get("X-T7-Pin") or q.get("pin"))
        self.send_response(code); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(data)
    def do_GET(self): self._go("GET")
    def do_POST(self): self._go("POST")
srv = ThreadingHTTPServer(("127.0.0.1", 8799), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
pin = eng.store["pin"]
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 412, "height": 915}, device_scale_factor=2)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto("http://127.0.0.1:8799/")
    pg.screenshot(path="/home/claude/shots/web_0_login.png")
    pg.fill("#pin", pin); pg.click("text=دخول"); time.sleep(1.8)
    pg.screenshot(path="/home/claude/shots/web_1_order.png")
    pg.click(".tab[data-p=smart]"); pg.fill("#cmd", "الرياضة أولاً ثم العراقية ثم السعودية"); pg.click("text=معاينة"); time.sleep(1)
    pg.screenshot(path="/home/claude/shots/web_2_smart.png", full_page=False)
    pg.click("text=تطبيق الترتيب"); time.sleep(0.8)
    pg.click(".tab[data-p=repair]"); time.sleep(1)
    pg.screenshot(path="/home/claude/shots/web_3_repair.png")
    pg.click(".tab[data-p=signal]"); time.sleep(0.8)
    pg.screenshot(path="/home/claude/shots/web_4_signal.png")
    pg.click(".tab[data-p=history]"); time.sleep(0.8)
    pg.screenshot(path="/home/claude/shots/web_5_history.png")
    # drag test: move row 3 to top on order tab
    pg.click(".tab[data-p=order]"); time.sleep(1)
    pg.locator("#list .row .handle").nth(4).scroll_into_view_if_needed(); time.sleep(0.3)
    h = pg.locator("#list .row .handle").nth(4).bounding_box(); t = pg.locator("#list .row .handle").nth(1).bounding_box()
    pg.mouse.move(h["x"]+5, h["y"]+5); pg.mouse.down(); pg.mouse.move(t["x"]+5, t["y"]+2, steps=8); pg.mouse.up(); time.sleep(0.3)
    vis = pg.is_visible("#bar")
    print("dirty", pg.evaluate("dirty"), pg.evaluate("$('bar').style.display"), pg.evaluate("[].slice.call(document.querySelectorAll('#list .row')).slice(0,6).map(function(r){return r.dataset.i})"))
    if vis:
        pg.click("text=حفظ الترتيب"); time.sleep(1)
    print("save bar shown:", vis, "errors:", errs)
    # multi select: tick 3 channels, show the bar, move them to the top, then delete two
    pg.goto("http://127.0.0.1:8799/"); time.sleep(1.5)
    pg.click(".tab[data-p=order]"); time.sleep(1)
    cks = pg.locator("#list .row:not(.marker) .ck")
    n0 = cks.count()
    for k in (3, 5, 6):
        cks.nth(k).check()
    time.sleep(0.5)
    print("selbar:", pg.is_visible("#selbar.on"), pg.inner_text("#selN"))
    pg.screenshot(path="/home/claude/shots/web_6_multi.png")
    pg.click("text=⇡ لأول القائمة"); time.sleep(1.2)
    pg.on("dialog", lambda d: d.accept())
    cks = pg.locator("#list .row:not(.marker) .ck")
    cks.nth(0).check(); cks.nth(1).check()
    pg.click("text=🗑 حذف"); time.sleep(1.5)
    pg.click(".tab[data-p=smart]"); time.sleep(0.6)
    chips = pg.locator("#bdCat .chip")
    chips.nth(0).click(); pg.locator("#bdCat .chip").nth(3).click(); pg.locator("#bdCountry .chip").nth(0).click(); pg.locator("#bdSat .chip").nth(0).click()
    pg.locator("#builder").scroll_into_view_if_needed(); time.sleep(0.4)
    pg.screenshot(path="/home/claude/shots/web_7_builder.png")
    pg.click("text=رتّب الآن"); time.sleep(1.2)
    print("builder order:", pg.inner_text("#bdOrder"), "errors:", errs)
    pg.click(".tab[data-p=remote]"); time.sleep(1.5)
    pg.screenshot(path="/home/claude/shots/web_8_remote.png")
    pg.click(".tab[data-p=more]"); time.sleep(1.2)
    pg.screenshot(path="/home/claude/shots/web_9_more.png")
    print("remote/more errors:", errs)
    print("multi rows", n0, "->", pg.locator("#list .row:not(.marker) .ck").count(), "errors:", errs)
    b.close()
srv.shutdown()
