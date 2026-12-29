"""Plain text audiobook intake and resumable local synthesis."""

from pathlib import Path
import base64, json, re, secrets, shutil, subprocess, time
from library import validate, SANDBOX, library
from studio_config import LINKED
from emotion import split

ROOT = Path("outputs/.books")
MAX_BYTES = 1024 * 1024
MAX_CHARS = 200000
MAX_BATCHES = 2000
MAX_REQUEST = 4 * ((MAX_BYTES + 2) // 3) + 16384


def decode(name, encoded):
    if Path(name).suffix.lower() != ".txt":
        raise ValueError("只支持 TXT 纯文本，请先把 Word 或 PDF 另存为 TXT")
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise ValueError("文件内容无效") from None
    if not data:
        raise ValueError("TXT 文件为空")
    if len(data) > MAX_BYTES:
        raise ValueError(f"文件大小 {len(data):,} 字节，超过 1 MiB 上限")
    if data.lstrip().startswith(
        (
            b"PK\x03\x04",
            b"%PDF",
            b"\xd0\xcf\x11\xe0",
            b"{\\rtf",
            b"\x89PNG",
            b"\xff\xd8\xff",
            b"GIF8",
            b"RIFF",
            b"\x1f\x8b",
            b"\x7fELF",
        )
    ):
        raise ValueError("检测到二进制文件或文档格式，请上传纯文本")
    formats = (
        ["utf-16"]
        if data.startswith((b"\xff\xfe", b"\xfe\xff"))
        else ["utf-8-sig", "gb18030"]
    )
    for enc in formats:
        try:
            text = data.decode(enc)
            break
        except UnicodeError:
            continue
    else:
        raise ValueError("无法识别文本编码，请另存为 UTF-8 TXT")
    if re.search(
        r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]", text
    ) or text.lstrip().startswith(("%PDF-", "{\\rtf")):
        raise ValueError("内容含二进制数据，请使用纯文本")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not re.search(r"\w", text):
        raise ValueError("没有可朗读的文字")
    if len(text) > MAX_CHARS:
        raise ValueError(
            f"正文共 {len(text):,} 字符，超过 {MAX_CHARS:,} 字符，请分卷导入"
        )
    return text, enc


def batches(text):
    # Book text is literal. Brackets from chapter headings must not trigger script commands.
    text = text.translate(str.maketrans("[]【】", "（）（）"))
    pieces = []
    current = []
    size = 0
    for line in text.splitlines():
        if current and re.match(
            r"^\s*(第[一二三四五六七八九十百千万零〇两0-9]+[章卷回节]|chapter\s+\d+)",
            line,
            re.I,
        ):
            pieces.append("\n".join(current))
            current = []
            size = 0
        for part in split(line):
            if current and (size + len(part) > 540 or len(current) >= 35):
                pieces.append("\n".join(current))
                current = []
                size = 0
            current.append(part)
            size += len(part)
    if current:
        pieces.append("\n".join(current))
    if not pieces:
        raise ValueError("没有可朗读的文字")
    if len(pieces) > MAX_BATCHES:
        raise ValueError(
            f"共 {len(pieces):,} 批，超过 {MAX_BATCHES:,} 批，请合并零散短行或分卷"
        )
    return pieces


def prepare(c):
    text, enc = decode(c["name"], c["data"])
    parts = batches(text)
    row = {
        k: v
        for k, v in c["row"].items()
        if k
        in ("voice", "source", "model", "style", "strength", "speed", "pitch", "gain")
    }
    cfg = dict(
        mode="solo",
        norm=True,
        pause=300,
        temp=0.72,
        fmt="wav",
        lines=[dict(row, text=parts[0])],
    )
    validate(cfg)
    row = cfg["lines"][0]
    row.pop("text")
    if c["fmt"] not in ("wav", "mp3"):
        raise ValueError("请选择音频格式")
    return dict(
        name=Path(c["name"]).stem[:100],
        voice=library()[row["voice"]]["name"],
        row=row,
        fmt=c["fmt"],
        encoding=enc,
        count=len(text),
        preview=text[:240],
        minutes=max(1, round(len(text) / 240 / row["speed"])),
        total=len(parts),
        parts=parts,
    )


def auto_publish(info):
    marker = ROOT / info["id"] / "publish-on-complete.json"
    if marker.is_symlink() or not marker.is_file():
        return False
    try:
        return json.loads(marker.read_text()) == dict(
            id=info["id"], file=info["file"], target="icloud"
        )
    except (OSError, ValueError):
        return False


