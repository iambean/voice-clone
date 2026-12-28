"""Bounded retries at the raw audio layer, before timing, effects or mixing."""

import hashlib
import json
import re
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import soundfile as sf

LIMITS = {
    "base": (24000, 10.2),
    "custom": (24000, 12.35),
    "index": (22050, 11.1),
    "fish": (44100, 12.1),
}
DEPTH = 3
CACHE = Path("outputs/.retry")
TTL = 86400


def split_text(text):
    """Prefer central punctuation, then word boundaries. Both halves must speak."""
    choices = []
    for i in range(1, len(text)):
        a, b = text[:i], text[i:]
        if not re.search(r"\w", a) or not re.search(r"\w", b):
            continue
        if b[0] in "，。！？；：、…,.!?;:）】”’":
            continue
        score = abs(2 * i - len(text))
        if a[-1] in "，。！？；：、…,.!?;:" or a[-1].isspace():
            score -= len(text) * 0.6
        elif a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum():
            score += len(text)
        choices.append((score, i))
    if choices:
        i = min(choices)[1]
        return text[:i], text[i:]


def valid(x):
    return (
        x.ndim == 1
        and len(x) >= 300
        and np.isfinite(x).all()
        and np.max(np.abs(x)) >= 0.001
    )


def generate_segment(file, text, engine, generate, progress, *, initial=False):
    """generate(text, wav_path, attempt) uses the already loaded model and voice."""
    target = Path(file)
    rate, limit = LIMITS[engine]
    raw = target.with_suffix(".part.wav")
    attempt = int(initial)

    def run(piece, depth, existing=False):
        nonlocal attempt
        reason = "超时"
        try:
            if not existing:
                raw.unlink(missing_ok=True)
                generate(piece.strip(), str(raw), attempt)
                attempt += 1
            if raw.is_file():
                x, sr = sf.read(raw, dtype="float32")
                if sr != rate:
                    raise ValueError("生成音频采样率异常")
                if not valid(x):
                    reason = "音频无效"
                elif len(x) < limit * rate:
                    return [x]
            else:
                reason = "未返回音频"
        except (TimeoutError, RuntimeWarning) as exc:
            if isinstance(exc, RuntimeWarning) and "reached max_mel_tokens" not in str(
                exc
            ):
                raise
            attempt += 1
        pieces = split_text(piece) if depth < DEPTH else None
        if pieces:
            print(
                f"{progress} · 单段{reason}，自动拆分重试（第 {depth + 1} 层）",
                flush=True,
            )
            return run(pieces[0], depth + 1) + run(pieces[1], depth + 1)
        if depth <= DEPTH:
            print(f"{progress} · 片段{reason}，单独重试", flush=True)
            return run(piece, DEPTH + 1)
        n, i = map(int, target.stem.split("-"))
        raise ValueError(
            f"第 {n + 1} 条台词第 {i + 1} 段{reason}，自动重试未成功。请修改这一段后重试。"
        )

    parts = run(text, 0, initial)
    if len(parts) > 1:
        # Never feed an overlong parent into the mix. Only join validated leaves.
        sf.write(raw, np.concatenate(parts), rate, subtype="FLOAT")
    raw.replace(target)


@contextmanager
def checkpoints(rows, plans, tmp, temperature, book, bank, root=None):
    """Keep only validated, unmixed fragments of failed jobs. No text in filenames."""
    root = CACHE if root is None else root
    if root.is_symlink():
        raise ValueError("请检查重试目录，不能使用符号链接")
    now = time.time()
    keys = {}
    seen = Counter()
    restored = 0

    def stamp(path):
        if not path or not path.is_file():
            return None
        stat = path.stat()
        return (stat.st_mtime_ns, stat.st_size, stat.st_ino)

    for saved in root.glob("*.wav"):
        if not re.fullmatch(r"[0-9a-f]{64}-[0-9]+[.]wav", saved.name):
            continue
        if saved.is_symlink() or now - saved.stat().st_mtime > TTL:
            saved.unlink(missing_ok=True)
    for n, (chunks, _) in enumerate(plans):
        row = rows[n]
        if row.get("_reuse"):
            continue
        voice = row["voice"]
        path = book[voice]["path"]
        for i, c in enumerate(chunks):
            ref = (
                (row.get("_references") or {}).get(c.style)
                if row.get("model") == "index"
                else None
            )
            identity = [
                voice,
                row.get("model"),
                temperature,
                c.text,
                c.style,
                c.strength,
                row.get("source"),
                ref,
                stamp(bank / ref / "ref.wav") if ref else None,
                stamp(path / "ref.wav") if path else None,
                stamp(path / "ref.txt") if path else None,
            ]
            h = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
            seen[h] += 1
            src = tmp / f"{n}-{i}.wav"
            saved = root / f"{h}-{seen[h]}.wav"
            keys[src] = saved
            if saved.is_file() and not saved.is_symlink():
                try:
                    x, sr = sf.read(saved, dtype="float32")
                except (sf.LibsndfileError, OSError):
                    continue
                expected = LIMITS.get(row.get("model"), LIMITS["base"])[0]
                if sr == expected and valid(x):
                    src.hardlink_to(saved)
                    restored += 1
    if restored:
        print(f"正在续做，已复用 {restored} 个成功片段", flush=True)
    try:
        yield
    except Exception as exc:
        done = [(f, s) for f, s in keys.items() if f.is_file()]
        if done:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            for f, s in done:
                if not s.exists() or not f.samefile(s):
                    f.replace(s)
            if isinstance(exc, ValueError):
                raise ValueError(
                    f"{exc} 已保留 {len(done)} 个成功片段，24 小时内重试可复用。"
                ) from exc
        raise
    else:
        for saved in keys.values():
            saved.unlink(missing_ok=True)
