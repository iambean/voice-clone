import os
import time

from models import BASE, ready

os.environ.update(
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    HF_HUB_DISABLE_TELEMETRY="1",
    TOKENIZERS_PARALLELISM="false",
)


def load():
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model

    mx.set_cache_limit(256 * 1024 * 1024)
    mx.set_memory_limit(8 * 1024**3)
    if not ready(BASE):
        raise ValueError("请先下载 Base 模型")
    model = load_model(str(BASE))
    print("loaded", mx.default_device(), model.sample_rate, flush=True)
    return model


def gen(model, items, seed=1123, temp=0.72, *, ref):
    import mlx.core as mx
    import numpy as np
    import soundfile as sf

    mx.random.seed(seed)
    args = {
        "ref_audio": str((ref / "ref.wav").resolve()),
        "ref_text": (ref / "ref.txt").read_text().strip(),
        "lang_code": "chinese",
        "temperature": temp,
        "top_k": 40,
        "top_p": 0.9,
        "repetition_penalty": 1.07,
        "max_tokens": 128,
    }
    start = time.time()
    for j in range(0, len(items), 4):
        block = items[j : j + 4]
        texts = [x[1] for x in block]
        for out in model.batch_generate(texts=texts, **args):
            name, _txt = block[out.sequence_idx]
            audio = np.asarray(out.audio).flatten()
            sf.write(
                name,
                audio / max(1.0, np.max(np.abs(audio)) * 1.05),
                out.sample_rate,
                subtype="PCM_24",
            )
            print(
                name,
                round(len(audio) / out.sample_rate, 2),
                round(time.time() - start, 1),
                flush=True,
            )