def generation_settings(info):
    # Use the saved voice identity even if the local voice library has changed.
    row = info.get("row") or {}
    voice = row.get("voice", "")
    model, source = row.get("model"), row.get("source")
    if model == "fish":
        model, source = "Fish Audio S2 Pro", "模型标签"
    elif model == "index":
        model = "IndexTTS-2"
        if source == "":
            source = "仅模型预设"
    elif model == "qwen" and voice:
        clone = voice.startswith("v-") or voice in LINKED
        model = "Qwen3-TTS Base" if clone else "Qwen3-TTS CustomVoice"
        source = "声线自带" if clone else "模型指令"
    return dict(
        model=model, source=source, style=row.get("style"), strength=row.get("strength")
    )


def summary(info):
    result = {k: v for k, v in info.items() if k not in ("row", "parts")}
    if info.get("parts"):
        counts = [part.count("\n") + 1 for part in info["parts"]]
        result.update(segments=sum(counts), saved=sum(counts[: info.get("done", 0)]))
    if "id" in info:
        result["settings"] = generation_settings(info)
        result["autoPublish"] = auto_publish(info)
        result["published"] = (ROOT / info["id"] / "icloud.json").is_file()
    return result


def store(info):
    folder = ROOT / info["id"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = folder / "next.json"
    tmp.write_text(json.dumps(info, ensure_ascii=False))
    tmp.replace(folder / "book.json")


def create(info, auto=False):
    if type(auto) is not bool:
        raise ValueError("自动发布选项无效")
    key = secrets.token_hex(10)
    info.update(
        id=key,
        done=0,
        file=time.strftime("Voice-%Y%m%d-%H%M%S-") + key[:6] + "." + info["fmt"],
    )
    if auto:
        folder = ROOT / key
        folder.mkdir(mode=0o700, parents=True)
        (folder / "publish-on-complete.json").write_text(
            json.dumps(dict(id=key, file=info["file"], target="icloud"))
        )
    store(info)
    return info


def read(key):
    if (
        not re.fullmatch("[0-9a-f]{20}", key)
        or not (ROOT / key / "book.json").is_file()
    ):
        raise ValueError("有声书任务不存在")
    return json.loads((ROOT / key / "book.json").read_text())


def listing():
    return [
        summary(read(f.parent.name))
        for f in sorted(
            ROOT.glob("*/book.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )
    ]


def generate(info, render, stop, progress):
    folder = ROOT / info["id"]
    for i in range(info["done"], info["total"]):
        if stop.is_set():
            return False
        if shutil.disk_usage(folder).free < 512 * 1024**2:
            raise ValueError("磁盘空间不足，已保留完成的批次")
        row = dict(info["row"], text=info["parts"][i])
        cfg = dict(
            mode="solo",
            lines=[row],
            pause=300,
            temp=0.72,
            norm=True,
            fmt="wav",
            file=str(
                (folder / f"{i}.wav").resolve().relative_to(Path("outputs").resolve())
            ),
        )
        validate(cfg)
        if row.get("_references") != info["row"].get("_references"):
            raise ValueError("参考库已变化，请按当前设置新建任务")
        prefix = f"有声书 {i + 1}/{info['total']} · "
        progress(prefix + "准备朗读")
        render(cfg, lambda message: progress(prefix + message))
        info["done"] = i + 1
        store(info)
    progress("正在合并整本音频")
    manifest = folder / "list.txt"
    manifest.write_text("".join(f"file {i}.wav\n" for i in range(info["total"])))
    tmp = folder / ("book." + info["fmt"])
    total_bytes = sum(
        (folder / f"{i}.wav").stat().st_size for i in range(info["total"])
    )
    needed = total_bytes if info["fmt"] == "wav" else total_bytes // 3
    if shutil.disk_usage(folder).free < needed + 256 * 1024**2:
        raise ValueError("合并音频所需磁盘空间不足，已保留完成的批次")
    codec = (
        ["-c:a", "pcm_s24le", "-rf64", "auto"]
        if info["fmt"] == "wav"
        else ["-c:a", "libmp3lame", "-b:a", "160k"]
    )
    subprocess.run(
        SANDBOX
        + [
            "ffmpeg",
            "-y",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(manifest),
            *codec,
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(Path("outputs") / info["file"])
    info.update(complete=True, parts=[], preview="")
    store(info)
    for i in range(info["total"]):
        (folder / f"{i}.wav").unlink(missing_ok=True)
    return True
