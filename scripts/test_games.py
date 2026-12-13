#!/usr/bin/env python3
"""Open every game in headless Chrome and report which ones are broken.

Uses only the Python standard library: a tiny static file server, a tiny
WebSocket client and the Chrome DevTools Protocol.

    python3 scripts/test_games.py                  # test everything in data/games.json
    python3 scripts/test_games.py slope tetris     # test just these slugs
    python3 scripts/test_games.py --list FILE.json # test [{"slug":..,"path":..}] entries

Writes test-results/results.json, test-results/shots/<slug>.jpg and prints a
summary. Verdicts: ok / suspect / broken / missing.
"""
import argparse
import base64
import functools
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


# ----------------------------------------------------------------- web server
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map)
    extensions_map.update({".wasm": "application/wasm", ".js": "text/javascript",
                           ".mjs": "text/javascript", ".json": "application/json",
                           ".webp": "image/webp", ".svg": "image/svg+xml"})

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


def start_server(root, port=0):
    handler = functools.partial(QuietHandler, directory=root)
    srv = Server(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ------------------------------------------------------------ websocket client
class WS:
    def __init__(self, url):
        u = urllib.parse.urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port))
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n" % (u.path, u.hostname, u.port, key))
        self.sock.sendall(req.encode())
        self.buf = b""
        self.parts = []
        while b"\r\n\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("websocket handshake failed")
            self.buf += chunk
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ConnectionError("websocket handshake refused: %r" % head[:80])

    def send(self, text):
        data = text.encode()
        head = bytearray([0x81])
        n = len(data)
        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head.append(0x80 | 126)
            head += struct.pack(">H", n)
        else:
            head.append(0x80 | 127)
            head += struct.pack(">Q", n)
        mask = os.urandom(4)
        head += mask
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(head) + body)

    def _frame(self):
        """Pop one complete frame off the buffer, or return None if it is not all here yet."""
        buf = self.buf
        if len(buf) < 2:
            return None
        n, pos = buf[1] & 0x7F, 2
        if n == 126:
            if len(buf) < 4:
                return None
            n, pos = struct.unpack(">H", buf[2:4])[0], 4
        elif n == 127:
            if len(buf) < 10:
                return None
            n, pos = struct.unpack(">Q", buf[2:10])[0], 10
        if len(buf) < pos + n:
            return None
        self.buf = buf[pos + n:]
        return buf[0], buf[pos:pos + n]

    def recv(self, timeout):
        """Return one text message, or None on timeout."""
        deadline = time.time() + timeout
        while True:
            frame = self._frame()
            if frame is None:
                left = deadline - time.time()
                if left <= 0:
                    return None
                self.sock.settimeout(left)
                try:
                    chunk = self.sock.recv(1 << 20)
                except socket.timeout:
                    return None
                if not chunk:
                    raise ConnectionError("websocket closed")
                self.buf += chunk
                continue
            b0, payload = frame
            op = b0 & 0x0F
            if op == 0x9:      # ping
                continue
            if op == 0x8:
                raise ConnectionError("websocket closed by peer")
            self.parts.append(payload)
            if b0 & 0x80:
                msg = b"".join(self.parts).decode("utf-8", "replace")
                self.parts = []
                return msg


