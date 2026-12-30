"""Check in a real browser that the built app opens without a good connection: python -X utf8 tools/offline.py

Every scenario has its own server and browser, and they run at the same time. After a first visit the server is gone, never answers, or stops midway; then a first visit whose download broke off, and the arrival of a new version.
"""
import http.server
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parent.parent / "docs"
FILES = {f.name: f.read_bytes() for f in DOCS.iterdir() if f.is_file()}
VERSION = re.search(rb"VERSION = '(\w{12})'", FILES["sw.js"])[1]
NEXT = b"0123456789ab"
TYPES = {"html": "text/html; charset=utf-8", "js": "text/javascript", "png": "image/png", "webmanifest": "application/manifest+json"}
READY = "async () => { for (const k of await caches.keys()) if (await (await caches.open(k)).match('./')) return !!navigator.serviceWorker.controller; return false }"


class Site:
    def __init__(self):
        self.mode, self.new, self.over = "good", False, threading.Event()
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                site.answer(self)

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads, block_on_close = True, False

            def handle_error(self, *a):
                pass  # the browser hangs up on purpose in these scenarios

        self.server = Server(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/faraz/"

    def answer(self, h):
        name, mode = h.path.split("?")[0].removeprefix("/faraz/") or "index.html", self.mode
        if mode == "gone" or name not in FILES:
            return
        if mode == "silent":
            self.over.wait(20)
            return
        body = FILES[name]
        if self.new:
            body = body.replace(VERSION, NEXT)
        page = h.headers.get("Sec-Fetch-Dest") == "document"
        cut = name == "index.html" and (mode == "stall" or mode == "page only" and not page)
        h.send_response(200)
        h.send_header("Content-Type", TYPES[name.rsplit(".")[-1]])
        h.send_header("Content-Length", str(len(body)))
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        h.wfile.write(body[:60000] if cut else body)
        h.wfile.flush()
        if cut and mode == "stall":
            self.over.wait(20)


def ready(page):
    end = time.time() + 10
    while time.time() < end:
        if page.evaluate(READY):
            return True
        time.sleep(.2)
    return False


def scenario(name):
    lines, site = [], Site()

    def note(ok, text):
        lines.append(("ok    " if ok else "FAIL  ") + f"[{name}] {text}")

    def visit(context, text, address=""):
        page, start = context.new_page(), time.time()
        try:
            page.goto(site.url + address, timeout=8000, wait_until="commit")
            page.wait_for_selector(".band" if address else ".home a", timeout=6000)
            note(True, f"{text}: {time.time() - start:.1f}s")
        except Exception as e:
            note(False, f"{text}: {str(e).splitlines()[0]}")
        return page

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context()
        site.mode = "page only" if name == "broken" else "good"
        page = visit(context, "first visit")
        if name == "broken":
            time.sleep(2)
            site.mode = "good"
            page.evaluate("dispatchEvent(new Event('online'))")
        note(ready(page), "offline copy ready")
        if name == "new version":
            page.close()
            site.new = True
            page = visit(context, "visit after a new version")
            time.sleep(4)
            note(page.locator("#fresh").is_visible(), "the reader is told of the new version")
            page.click("#fresh")
            page.wait_for_function("v => window.document.readyState === 'complete' && VERSION === v", arg=NEXT.decode(), timeout=6000)
            time.sleep(1)
            note(not page.locator("#fresh").is_visible(), "its button opens the new version and goes away")
        page.close()
        site.mode = name if name in ("silent", "stall") else "gone"
        page = visit(context, "next visit")
        if name == "new version":
            note(page.evaluate("VERSION") == NEXT.decode(), "the new version is the one that opens")
        visit(context, "a text", "#/sahifa-27")
        site.over.set()
        browser.close()
    return lines


with ThreadPoolExecutor(5) as pool:
    result = [line for lines in pool.map(scenario, ("gone", "silent", "stall", "broken", "new version")) for line in lines]
print("\n".join(result))
raise SystemExit(any(line.startswith("FAIL") for line in result))
