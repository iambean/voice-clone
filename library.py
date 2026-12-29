import base64
import re
import secrets
import subprocess
import tempfile
import wave
from pathlib import Path

from models import BASE, CUSTOM, ready, fish_ready

from studio_config import DATA as ROOT, LINKED, SETTINGS

PROFILES = ROOT / "profiles"

PROFILES.mkdir(mode=0o700, exist_ok=True)
CHARACTERS = {
    "vivian": "Vivian",
    "serena": "Serena",
    "uncle_fu": "Uncle Fu",
    "eric": "Eric",
    "dylan": "Dylan",
    "ryan": "Ryan",
    "aiden": "Aiden",
    "ono_anna": "Ono Anna",
    "sohee": "Sohee",
}
BUILTINS = CHARACTERS.copy() if ready(CUSTOM) else {}
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
from emotion import STYLES, compile_script
import references


def library():
    book = {}
    for key, item in LINKED.items():
        if key in CHARACTERS:
            raise ValueError("挂载声线 ID 与内置角色重复")
        folder = ROOT / item["folder"]
        if folder.is_symlink() or (PROFILES / f".{key}-removed").exists():
            continue
        alias = PROFILES / f".{key}-name"
        if all(
            (folder / f).is_file() and not (folder / f).is_symlink()
            for f in ("ref.wav", "ref.txt")
        ):
            book[key] = {
                "name": alias.read_text()
                if alias.is_file() and not alias.is_symlink()
                else item["name"],
                "path": folder,
            }
    for p in sorted(PROFILES.glob("v-*")):
        if not re.fullmatch("v-[0-9a-f]{16}", p.name) or p.is_symlink():
            continue
        if all(
            not (p / x).is_symlink() and (p / x).is_file()
            for x in ["name.txt", "ref.txt", "ref.wav"]
        ):
            book[p.name] = {"name": (p / "name.txt").read_text(), "path": p}
    for key, name in BUILTINS.items():
        book[key] = {"name": name, "path": None}
    return book


def add(c):
    name = c["name"].strip()
    text = c["transcript"].strip()
    if not 1 <= len(name) <= 40 or not re.search(r"\w", text) or len(text) > 600:
        raise ValueError("请填写声线名称和准确的参考原文")
    if name.casefold() in [v["name"].casefold() for v in library().values()]:
        raise ValueError("声线名称已存在，请换一个名称")
    key = "v-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory(dir=PROFILES) as tmp:
        p = Path(tmp)
        decode(p, c["data"])
        (p / "name.txt").write_text(name)
        (p / "ref.txt").write_text(text)
        p.rename(PROFILES / key)
    return key


def manage(c):
    key = c["id"]
    voices = library()
    if key not in voices:
        raise ValueError("人物不存在")
    p = voices[key]["path"]
    if not p:
        raise ValueError("不能修改内置角色")
    if c["action"] == "rename":
        name = c["name"].strip()
        if not 1 <= len(name) <= 40 or any(
            v["name"].casefold() == name.casefold()
            for k, v in library().items()
            if k != key
        ):
            raise ValueError("名称为空、过长或重复")
        dest = PROFILES / f".{key}-name" if key in LINKED else p / "name.txt"
        tmp = PROFILES / (".name-" + secrets.token_hex(10))
        tmp.write_text(name)
        tmp.replace(dest)
    elif c["action"] == "delete":
        if key in LINKED:
            (PROFILES / f".{key}-removed").touch(mode=0o600)
            return
        if SETTINGS.get("archiveVoices"):
            p.rename(PROFILES / (".removed-" + key))
            return
        for f in ("name.txt", "ref.txt", "ref.wav"):
            (p / f).unlink()
        if not any(p.iterdir()):
            p.rmdir()
    else:
        raise ValueError()


manage_voice = manage