# ------------------------------------------------------------------------ CDP
class CDP:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0
        self.events = []
        self.replies = {}

    def send(self, method, params=None, session=None):
        self.next_id += 1
        msg = {"id": self.next_id, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        return self.next_id

    def pump(self, timeout):
        raw = self.ws.recv(timeout)
        if raw is None:
            return False
        msg = json.loads(raw)
        if "id" in msg:
            self.replies[msg["id"]] = msg
        else:
            self.events.append(msg)
        return True

    def call(self, method, params=None, session=None, timeout=30):
        mid = self.send(method, params, session)
        end = time.time() + timeout
        while mid not in self.replies:
            left = end - time.time()
            if left <= 0:
                return {}
            self.pump(left)
        reply = self.replies.pop(mid)
        return reply.get("result", {"_error": reply.get("error")})

    def wait(self, seconds):
        end = time.time() + seconds
        while True:
            left = end - time.time()
            if left <= 0:
                return
            self.pump(left)


# ------------------------------------------------------------------ png probe
def png_stats(data):
    """(fraction of pixels in the most common colour, number of distinct colours)."""
    pos, idat, w, h, ct = 8, b"", 0, 0, 6
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, _bd, ct = struct.unpack(">IIBB", chunk[:10])
        elif typ == b"IDAT":
            idat += chunk
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}.get(ct, 4)
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    counts = {}
    i = 0
    for _ in range(h):
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif ft == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        prev = line
        for x in range(0, stride, bpp):
            key = (line[x] >> 4, line[x + 1 if bpp > 2 else x] >> 4, line[x + 2 if bpp > 2 else x] >> 4)
            counts[key] = counts.get(key, 0) + 1
    total = max(1, w * h)
    return max(counts.values()) / total, len(counts)


PROBE_JS = r"""(() => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 40 && r.height > 40; };
  const body = document.body;
  return JSON.stringify({
    title: document.title,
    url: location.href,
    textLen: body ? body.innerText.trim().length : 0,
    text: body ? body.innerText.trim().replace(/\s+/g, ' ').slice(0, 160) : '',
    canvases: [...document.querySelectorAll('canvas')].filter(vis).length,
    embeds: [...document.querySelectorAll('iframe,embed,object,ruffle-player,ruffle-embed,ruffle-object')]
      .map(e => (e.tagName.toLowerCase() + ':' + (e.src || e.data || '')).slice(0, 140)),
    elements: document.querySelectorAll('body *').length,
    brokenImages: [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.src).map(i => i.src).slice(0, 8)
  });
})()"""

NOISE = ("favicon", "googletagmanager", "google-analytics", "googlesyndication", "doubleclick",
         "clarity.ms", "gstatic.com/cv", "adsbygoogle", "analytics", "gamemonetize", "gamedistribution",
         "crazygames", "poki", "facebook", "twitter", "sentry", "cloudflareinsights", "histats", "addthis")


def is_noise(url):
    u = url.lower()
    return any(n in u for n in NOISE)


