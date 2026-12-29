from pathlib import Path
from studio_config import CODE, DATA
from segment_retry import generate_segment, checkpoints, valid
import json, sys, subprocess, tempfile, os
from voice import gen, load
import soundfile as sf
import numpy as np

from emotion import compile_script
from library import library, BUILTINS, CUSTOM
import gc
import references, clips


def render_index(jobs, temp):
    # The caller is inside the network-denied sandbox; it propagates to this child.
    cmd = [str(references.PYTHON), "-u", str(CODE / "index_worker.py")]
    error = "IndexTTS-2 合成失败，请检查参考录音或将长句分行后重试"
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as child:
        child.stdin.write(json.dumps(dict(jobs=jobs, temperature=temp)))
        child.stdin.close()
        for message in child.stdout:
            if message.startswith("错误 "):
                error = message[3:].strip()
            elif message.startswith("正在"):
                print(message.strip(), flush=True)
        if child.wait():
            raise ValueError(error)


SR = 24000


def render(rows, tmp, temp, plans):
    book = library()
    work = []
    index_jobs = []
    fish_jobs = []
    records = references.catalog()
    for n, (chunks, _) in enumerate(plans):
        row = rows[n]
        if row.get("_reuse"):
            continue
        for i, chunk in enumerate(chunks):
            file = str(tmp / f"{n}-{i}.wav")
            if Path(file).is_file():
                continue  # Restored by checkpoints.
            if row.get("model") == "fish":
                fish_jobs.append((row["voice"], chunk, file))
            elif row.get("model") == "index":
                index_jobs.append(
                    dict(
                        path=str(book[row["voice"]]["path"]),
                        file=file,
                        text=chunk.text,
                        ref=references.resolve(row, chunk, records),
                        source=row["source"],
                        style=chunk.style,
                        strength=chunk.strength,
                    )
                )
            else:
                work.append((row["voice"], chunk, file, chunk.text))
    if index_jobs:
        render_index(index_jobs, temp)
    if fish_jobs:
        from fish_voice import render_fish

        render_fish(fish_jobs, book, temp)
        gc.collect()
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
            key, chunk, file, text = jobs.pop(0)
            progress = f"正在合成第 {done + 1} / {len(work)} 段"
            print(progress, flush=True)
            if builtin:

                def custom(piece, dest, attempt):
                    out = next(
                        model.generate(
                            text=piece,
                            voice=key,
                            lang_code="chinese",
                            instruct=chunk.direction(),
                            temperature=temp,
                            max_tokens=155,
                        )
                    )
                    sf.write(
                        dest,
                        np.asarray(out.audio).flatten(),
                        out.sample_rate,
                        subtype="PCM_24",
                    )

                generate_segment(file, text, "custom", custom, progress)
                done += 1
            else:
                batch = [(file, text)]
                while jobs and jobs[0][0] == key and len(batch) < 4:
                    batch.append(jobs.pop(0)[2:])
                ref = book[key]["path"]
                seed = 1123 + done
                initial = [(str(Path(f).with_suffix(".part.wav")), t) for f, t in batch]
                try:
                    gen(model, initial, seed=seed, temp=temp, ref=ref)
                except TimeoutError:
                    # Some sequences may already have completed before the batch timed out.
                    pass
                failed = None
                for offset, (dest, content) in enumerate(batch):

                    def one(piece, output, attempt):
                        gen(
                            model,
                            [(output, piece)],
                            seed=seed + offset + attempt,
                            temp=temp,
                            ref=ref,
                        )

                    try:
                        generate_segment(
                            dest,
                            content,
                            "base",
                            one,
                            f"正在合成第 {done + offset + 1} / {len(work)} 段",
                            initial=True,
                        )
                    except ValueError as exc:
                        # Validate the remaining siblings before saving the checkpoint.
                        if failed is None:
                            failed = exc
                if failed is not None:
                    raise failed
                done += len(batch)
        del model
        import mlx.core as mx

        gc.collect()
        mx.clear_cache()


def adjust(x, r, chunk):
    speed, pitch, _ = (
        (1, 0, 1)
        if r["voice"] in BUILTINS or r.get("model") in ("index", "fish")
        else chunk.effects()
    )
    rate = 2 ** ((pitch + r["pitch"]) / 12)
    tempo = speed * r["speed"] / rate
    sr = {"fish": 44100, "index": 22050}.get(r.get("model"), SR)
    if sr == SR and rate == tempo == 1:
        return x
    filters = f"asetrate={round(sr * rate)},aresample={SR}"
    if tempo != 1:
        filters += f",atempo={tempo**0.5},atempo={tempo**0.5}"
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "f32le",
        "-ar",
        str(sr),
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
    return np.frombuffer(subprocess.check_output(cmd, input=x.tobytes()), dtype="f")


def process(r, n, tmp, plan):
    chunks, tail = plan
    parts = []
    for i, chunk in enumerate(chunks):
        x, sr = sf.read(tmp / f"{n}-{i}.wav", dtype="float32")
        index = r.get("model") == "index"
        fish = r.get("model") == "fish"
        # Raw leaves were checked before joining. A repaired span may be longer.
        if sr != (44100 if fish else 22050 if index else SR) or not valid(x):
            raise ValueError("生成结果无效，请调整台词后重试")
        if chunk.before:
            parts.append(np.zeros(chunk.before * 24, dtype="f"))
        parts.append(adjust(x, r, chunk))
    if tail:
        parts.append(np.zeros(tail * 24, dtype="f"))
    return np.concatenate(parts)


def take_audio(row, n, tmp, plan):
    if row.get("_reuse"):
        x, sr = sf.read(clips.ROOT / (row["_take"] + ".caf"), dtype="float32")
        if sr != SR or x.ndim != 1:
            raise ValueError("已选录音无效，请重新生成本句")
        return x
    x = process(row, n, tmp, plan)
    if "_take" in row:
        # Preserve the unpanned signal for the final mix.
        dest = tmp / (row["_take"] + ".caf")
        sf.write(dest, x, SR, subtype="FLOAT")
        dest.replace(clips.ROOT / dest.name)
    return x


def main():
    os.chdir(DATA)
    c = json.load(sys.stdin)
    rows = c["lines"]
    with tempfile.TemporaryDirectory(dir="outputs") as tmp:
        tmp = Path(tmp)
        plans = list(compile_script(c, BUILTINS))
        with checkpoints(rows, plans, tmp, c["temp"], library(), references.BANK):
            render(rows, tmp, c["temp"], plans)
            export(c, rows, tmp, plans)


def export(c, rows, tmp, plans):
    print("正在混音并导出", flush=True)
    end = 0
    tracks = []
    for n, r in enumerate(rows):
        x = take_audio(r, n, tmp, plans[n])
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
        if "_take" in r and not r["_reuse"]:
            preview = x * vol
            if r["pan"]:
                preview = np.column_stack(
                    (
                        preview * np.sqrt(1 - max(0, pan)),
                        preview * np.sqrt(1 + min(0, pan)),
                    )
                )
            dest = tmp / (r["_take"] + ".wav")
            sf.write(
                dest,
                preview / max(1, float(np.max(np.abs(preview))) / 0.94),
                SR,
                subtype="PCM_24",
            )
            dest.replace(clips.ROOT / dest.name)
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
