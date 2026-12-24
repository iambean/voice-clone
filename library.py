import base64
import re
import secrets
import subprocess
import tempfile
import wave
from pathlib import Path

from models import BASE, CUSTOM, ready

ROOT = Path(__file__).resolve().parent
PROFILES = ROOT / "profiles"

PROFILES.mkdir(mode=0o700, exist_ok=True)
BUILTINS = (
    {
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
    if ready(CUSTOM)
    else {}
)
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
# speed, pitch (semitones), pause ratio, delivery for CustomVoice
STYLES = {
    "自然": (1, 0, 1, ""),
    "愉快": (1.06, 1, 0.85, "带着笑意，轻快愉悦"),
    "兴奋": (1.12, 1.5, 0.7, "非常兴奋，有活力，重音鲜明"),
    "温柔": (0.94, 0.35, 1.22, "轻柔温暖地说，像在安慰朋友"),
    "平静": (0.96, -0.3, 1.15, "平静松弛地讲述"),
    "严肃": (0.95, -0.8, 1.2, "严肃认真、沉稳有力"),
    "低落": (0.88, -1.2, 1.35, "低落、伤感，声音放轻"),
    "愤怒": (1.08, 0.7, 0.75, "带着愤怒，语气强烈"),
    "疑问": (1, 0.65, 1.1, "好奇地发问，句尾自然上扬"),
    "自嘲": (0.98, -0.35, 1.25, "略带无奈地自嘲，带一点笑意"),
}


def library():
    book = {}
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
        raw = p / "input"
        raw.write_bytes(base64.b64decode(c["data"], validate=True))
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
        (p / "name.txt").write_text(name)
        (p / "ref.txt").write_text(text)
        p.rename(PROFILES / key)
    return key


def manage(c):
    key = c["id"]
    p = library()[key]["path"]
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
        tmp = p / "name.tmp"
        tmp.write_text(name)
        tmp.replace(p / "name.txt")
    elif c["action"] == "delete":
        for f in ("name.txt", "ref.txt", "ref.wav"):
            (p / f).unlink()
        if not any(p.iterdir()):
            p.rmdir()
    else:
        raise ValueError()


def validate(c):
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
    count = 0
    for row in lines:
        if (
            row["voice"] not in book
            or not re.search(r"\w", row["text"])
            or row.setdefault("style", "自然") not in STYLES
        ):
            raise ValueError("每一段都需要选择声线并输入台词")
        if book[row["voice"]]["path"] and not ready(BASE):
            raise ValueError("请先运行 .venv/bin/python download_models.py base")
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
