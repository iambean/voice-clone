"""IndexTTS-2 subprocess. The parent synthesis sandbox also covers this process."""

import gc, hashlib, json, os, sys, tempfile, warnings
from pathlib import Path
from references import ROOT, RUNTIME, BANK, INDEX_MODEL

os.environ.update(
    HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
)
sys.path[:0] = [str(RUNTIME), str(RUNTIME / "engine")]
import mlx.core as mx
import numpy as np
import soundfile as sf
import torch
from ref_v2 import IndexTTSv2
from segment_retry import generate_segment

CACHE = ROOT / ".index-cache"
# Approximate the existing style vocabulary with the eight IndexTTS emotions.
PRESETS = {
    "自然": None,
    "愉快": {"happy": 1},
    "温柔": {"calm": 0.7, "happy": 0.3},
    "平静": {"calm": 1},
    "严肃": {"calm": 0.7, "angry": 0.3},
    "低落": {"melancholic": 1},
    "疑问": {"surprised": 0.6, "calm": 0.4},
    "自嘲": {"happy": 0.4, "melancholic": 0.6},
    "愤怒": {"angry": 1},
    "兴奋": {"happy": 0.7, "surprised": 0.3},
    "激昂": {"angry": 0.5, "happy": 0.35, "surprised": 0.15},
    "冷漠": {"calm": 0.65, "disgusted": 0.35},
    "暴怒": {"angry": 1},
    "悲伤": {"sad": 1},
    "恐惧": {"afraid": 1},
    "嘲讽": {"disgusted": 0.7, "happy": 0.3},
    "震惊": {"surprised": 1},
    "无奈": {"melancholic": 0.5, "calm": 0.5},
    "低语": {"calm": 1},
    "旁白": {"calm": 0.6},
    "失望": {"sad": 0.4, "melancholic": 0.6},
    "哽咽": {"sad": 0.8, "afraid": 0.2},
    "冷笑": {"disgusted": 0.5, "happy": 0.2, "calm": 0.3},
}


def features(model, wav, speaker=False):
    digest = hashlib.sha256(wav.read_bytes()).hexdigest()
    suffix = ".npz" if speaker else ".npy"
    target = CACHE / ("v2-" + digest + suffix)
    if not target.exists():
        print("正在提取" + ("人物音色" if speaker else "情感参考"), flush=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as temp:
            path = Path(temp) / target.name
            if speaker:
                model.save_speaker(str(wav), str(path))
            else:
                emb = (
                    model._process_reference_audio(str(wav))["spk_cond_emb"]
                    .cpu()
                    .numpy()
                )
                vector = model.gpt.get_emovec(
                    mx.array(emb).transpose(0, 2, 1), mx.array([emb.shape[1]])
                )
                np.save(path, np.asarray(vector))
            path.replace(target)
    return str(target) if speaker else mx.array(np.load(target, allow_pickle=False))


def main():
    data = json.load(sys.stdin)
    jobs = data["jobs"]
    CACHE.mkdir(mode=0o700, exist_ok=True)
    torch.set_num_threads(4)
    warnings.filterwarnings("error", message=".*reached max_mel_tokens.*")
    print("正在加载 IndexTTS-2", flush=True)
    model = IndexTTSv2(
        str(INDEX_MODEL), device="cpu", cache_limit_gb=0.25, memory_limit_gb=8
    )
    emotions = {
        key: features(model, BANK / key / "ref.wav")
        for key in sorted({j["ref"] for j in jobs if j["ref"]})
    }
    speakers = {
        key: features(model, Path(key) / "ref.wav", True)
        for key in sorted({j["path"] for j in jobs})
    }
    model.semantic_model = model.semantic_codec = model.campplus = None
    gc.collect()
    mx.clear_cache()
    for n, j in enumerate(jobs, 1):
        model.reference_emotion = emotions.get(j["ref"])
        preset = None if j["ref"] or not j["strength"] else PRESETS[j["style"]]
        label = j["source"] if j["ref"] else ("模型预设" if preset else "原声")
        progress = f"正在合成 IndexTTS-2 {n}/{len(jobs)} · {label} · {j['style']} {j['strength']}%"
        print(progress, flush=True)

        def one(piece, dest, attempt):
            x = model.generate(
                text=piece,
                reference_audio=speakers[j["path"]],
                emotion=preset,
                emo_alpha=j["strength"] / 100,
                seed=42 + attempt,
                temperature=data["temperature"],
                max_mel_tokens=550,
            )
            x = np.asarray(x, dtype="f").flatten()
            if np.std(x) < 0.0001:
                raise ValueError("IndexTTS-2 输出异常，请检查参考录音")
            sf.write(dest, x, 22050, subtype="FLOAT")

        generate_segment(j["file"], j["text"], "index", one, progress)


if __name__ == "__main__":
    try:
        main()
    except RuntimeWarning:
        print("错误 IndexTTS-2 单段过长，请增加换行", flush=True)
        sys.exit(1)
    except ValueError as exc:
        print("错误 IndexTTS-2 合成失败：" + str(exc)[:140], flush=True)
        sys.exit(1)
