from studio_config import CODE, DATA, SETTINGS, LINKED, PORT, page
from models import BASE, CUSTOM, FISH, fish_ready, ready
from library import BUILTINS, CHARACTERS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys, os, json, time, re, threading, secrets, subprocess, webbrowser, urllib.request
from pathlib import Path
from library import library, add, validate, STYLES, SANDBOX, decode, manage_voice
import references, clips, books, shelf

pause_book = threading.Event()
import_lock = threading.Lock()
from urllib.parse import urlsplit

os.chdir(DATA)
port = PORT
host = f"127.0.0.1:{port}"
url = "http://" + host
out = Path("outputs")
out.mkdir(exist_ok=True, mode=0o700)
lock = threading.Lock()
state = {"phase": "ready", "msg": "准备就绪"}
prefix = re.escape(SETTINGS.get("legacyPrefix") or "Voice")
pat = r"(?:Voice|" + prefix + r")-\d{8}-\d{6}-[a-f0-9]{6}\.(wav|mp3)"


def progress(msg):
    with lock:
        state["msg"] = msg


def render(cfg, report):
    error = "生成失败，请检查终端提示，或将长句分行后重试"
    cmd = SANDBOX + [sys.executable, "-u", str(CODE / "synth.py")]
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as p:
        p.stdin.write(json.dumps(cfg))
        p.stdin.close()
        for line in p.stdout:
            if line.startswith("错误 "):
                error = line[3:].strip()
            if line.startswith("正在"):
                report(line.strip())
        if p.wait():
            raise RuntimeError(error)


def run(cfg, is_book=False):
    try:
        if is_book:
            if not books.generate(cfg, render, pause_book, progress):
                with lock:
                    state.update(phase="paused", msg="有声书已暂停")
                return
        else:
            render(cfg, progress)
        message = "已保存到 outputs"
        if not is_book and cfg.get("publishAudio") is True:
            try:
                message = shelf.publish_recording(
                    cfg["file"], cfg.get("recordingName", "口播")
                )
            except Exception as exc:
                print("发布录音失败", exc, flush=True)
                message = "录音已保存在本机，iCloud 发布失败"
        if is_book and books.auto_publish(cfg):
            progress("整本已生成，正在发布到 iCloud")
            message = shelf.publish_completed(cfg) or message
        with lock:
            state.update(phase="done", msg=message, file=cfg["file"])
    except Exception as e:
        with lock:
            state.update(phase="error", msg=str(e))


# Fixed actions only. Never accept arbitrary download URLs or shell commands.
INSTALLERS = {
    "base": ("Qwen3-TTS Base", ["download_models.py", "base"]),
    "custom": ("Qwen3-TTS CustomVoice", ["download_models.py", "custom"]),
    "fish": ("Fish Audio S2 Pro", ["install_fish.py"]),
    "index": ("IndexTTS-2", ["install_index.py"]),
    "samples": ("角色试听", ["generate_samples.py"]),
}


def installed(key):
    if key == "fish":
        return fish_ready()
    if key == "index":
        return references.available()
    if key == "samples":
        return ready(CUSTOM) and all(
            (Path("voice-samples") / (k + ".wav")).is_file() for k in CHARACTERS
        )
    return ready(BASE if key == "base" else CUSTOM)


def installation_state():
    return {k: installed(k) for k in INSTALLERS}


def update_install(msg, percent=None):
    with lock:
        state.update(msg=msg, percent=percent)