def decode(p, data):
    raw = p / "input"
    raw.write_bytes(base64.b64decode(data, validate=True))
    if raw.stat().st_size > 25 * 1024**2:
        raise ValueError("录音不能超过 25 MB")
    cmd = SANDBOX + [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "wav,mp3,mov,flac,ogg,aac,aiff,matroska,webm",
        "-i",
        str(raw),
        "-t",
        "31",
        "-vn",
        "-ac",
        "1",
        "-ar",
        "24000",
        "-af",
        "highpass=f=70",
        "-c:a",
        "pcm_s16le",
        str(p / "ref.wav"),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=45)
    except subprocess.SubprocessError:
        raise ValueError("录音解码失败，请换用 WAV、MP3 或 M4A") from None
    with wave.open(str(p / "ref.wav")) as w:
        if not 3 <= w.getnframes() / 24000 <= 30:
            raise ValueError("请选择 3 至 30 秒的录音")
        if max(map(abs, memoryview(w.readframes(w.getnframes())).cast("h"))) < 70:
            raise ValueError("参考音量过低")
    raw.unlink()


def validate(c):
    if "lines" not in c and "text" in c and SETTINGS.get("defaultVoice") in LINKED:
        c.update(
            mode="solo",
            lines=[
                dict(
                    voice=SETTINGS["defaultVoice"],
                    text=c["text"],
                    speed=c.get("speed", 1),
                )
            ],
        )
    if (
        c["mode"] not in ("solo", "dialog", "mix")
        or c["fmt"] not in ("wav", "mp3")
        or type(c["norm"]) != bool
    ):
        raise ValueError()
    lines = c["lines"]
    book = library()
    if (
        not isinstance(lines, list)
        or not 1 <= len(lines) <= 80
        or (c["mode"] == "solo" and len(lines) != 1)
    ):
        raise ValueError()
    if not 0 <= c["pause"] <= 3000 or not 0.45 <= c["temp"] <= 0.95:
        raise ValueError()
    records = references.catalog()
    sources = {e["source"] for e in records.values()}
    count = 0
    for row in lines:
        if (
            row["voice"] not in book
            or not re.search(r"\w", row["text"])
            or row.setdefault("style", "自然") not in STYLES
        ):
            raise ValueError("每一段都需要选择声线并输入台词")
        model = row.setdefault("model", "qwen")
        if model not in ("qwen", "index", "fish"):
            raise ValueError("不支持的合成模型")
        if model == "qwen" and book[row["voice"]]["path"] and not ready(BASE):
            raise ValueError("请先下载 Base 模型")
        if model == "fish":
            if "<|" in row["text"]:
                raise ValueError("Fish 台词不能包含保留的控制符")
            if not book[row["voice"]]["path"]:
                raise ValueError("Fish 需要克隆声线")
            if not fish_ready():
                raise ValueError("请先在模型管理中安装 Fish")
        if model == "index":
            if row["voice"] in BUILTINS:
                raise ValueError("IndexTTS-2 需要克隆声线，内置角色请选择 Qwen3-TTS")
            if not references.available():
                raise ValueError("IndexTTS-2 未就绪，请检查本地运行环境")
            if row.setdefault(
                "source", SETTINGS.get("defaultSource", "")
            ) not in sources | {""}:
                raise ValueError("情感来源已不存在，请重新选择")
            row["_references"] = {
                e["style"]: e["id"]
                for e in records.values()
                if e["source"] == row["source"]
            }
        count += len(row["text"])
        for k, default, lo, hi in [
            ("pitch", 0, -6, 6),
            ("speed", 1, 0.65, 1.6),
            ("gain", 0, -24, 9),
            ("pan", 0, -100, 100),
            ("gap", 0.35, 0, 15),
            ("start", 0, 0, 1800),
        ]:
            v = row.setdefault(k, default)
            if type(v) not in (float, int) or not lo <= v <= hi:
                raise ValueError("参数超出范围")
    if count > 3000:
        raise ValueError("总字数不能超过 3000")
    list(compile_script(c, BUILTINS))
