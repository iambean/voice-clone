"""Fish S2 Pro inference in the sandboxed local synthesis process."""

import subprocess
from dataclasses import replace
from segment_retry import generate_segment
import numpy as np
import soundfile as sf
from models import FISH

TAGS = {
    "愤怒": "angry",
    "兴奋": "excited",
    "激昂": "passionate and inspiring speech",
    "冷漠": "cold and indifferent tone",
    "温柔": "gentle",
    "平静": "calm",
    "严肃": "serious",
    "愉快": "happy",
    "低落": "depressed",
    "疑问": "questioning",
    "自嘲": "self-deprecating",
    "暴怒": "furious shouting",
    "悲伤": "sad",
    "恐惧": "frightened",
    "嘲讽": "sarcastic",
    "震惊": "shocked",
    "无奈": "resigned",
    "低语": "whisper",
    "旁白": "narration",
    "失望": "disappointed",
    "哽咽": "choked with emotion",
    "冷笑": "sneering",
}


def prompt_text(chunk):
    tag = TAGS.get(chunk.style)
    if not tag or not chunk.strength:
        return "<|speaker:0|>" + chunk.text
    level = (
        "slightly " if chunk.strength <= 35 else "very " if chunk.strength >= 75 else ""
    )
    return f"<|speaker:0|>[{level}{tag}]" + chunk.text


def render_fish(jobs, book, temp):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model

    print("正在加载 Fish Audio S2 Pro", flush=True)
    mx.set_cache_limit(256 * 1024**2)
    mx.set_memory_limit(11 * 1024**3)
    model = load_model(str(FISH))
    cache = {}
    for i, (key, chunk, file) in enumerate(jobs, 1):
        if key not in cache:
            ref = book[key]["path"]
            data = subprocess.check_output(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-i",
                    str(ref / "ref.wav"),
                    "-ar",
                    str(model.sample_rate),
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "-",
                ]
            )
            cache[key] = model.prepare_reference_prompt(
                mx.array(np.frombuffer(data, dtype=np.float32)),
                (ref / "ref.txt").read_text().strip(),
            )
            mx.eval(*cache[key][1])
        progress = f"正在合成 Fish {i}/{len(jobs)} · {chunk.style}"
        print(progress, flush=True)

        def one(piece, dest, attempt):
            mx.random.seed(1123 + attempt)
            out = next(
                model.generate(
                    text=prompt_text(replace(chunk, text=piece)),
                    reference_prompt=cache[key],
                    temperature=temp,
                    top_p=0.7,
                    top_k=30,
                    max_tokens=260,
                    verbose=False,
                )
            )
            sf.write(
                dest,
                np.asarray(out.audio, dtype="f").flatten(),
                out.sample_rate,
                subtype="FLOAT",
            )

        generate_segment(file, chunk.text, "fish", one, progress)
    cache.clear()
    del model
    mx.clear_cache()
