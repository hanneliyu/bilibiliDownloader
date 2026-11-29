"""A tiny local web UI (http://127.0.0.1:8765) — no extra web framework needed."""
from __future__ import annotations

import json
import os
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import core

STATIC = Path(__file__).with_name("static")
DEFAULT_FOLDER = str(Path.home() / "Downloads" / "Bilibili")


class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.items: dict[int, dict] = {}
        self.running = False
        self.folder = ""

    def snapshot(self) -> dict:
        with self.lock:
            return {"running": self.running, "folder": self.folder,
                    "items": [self.items[k] for k in sorted(self.items)]}


JOB = Job()


def pick_folder(initial: str) -> str:
    """Open the OS folder picker on this machine (the server runs locally)."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.askdirectory(initialdir=initial or str(Path.home()), title="选择保存文件夹") or ""
    finally:
        root.destroy()


def run_job(episodes, folder, quality, cookies, prefix):
    def on_event(ev):
        with JOB.lock:
            JOB.items[ev["index"]] = {**JOB.items.get(ev["index"], {}), **ev}

    try:
        core.download(episodes, folder, quality, cookies, prefix, on_event, JOB.cancel)
    finally:
        with JOB.lock:
            JOB.running = False


class Handler(BaseHTTPRequestHandler):
    server_version = "BiliBatch/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _host_ok(self) -> bool:
        # Blocks DNS-rebinding: only answer requests addressed to localhost.
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        if self.path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/status":
            return self._json(JOB.snapshot())
        if self.path == "/api/defaults":
            return self._json({"folder": DEFAULT_FOLDER})
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        # Requiring a JSON content type forces a CORS preflight, so other websites can't drive this API.
        if not self._host_ok() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._send(403, b"forbidden", "text/plain")
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._json({"error": "bad json"}, 400)

        try:
            if self.path == "/api/info":
                info = core.get_info(data.get("url", ""), data.get("cookies") or None)
                return self._json(info.to_dict())

            if self.path == "/api/pick-folder":
                try:
                    return self._json({"folder": pick_folder(data.get("initial", ""))})
                except Exception as e:
                    return self._json({"error": f"无法打开文件夹选择窗口，请手动输入路径（{e}）"}, 500)

            if self.path == "/api/download":
                with JOB.lock:
                    if JOB.running:
                        return self._json({"error": "已有下载任务在进行"}, 409)
                    folder = os.path.abspath(os.path.expanduser(data.get("folder") or DEFAULT_FOLDER))
                    episodes = [core.Episode(int(e["index"]), str(e["title"]), str(e["url"]))
                                for e in data.get("episodes", [])]
                    if not episodes:
                        return self._json({"error": "没有选择任何视频"}, 400)
                    JOB.running, JOB.folder = True, folder
                    JOB.cancel.clear()
                    JOB.items = {e.index: {"index": e.index, "title": e.title, "status": "queued"} for e in episodes}
                threading.Thread(target=run_job, daemon=True, args=(
                    episodes, folder, int(data.get("quality") or 1080),
                    data.get("cookies") or None, bool(data.get("prefix", True)))).start()
                return self._json({"ok": True, "folder": folder})

            if self.path == "/api/cancel":
                JOB.cancel.set()
                return self._json({"ok": True})

            if self.path == "/api/open-folder":
                folder = JOB.folder
                if folder and os.path.isdir(folder):
                    if os.name == "nt":
                        os.startfile(folder)  # noqa: S606 - local folder chosen by the user
                    else:
                        webbrowser.open(Path(folder).as_uri())
                return self._json({"ok": True})
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:
            return self._json({"error": str(e)[-400:]}, 500)
        self._send(404, b"not found", "text/plain")


def free_port(preferred: int) -> int:
    for port in [preferred, *range(preferred + 1, preferred + 50)]:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def serve(port: int = 8765, open_browser: bool = True):
    port = free_port(port)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"B站批量下载器已启动：{url}  （关闭此窗口即退出）", flush=True)
    if open_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
