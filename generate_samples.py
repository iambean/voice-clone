"""Create optional system voice previews on this computer only."""

import os
import sys
import subprocess
from pathlib import Path
from library import BUILTINS, SANDBOX
from models import CUSTOM


def generate():
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    import mlx.core as mx
    import numpy as np
    import soundfile as sf
    from mlx_audio.tts.utils import load_model

    model = load_model(str(CUSTOM))
    for key in BUILTINS:
        path = Path("voice-samples") / (key + ".wav")
        if path.exists():
            continue
        mx.random.seed(42)
        result = next(
            model.generate(
                text="窗外的雨停了，我们出去走走吧。",
                voice=key,
                lang_code="chinese",
                temperature=0.72,
                max_tokens=155,
            )
        )
        x = np.asarray(result.audio, dtype="f").flatten()
        if not np.isfinite(x).all() or np.std(x) < 0.001:
            raise ValueError(key)
        x *= 0.1 / np.sqrt(np.mean(x * x))
        tmp = path.with_suffix(".part.wav")
        sf.write(tmp, x / max(1, max(abs(x)) / 0.94), result.sample_rate)
        tmp.replace(path)
        print(key, flush=True)


if __name__ == "__main__":
    from studio_config import DATA

    os.chdir(DATA)
    os.umask(0o077)
    if not BUILTINS:
        raise SystemExit("请先下载 CustomVoice 模型")
    Path("voice-samples").mkdir(exist_ok=True)
    if "--worker" in sys.argv:
        generate()
    else:
        subprocess.run(SANDBOX + [sys.executable, __file__, "--worker"], check=True)
