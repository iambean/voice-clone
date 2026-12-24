import gc
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from library import BUILTINS, CUSTOM, STYLES, library
from voice import gen, load


def split(text):
    chunks = []
    for line in text.splitlines():
        line = line.strip()
        while line:
            end = min(29, len(line))
            if end < len(line):
                stops = [
                    i + 1
                    for i, c in enumerate(line[:end])
                    if c in "，。？！；…、,.!?;： " and i >= 8
                ]
                if stops:
                    end = stops[-1]
            piece, line = line[:end].strip(), line[end:].strip()
            if re.search(r"\w", piece):
                chunks.append(piece)
    return chunks


SR = 24000


def render(rows, tmp, temp):
    book = library()
    work = []
    for n, r in enumerate(rows):
        r["chunks"] = split(r["text"])
        if not r["chunks"]:
            raise ValueError("台词没有可朗读的内容")
        for i, t in enumerate(r["chunks"]):
            work.append((r["voice"], r["style"], str(tmp / f"{n}-{i}.wav"), t))
    if len(work) > 150:
        raise ValueError("超过 150 段，请分批合成")
    done = 0
    for builtin in (False, True):
        jobs = [x for x in work if (x[0] in BUILTINS) == builtin]
        if not jobs:
            continue
        print("正在加载" + ("内置角色" if builtin else "克隆声线") + "模型", flush=True)
        if builtin:
            import mlx.core as mx
            from mlx_audio.tts.utils import load_model

            mx.set_cache_limit(256 * 1024**2)
            mx.set_memory_limit(8 * 1024**3)
            model = load_model(str(CUSTOM))
        else:
            model = load()
        while jobs:
            key, style, file, text = jobs.pop(0)
            print(f"正在合成第 {done + 1} / {len(work)} 段", flush=True)
            if builtin:
                out = next(
                    model.generate(
                        text=text,
                        voice=key,
                        lang_code="chinese",
                        instruct=STYLES[style][3] or None,
                        temperature=temp,
                        max_tokens=155,
                    )
                )
                sf.write(file, np.asarray(out.audio), out.sample_rate, subtype="PCM_24")
                del out
                done += 1
            else:
                batch = [(file, text)]
                while jobs and jobs[0][0] == key and len(batch) < 4:
                    batch.append(jobs.pop(0)[2:])
                gen(model, batch, seed=1123 + done, temp=temp, ref=book[key]["path"])
                done += len(batch)
        del model
        import mlx.core as mx

        gc.collect()
        mx.clear_cache()


def process(r, n, tmp, pause):
    speed, pitch, ratio, _ = (
        STYLES[r["style"]] if r["voice"] not in BUILTINS else STYLES["自然"]
    )
    rate = 2 ** ((pitch + r["pitch"]) / 12)
    tempo = speed * r["speed"] / rate
    parts = []
    for i in range(len(r["chunks"])):
        x, sr = sf.read(tmp / f"{n}-{i}.wav", dtype="float32")
        if sr != SR or len(x) < 300 or not np.isfinite(x).all() or max(abs(x)) < 0.001:
            raise ValueError("生成结果无效，请调整台词后重试")
        if len(x) >= (12.35 if r["voice"] in BUILTINS else 10.2) * SR:
            raise ValueError("单段超时，请增加换行后重试")
        if i:
            parts.append(
                np.zeros(
                    round(SR * pause * ratio * 0.001 * speed * r["speed"]), dtype="f"
                )
            )
        parts.append(x)
    filters = f"asetrate={round(SR * rate)},aresample={SR},atempo={tempo**0.5},atempo={tempo**0.5}"
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "f32le",
        "-ar",
        str(SR),
        "-ac",
        "1",
        "-i",
        "-",
        "-af",
        filters,
        "-f",
        "f32le",
        "-",
    ]
    return np.frombuffer(
        subprocess.check_output(cmd, input=np.concatenate(parts).tobytes()), dtype="f"
    )


def main():
    c = json.load(sys.stdin)
    rows = c["lines"]
    with tempfile.TemporaryDirectory(dir="outputs") as tmp:
        tmp = Path(tmp)
        render(rows, tmp, c["temp"])
        print("正在混音并导出", flush=True)
        end = 0
        tracks = []
        for n, r in enumerate(rows):
            x = process(r, n, tmp, c["pause"])
            start = round(SR * r["start"]) if c["mode"] == "mix" else end
            tracks.append((start, x, r))
            end = max(
                end,
                start
                + len(x)
                + (
                    round(r["gap"] * SR)
                    if c["mode"] == "dialog" and n + 1 < len(rows)
                    else 0
                ),
            )
        channels = 2 if any(r["pan"] for r in rows) or c["mode"] == "mix" else 1
        mix = np.zeros((end, channels), dtype="f")
        for start, x, r in tracks:
            pan = r["pan"] / 100
            vol = 10 ** (r["gain"] / 20)
            if c["norm"]:
                vol *= min(6, 0.1 / max(0.001, float(np.sqrt(np.mean(x * x)))))
            dest = mix[start : start + len(x)]
            dest[:, 0] += x * vol * np.sqrt(1 - max(0, pan))
            if channels == 2:
                dest[:, 1] += x * vol * np.sqrt(1 + min(0, pan))
        mix /= max(1, float(np.max(np.abs(mix))) / 0.94)
        wav = tmp / "whole.wav"
        sf.write(wav, mix, SR, subtype="PCM_24")
        target = Path("outputs") / c["file"]
        if c["fmt"] == "mp3":
            mp3 = tmp / "mix.mp3"
            subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-i",
                    str(wav),
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "160k",
                    str(mp3),
                ],
                check=True,
            )
            wav = mp3
        wav.replace(target)


if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        print("错误 " + str(e), flush=True)
        raise