def install_model(key):
    label, command = INSTALLERS[key]
    try:
        asset = None
        count = 0
        with subprocess.Popen(
            [sys.executable, "-u", str(CODE / command[0]), *command[1:]],
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, "UV_HTTP_TIMEOUT": "180"},
        ) as child:
            for raw in child.stdout:
                line = raw.strip()
                print(line, flush=True)
                if line.startswith("ASSET "):
                    _, offset, size, total, filename = line.split(" ", 4)
                    asset = (int(offset), int(size), int(total), filename)
                    update_install("下载 " + filename, int(offset) * 100 // int(total))
                elif line in CHARACTERS and key == "samples":
                    count += 1
                    update_install(
                        "生成试听 " + str(count) + "/" + str(len(CHARACTERS)),
                        count * 100 // len(CHARACTERS),
                    )
                elif re.fullmatch(r"\d+/\d+", line):
                    if asset:
                        start, size, total, name = asset
                        current, n = map(int, line.split("/"))
                        update_install(
                            "下载 " + name + " · " + line,
                            min(99, int((start + size * current / n) * 100 / total)),
                        )
                    else:
                        update_install("下载分片 " + line)
                elif line.startswith(("[", "下载 ", "已校验", "正在准备")):
                    update_install(line)
            if child.wait() or not installed(key):
                raise RuntimeError(
                    label
                    + " 未完成，请检查网络、磁盘空间和模型目录，重试可复用完整分片"
                )
        with lock:
            if key == "custom":
                BUILTINS.update(CHARACTERS)
            state.update(
                phase="ready", installing=False, msg=label + " 已就绪", percent=100
            )
    except Exception as exc:
        with lock:
            state.update(phase="error", installing=False, msg=str(exc), percent=None)


MODEL_PATHS = {
    "base": BASE,
    "custom": CUSTOM,
    "index": references.INDEX_MODEL,
    "fish": FISH,
}


def model_locations():
    result = {}
    for key, path in MODEL_PATHS.items():
        actual = path.resolve()
        try:
            unique = {}
            for path in actual.rglob("*"):
                if path.is_file():
                    stat = path.stat()
                    unique[(stat.st_dev, stat.st_ino)] = stat.st_size
            size = sum(unique.values())
        except OSError:
            size = 0
        result[key] = dict(path=str(actual), size=size)
    return result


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
        try:
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Audio previews may be cancelled as the page closes.
            self.close_connection = True

    def audio(self, p):
        # Stream long books in bounded chunks and support browser seeking.
        size = p.stat().st_size
        start, end = 0, size - 1
        requested = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if requested:
            start = int(requested[1])
            if requested[2]:
                end = min(end, int(requested[2]))
            if start > end:
                return self.send_error(416)
        try:
            self.send_response(206 if requested else 200)
            self.send_header("Accept-Ranges", "bytes")
            if requested:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header(
                "Content-Type", "audio/mpeg" if p.suffix == ".mp3" else "audio/wav"
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers()
            with p.open("rb") as stream:
                stream.seek(start)
                while start <= end:
                    block = stream.read(min(131072, end - start + 1))
                    if not block:
                        break
                    self.wfile.write(block)
                    start += len(block)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_GET(self):
        if self.headers.get("Host") != host:
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == "/models":
            return self.send(dict(models=installation_state(), paths=model_locations()))
        if path == "/":
            return self.send(page(), "text/html; charset=utf-8")
        if path in ("/studio.js", "/studio.css"):
            typ = "application/javascript" if path.endswith(".js") else "text/css"
            return self.send((CODE / path[1:]).read_bytes(), typ + "; charset=utf-8")
        if path.startswith("/takes/"):
            key = path.removeprefix("/takes/")
            if re.fullmatch(clips.ID, key) and clips.valid(key):
                return self.send(
                    (clips.ROOT / (key + ".wav")).read_bytes(), "audio/wav"
                )
            return self.send_error(404)
        if path == "/books":
            with shelf.guard:
                items = books.listing()
            return self.send(dict(books=items))
        if path == "/references":
            return self.send(
                dict(
                    records=list(references.catalog().values()),
                    available=references.available(),
                )
            )
        if path.startswith("/references/"):
            key = path.removeprefix("/references/")
            if key in references.catalog():
                try:
                    return self.send(
                        (references.BANK / key / "ref.wav").read_bytes(), "audio/wav"
                    )
                except FileNotFoundError:
                    pass
            return self.send_error(404)
        if path.startswith("/samples/"):
            key = path.removeprefix("/samples/")
            if key in library() and not library()[key]["path"]:
                wav = Path("voice-samples") / (key + ".wav")
                if wav.is_file() and not wav.is_symlink():
                    return self.audio(wav)
            return self.send_error(404)
        if path.startswith("/voices/"):
            item = library().get(path.removeprefix("/voices/"))
            if item and item["path"]:
                wav = item["path"] / "ref.wav"
                if wav.is_file() and not wav.is_symlink():
                    return self.audio(wav)
            return self.send_error(404)
        if path == "/favicon.ico":
            return self.send(b"", status=204)
        if path == "/voices":
            if ready(CUSTOM) and not BUILTINS:
                BUILTINS.update(CHARACTERS)
            return self.send(
                {
                    "voices": [
                        dict(
                            id=k,
                            name=v["name"],
                            clone=bool(v["path"]),
                            linked=k in LINKED,
                            sample=bool(v["path"])
                            or (Path("voice-samples") / (k + ".wav")).is_file(),
                        )
                        for k, v in library().items()
                    ],
                    "styles": list(STYLES),
                    "base": ready(BASE),
                    "icloud": shelf.HELPER.is_file(),
                }
            )
        if path == "/status":
            with lock:
                data = state.copy()
                data["models"] = installation_state()
                data["pausing"] = bool(
                    data.get("book") and data["phase"] == "busy" and pause_book.is_set()
                )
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
            return self.audio(p)
        self.send_error(404)

    def do_POST(self):
        if (
            self.path
            not in (
                "/index/install",
                "/models/install",
                "/models/reveal",
                "/manage",
                "/voices/manage",
                "/books/delete",
                "/books/icloud",
                "/books/publish",
                "/books/withdraw",
                "/books/reveal",
                "/generate",
                "/voices",
                "/references",
                "/references/remove",
                "/books/preview",
                "/books/start",
                "/books/pause",
                "/books/resume",
            )
            or self.headers.get("Host") != host
            or self.headers.get("Origin") != url
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if (
                not 1
                <= n
                <= (
                    36 * 1024**2
                    if self.path in ("/voices", "/references")
                    else books.MAX_REQUEST
                    if self.path in ("/books/preview", "/books/start")
                    else 160000
                )
            ):
                raise ValueError("提交内容过大")
            c = json.loads(self.rfile.read(n))
            if self.path in ("/index/install", "/models/install"):
                if self.path == "/index/install" and c == {"confirm": "IndexTTS-2"}:
                    c = {"model": "index", "confirm": True}
                if (
                    not isinstance(c, dict)
                    or set(c) != {"model", "confirm"}
                    or c["confirm"] is not True
                    or c["model"] not in INSTALLERS
                ):
                    raise ValueError("请选择要安装的模型并确认")
                key = c["model"]
                with lock:
                    if state["phase"] == "busy":
                        return self.send({"msg": "请等待当前任务完成"}, status=409)
                    if key == "samples" and not ready(CUSTOM):
                        raise ValueError("请先安装 CustomVoice")
                    if not installed(key):
                        state.update(
                            phase="busy",
                            installing=True,
                            model=key,
                            percent=None,
                            job=None,
                            book=None,
                            file=None,
                            msg="正在准备安装…",
                        )
                        threading.Thread(
                            target=install_model, args=(key,), daemon=True
                        ).start()
                    elif key == "custom":
                        BUILTINS.update(CHARACTERS)
                return self.send({"ok": True})
            if self.path == "/models/reveal":
                folder = MODEL_PATHS.get(c["model"])
                if not folder or not folder.is_dir():
                    raise ValueError("模型目录不存在")
                if subprocess.run(["/usr/bin/open", str(folder.resolve())]).returncode:
                    raise ValueError("无法打开模型目录")
                return self.send({"ok": True})
            if self.path == "/books/delete":
                try:
                    with import_lock:
                        with lock:
                            if (
                                state["phase"] == "busy"
                                and state.get("book") == c["id"]
                            ):
                                raise ValueError(
                                    "正在合成此书，请先暂停，等本批结束后再删除"
                                )
                        result = shelf.delete_book(c["id"], c.get("cloud", False))
                        with lock:
                            if state.get("book") == c["id"]:
                                state.update(
                                    phase="ready",
                                    book=None,
                                    job=None,
                                    file=None,
                                    msg="准备就绪",
                                )
                    return self.send(result)
                except OSError:
                    return self.send(
                        {"msg": "删除失败，请检查本机和 iCloud 文件权限"}, status=400
                    )
            if self.path in (
                "/books/icloud",
                "/books/publish",
                "/books/withdraw",
                "/books/reveal",
            ):
                try:
                    action = {
                        "/books/icloud": shelf.describe,
                        "/books/publish": shelf.publish,
                        "/books/withdraw": shelf.withdraw,
                        "/books/reveal": shelf.reveal,
                    }[self.path]
                    result = action(c["id"])
                    return self.send(result)
                except (OSError, subprocess.SubprocessError) as e:
                    msg = (
                        "磁盘空间不足"
                        if getattr(e, "errno", 0) == 28
                        else "无法访问 iCloud 云盘，请检查系统设置和文件夹权限"
                    )
                    return self.send({"msg": msg}, status=400)
            if self.path in ("/manage", "/voices/manage"):
                with import_lock, lock:
                    if c["action"] == "delete":
                        if state["phase"] == "busy":
                            raise ValueError("请在合成完成后删除人物")
                        for folder in books.ROOT.glob("*/book.json"):
                            info = books.read(folder.parent.name)
                            if (
                                not info.get("complete")
                                and info["row"]["voice"] == c["id"]
                            ):
                                raise ValueError(
                                    "未完成的有声书正在使用此人物，请先完成或删除该任务"
                                )
                    manage_voice(c)
                return self.send({"ok": True})
            if self.path == "/voices":
                with import_lock:
                    key = add(c)
                return self.send({"id": key})
            if self.path in ("/references", "/references/remove"):
                with import_lock:
                    if self.path == "/references":
                        key = references.add_reference(c, decode)
                    else:
                        with lock:
                            if state["phase"] == "busy":
                                raise ValueError("合成中，请稍后移除参考录音")
                            key = c["id"]
                            references.remove_reference(key)
                    return self.send(dict(id=key))
            with import_lock, lock:
                if not isinstance(c, dict):
                    raise ValueError("请求格式错误")
                if self.path == "/books/preview":
                    return self.send(books.summary(books.prepare(c)))
                if self.path == "/books/pause":
                    if (
                        state["phase"] != "busy"
                        or not state.get("book")
                        or state["book"] != c.get("id")
                    ):
                        raise ValueError("当前没有对应的有声书任务")
                    pause_book.set()
                    return self.send(dict(ok=True))
                if self.path in ("/books/start", "/books/resume"):
                    if state["phase"] == "busy":
                        raise ValueError("已有生成任务")
                    info = (
                        books.create(books.prepare(c), auto=c.get("autoPublish", False))
                        if self.path == "/books/start"
                        else books.read(c["id"])
                    )
                    if info.get("complete"):
                        raise ValueError("本书已经生成")
                    pause_book.clear()
                    state.update(
                        phase="busy",
                        msg="正在准备有声书",
                        job=info["file"],
                        book=info["id"],
                        file=None,
                    )
                    threading.Thread(target=run, args=(info, True), daemon=True).start()
                    return self.send(books.summary(info))
                validate(c)
                if state["phase"] == "busy":
                    return self.send({"msg": "已有生成任务"}, status=409)
                clips.assign(c)
                c["file"] = (
                    time.strftime("Voice-%Y%m%d-%H%M%S-")
                    + secrets.token_hex(3)
                    + "."
                    + c["fmt"]
                )
                state.update(
                    phase="busy",
                    msg="正在启动合成",
                    file=None,
                    book=None,
                    job=c["file"],
                )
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
        self.send(
            {"ok": True, "job": c["file"], "takes": [r["_take"] for r in c["lines"]]}
        )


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