def test_batch(cdp, base, batch, wait, shots_dir):
    """batch: list of {"slug","path"}; returns list of result dicts."""
    tabs = []
    for g in batch:
        rel = g["path"]
        res = {"slug": g["slug"], "path": rel, "exceptions": [], "consoleErrors": [],
               "failedLocal": [], "failedExternal": [], "dialogs": []}
        remote = rel.startswith(("http://", "https://"))
        fs_path = os.path.join(ROOT, urllib.parse.unquote(rel.split("?")[0].split("#")[0]))
        if not remote and not os.path.isfile(fs_path):
            res["verdict"] = "missing"
            res["why"] = "entry file does not exist"
            tabs.append((g, None, None, res))
            continue
        tid = cdp.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        sid = cdp.call("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
        for m in ("Page.enable", "Runtime.enable", "Network.enable", "Log.enable"):
            cdp.call(m, {}, sid)
        cdp.call("Emulation.setDeviceMetricsOverride",
                 {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False}, sid)
        res["url"] = rel if remote else base + urllib.parse.quote(rel, safe="/?=&#%")
        res["origin"] = "/".join(res["url"].split("/")[:3]) + "/"
        cdp.send("Page.navigate", {"url": res["url"]}, sid)
        tabs.append((g, tid, sid, res))

    by_session = {sid: res for _, _, sid, res in tabs if sid}
    requests = {}

    def drain():
        for ev in cdp.events:
            res = by_session.get(ev.get("sessionId"))
            if res is None:
                continue
            m, p = ev["method"], ev.get("params", {})
            if m == "Network.requestWillBeSent":
                requests[p["requestId"]] = (p["request"]["url"], p.get("type", ""))
            elif m == "Network.responseReceived":
                r = p["response"]
                if p.get("type") == "Document" and "docStatus" not in res and r["url"].split("#")[0] == res["url"].split("#")[0]:
                    res["docStatus"] = r["status"]
                if r["status"] >= 400 and not is_noise(r["url"]):
                    item = "%s %s" % (r["status"], r["url"])
                    (res["failedLocal"] if r["url"].startswith(res["origin"]) else res["failedExternal"]).append(item)
            elif m == "Network.loadingFailed":
                url, _typ = requests.get(p["requestId"], ("?", ""))
                err = p.get("errorText", "")
                if p.get("canceled") or "ERR_ABORTED" in err or is_noise(url) or url.startswith(("data:", "blob:")):
                    continue
                item = "%s %s" % (err, url)
                (res["failedLocal"] if url.startswith(res["origin"]) else res["failedExternal"]).append(item)
            elif m == "Runtime.exceptionThrown":
                d = p.get("exceptionDetails", {})
                text = (d.get("exception", {}).get("description") or d.get("text") or "").split("\n")[0]
                res["exceptions"].append(text[:220])
            elif m == "Log.entryAdded":
                e = p["entry"]
                if e.get("level") == "error" and not is_noise(e.get("url", "") + e.get("text", "")):
                    res["consoleErrors"].append((e.get("text", "")[:160] + " " + e.get("url", "")[-80:]).strip())
            elif m == "Page.javascriptDialogOpening":
                res["dialogs"].append(p.get("message", "")[:120])
                cdp.send("Page.handleJavaScriptDialog", {"accept": True}, ev["sessionId"])
        cdp.events.clear()

    end = time.time() + wait
    clicked = False
    while time.time() < end:
        cdp.wait(0.5)
        drain()
        if not clicked and end - time.time() < wait * 0.45:
            clicked = True
            for _, _, sid, _ in tabs:
                if sid:
                    for typ in ("mousePressed", "mouseReleased"):
                        cdp.send("Input.dispatchMouseEvent",
                                 {"type": typ, "x": 640, "y": 360, "button": "left", "clickCount": 1}, sid)

    out = []
    for g, tid, sid, res in tabs:
        if sid is None:
            out.append(res)
            continue
        probe = cdp.call("Runtime.evaluate", {"expression": PROBE_JS, "returnByValue": True}, sid, timeout=8)
        try:
            res["page"] = json.loads(probe["result"]["value"])
        except Exception:
            res["page"] = {}
        cdp.call("Page.bringToFront", {}, sid, timeout=5)
        cdp.wait(0.3)
        small = cdp.call("Page.captureScreenshot", {
            "format": "png", "clip": {"x": 0, "y": 0, "width": 1280, "height": 720, "scale": 0.08}}, sid, timeout=15)
        try:
            res["flat"], res["colors"] = png_stats(base64.b64decode(small["data"]))
            res["flat"] = round(res["flat"], 3)
        except Exception:
            res["flat"], res["colors"] = None, None
        shot = cdp.call("Page.captureScreenshot", {
            "format": "jpeg", "quality": 72,
            "clip": {"x": 0, "y": 0, "width": 1280, "height": 720, "scale": 0.5}}, sid, timeout=15)
        if shot.get("data"):
            with open(os.path.join(shots_dir, g["slug"] + ".jpg"), "wb") as f:
                f.write(base64.b64decode(shot["data"]))
        drain()
        cdp.call("Target.closeTarget", {"targetId": tid}, timeout=10)
        for k in ("exceptions", "consoleErrors", "failedLocal", "failedExternal"):
            res[k] = list(dict.fromkeys(res[k]))[:12]
        res["verdict"], res["why"] = judge(res)
        out.append(res)
    cdp.events.clear()
    return out


def judge(res):
    page = res.get("page", {})
    blank = res.get("flat") is not None and res["flat"] > 0.985
    status = res.get("docStatus", 200)
    hard_local = [f for f in res["failedLocal"]
                  if f.split("?")[0].lower().endswith((".js", ".mjs", ".wasm", ".swf", ".data", ".unityweb", ".json", ".css"))]
    if status >= 400:
        return "broken", "page returns HTTP %s" % status
    if blank and (res["exceptions"] or res["failedLocal"] or res["failedExternal"]):
        return "broken", "blank screen with errors"
    if hard_local and res["exceptions"]:
        return "broken", "missing files and script errors"
    if blank and not page.get("embeds"):
        return "suspect", "screen is blank"
    if hard_local:
        return "suspect", "missing local files"
    if res["exceptions"]:
        return "suspect", "script errors"
    if res["failedExternal"]:
        return "suspect", "external resources failed"
    if res["failedLocal"]:
        return "suspect", "missing local assets"
    return "ok", ""


def find_chrome():
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    sys.exit("Could not find Chrome. Install Google Chrome to run the game tests.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--list", help="JSON file with [{slug, path}] to test instead of data/games.json")
    ap.add_argument("--out", default=os.path.join(ROOT, "test-results"))
    ap.add_argument("--wait", type=float, default=12.0, help="seconds to let each game load")
    ap.add_argument("--parallel", type=int, default=4)
    args = ap.parse_args()

    if args.list:
        games = json.load(open(args.list))
    else:
        games = [{"slug": g["slug"], "path": g["path"]}
                 for g in json.load(open(os.path.join(ROOT, "data", "games.json")))["games"]
                 ]
    if args.slugs:
        games = [g for g in games if g["slug"] in args.slugs]
    shots = os.path.join(args.out, "shots")
    os.makedirs(shots, exist_ok=True)

    srv = start_server(ROOT)
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    profile = tempfile.mkdtemp(prefix="gametest-")
    dbg = socket.socket()
    dbg.bind(("127.0.0.1", 0))
    dbg_port = dbg.getsockname()[1]
    dbg.close()
    chrome = subprocess.Popen([
        find_chrome(), "--headless=new", "--remote-debugging-port=%d" % dbg_port,
        "--user-data-dir=" + profile, "--no-first-run", "--no-default-browser-check",
        "--mute-audio", "--autoplay-policy=no-user-gesture-required", "--window-size=1280,720",
        "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
        "--disable-features=Translate,MediaRouter", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    results = []
    try:
        ws_url = None
        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % dbg_port, timeout=1) as r:
                    ws_url = json.load(r)["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.25)
        if not ws_url:
            sys.exit("Chrome did not start")
        cdp = CDP(WS(ws_url))
        for i in range(0, len(games), args.parallel):
            batch = games[i:i + args.parallel]
            try:
                got = test_batch(cdp, base, batch, args.wait, shots)
            except Exception as e:  # keep going if one batch blows up
                got = [{"slug": g["slug"], "path": g["path"], "verdict": "suspect",
                        "why": "tester error: %s" % e, "exceptions": [], "consoleErrors": [],
                        "failedLocal": [], "failedExternal": []} for g in batch]
                cdp = CDP(WS(ws_url))
            for r in got:
                results.append(r)
                print("%-8s %-34s %s" % (r["verdict"].upper(), r["slug"], r.get("why", "")), flush=True)
    finally:
        chrome.terminate()
        try:
            chrome.wait(5)
        except Exception:
            chrome.kill()
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)

    # merge with earlier results when only some slugs were tested
    out_file = os.path.join(args.out, "results.json")
    if args.slugs and os.path.exists(out_file):
        old = {r["slug"]: r for r in json.load(open(out_file))}
        old.update({r["slug"]: r for r in results})
        results_all = list(old.values())
    else:
        results_all = results
    json.dump(results_all, open(out_file, "w"), indent=1)
    tally = {}
    for r in results:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    print("\n" + "  ".join("%s: %d" % kv for kv in sorted(tally.items())))
    print("Details: %s" % out_file)


if __name__ == "__main__":
    main()
