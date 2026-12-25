"""Тестова сторінка для браузера: власний тимчасовий профіль, місцевий сервер, запис подій.

Сторінка надсилає серверу на цьому ж комп'ютері вміст поля й кожну подію клавіатури.
Звичайний профіль браузера, вкладки та історія не зачіпаються.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = """<!doctype html><meta charset=utf-8><title>oykey-browser</title>
<h2>Самоперевірка oykey. Не чіпайте клавіатуру й мишу.</h2>
<textarea id=t autofocus spellcheck=false autocomplete=off style="width:95%;height:200px;font-size:24px"></textarea>
<script>
const t=document.getElementById('t');let ev=[],n=0,busy=false,dirty=true,mask=false;
// поле з маскою: пробіли ставить само, набрані ігнорує
const fit=s=>{s=s.replace(/ /g,'').slice(0,16);return[s.slice(0,5),s.slice(5,9),s.slice(9)].filter(x=>x).join(' ')};
const log=(...a)=>{ev.push([Math.round(performance.now()),...a]);dirty=true};
for(const k of['keydown','keyup'])t.addEventListener(k,e=>log(k=='keydown'?'+':'-',e.code,e.key));
t.addEventListener('input',e=>{log('=',e.inputType,e.data);if(mask){t.value=fit(t.value);t.setSelectionRange(99,99)}});
async function push(){if(busy||!dirty)return;busy=true;dirty=false;
 const b=JSON.stringify({clear:n,text:t.value,events:ev,focus:document.activeElement==t&&document.hasFocus()});
 try{const r=await(await fetch('/state',{method:'POST',body:b})).json();
  if(r.clear!=n){n=r.clear;mask=r.mask;t.value='';ev=[];t.focus();dirty=true}}catch(e){dirty=true}busy=false}
setInterval(()=>{dirty=true;push()},40);t.focus();
</script>"""


class Lab:
    def __init__(self, exe: str, extra: tuple[str, ...] = ()):
        self.state: dict = {"text": None, "events": [], "focus": False}
        self.clears, self.address, self.mask = 0, None, False
        lab = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, body: str, kind: str) -> None:
                raw = body.encode()
                self.send_response(200)
                self.send_header("Content-Type", f"{kind}; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                if url.path == "/a":            # сюди веде адресний рядок
                    lab.address = urllib.parse.unquote(url.query)
                self._reply(PAGE, "text/html")

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                lab.state = json.loads(raw)
                self._reply(json.dumps({"clear": lab.clears, "mask": lab.mask}), "application/json")

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.url = f"http://127.0.0.1:{self.port}/"
        self.process = subprocess.Popen([
            exe, f"--user-data-dir={self.tmp.name}", "--no-first-run", "--no-default-browser-check",
            "--disable-sync", "--disable-extensions", "--remote-debugging-port=0", *extra, self.url],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _tabs(self, command: str = "list") -> list[dict]:
        port = (Path(self.tmp.name) / "DevToolsActivePort").read_text().split()[0]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/{command}", timeout=3) as r:
            raw = r.read().decode()
        return json.loads(raw) if raw.startswith("[") else []

    def only_our_tab(self) -> None:
        """Закрити вітальні вкладки нового профілю."""
        try:
            tabs = [t for t in self._tabs() if t["type"] == "page"]
            for t in tabs:
                if not t["url"].startswith(self.url):
                    self._tabs("close/" + t["id"])
            for t in tabs:
                if t["url"].startswith(self.url):
                    self._tabs("activate/" + t["id"])
        except (OSError, ValueError, IndexError):
            pass

    def wait(self, ok, seconds: float) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if ok():
                return True
            time.sleep(0.03)
        return False

    def clear(self) -> bool:
        self.clears += 1
        return self.wait(lambda: self.state.get("clear") == self.clears, 3)

    def trace(self) -> str:
        """Що сталося в полі, одним рядком: +клавіша -клавіша =зміна тексту, з паузами в мс."""
        out, last = [], None
        for t, kind, a, b in self.state["events"]:
            gap = "" if last is None else f"{t - last}:"
            last = t
            if kind == "=":
                out.append(f"{gap}={b if b is not None else a}")
            else:
                out.append(f"{gap}{kind}{a.removeprefix('Key')}" + (f"({b})" if kind == "+" else ""))
        return " ".join(out)

    def close(self) -> None:
        self.process.terminate()
        try:
            self.process.wait(5)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.server.shutdown()
        self.tmp.cleanup()
