import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from library import SANDBOX, STYLES, add, library, manage, validate
from models import BASE, ready

import_lock = threading.Lock()


os.chdir(Path(__file__).resolve().parent)
port = int(os.getenv("PORT", "8765"))
host = f"127.0.0.1:{port}"
url = "http://" + host
out = Path("outputs")
out.mkdir(exist_ok=True, mode=0o700)
lock = threading.Lock()
state = {"phase": "ready", "msg": "准备就绪"}
pat = r"Voice-\d{8}-\d{6}-[a-f0-9]{6}\.(wav|mp3)"


def run(cfg):
    try:
        error = "生成失败，请检查终端提示，或将长句分行后重试"
        cmd = SANDBOX + [sys.executable, "-u", "synth.py"]
        with subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        ) as p:
            p.stdin.write(json.dumps(cfg))
            p.stdin.close()
            for line in p.stdout:
                if line.startswith("错误 "):
                    error = line[3:].strip()
                if line.startswith("正在"):
                    with lock:
                        state["msg"] = line.strip()
            if p.wait():
                raise RuntimeError(error)
        with lock:
            state.update(phase="done", msg="已保存到 outputs", file=cfg["file"])
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        with lock:
            state.update(phase="error", msg=str(e))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, typ="application/json", status=200):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self';media-src 'self' blob:;style-src 'self' 'unsafe-inline';script-src 'self' 'unsafe-inline';frame-ancestors 'none';base-uri 'none';form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != host:
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == "/":
            return self.send(Path("ui.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/voices":
            return self.send(
                {
                    "voices": [
                        {"id": k, "name": v["name"], "clone": bool(v["path"])}
                        for k, v in library().items()
                    ],
                    "styles": list(STYLES),
                    "base": ready(BASE),
                }
            )
        if path == "/status":
            with lock:
                data = state.copy()
            files = sorted(
                (
                    p
                    for p in out.iterdir()
                    if re.fullmatch(pat, p.name) and p.is_file() and not p.is_symlink()
                ),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            return self.send(
                dict(data, app="VoiceStudio", files=[p.name for p in files[:20]])
            )
        name = path.removeprefix("/audio/")
        p = out / name
        if (
            path.startswith("/audio/")
            and re.fullmatch(pat, name)
            and not p.is_symlink()
            and p.is_file()
        ):
            return self.send(
                p.read_bytes(), "audio/mpeg" if name.endswith(".mp3") else "audio/wav"
            )
        self.send_error(404)

    def do_POST(self):
        if (
            self.path not in ("/generate", "/voices", "/manage")
            or self.headers.get("Host") != host
            or self.headers.get("Origin") != url
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if not 1 <= n <= (36 * 1024**2 if self.path == "/voices" else 90000):
                raise ValueError("提交内容过大")
            c = json.loads(self.rfile.read(n))
            if self.path == "/voices":
                with import_lock:
                    key = add(c)
                return self.send({"id": key})
            if self.path == "/manage":
                with lock, import_lock:
                    if state["phase"] == "busy":
                        raise ValueError("请等待合成结束")
                    manage(c)
                return self.send({"ok": True})
            with lock:
                if state["phase"] == "busy":
                    return self.send({"msg": "已有生成任务"}, status=409)
                validate(c)
                c["file"] = (
                    time.strftime("Voice-%Y%m%d-%H%M%S-")
                    + secrets.token_hex(3)
                    + "."
                    + c["fmt"]
                )
                state.update(phase="busy", msg="正在启动合成", file=None)
                threading.Thread(target=run, args=(c,), daemon=True).start()
        except (ValueError, TypeError, AttributeError, KeyError) as e:
            return self.send(
                {
                    "msg": str(e)
                    if isinstance(e, ValueError) and str(e)
                    else "请检查输入内容"
                },
                status=400,
            )
        self.send({"ok": True})


if __name__ == "__main__":
    try:
        s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            url + "/status", timeout=2
        ) as f:
            if json.load(f).get("app") != "VoiceStudio":
                raise
        print("已运行", url)
        if "--no-open" not in sys.argv:
            webbrowser.open(url)
        sys.exit()
    print("声线工作台", url, "  Ctrl+C 停止服务")
    if "--no-open" not in sys.argv:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        s.server_close()
