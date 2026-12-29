"""Local reference recordings, independent of voice profiles and generated files."""

from pathlib import Path
import json, re, secrets, tempfile
from emotion import STYLES
from models import MODELS

from studio_config import DATA as ROOT

BANK = ROOT / "emotion-library"
RUNTIME = ROOT / ".index-runtime"

INDEX_MODEL = MODELS / "IndexTTS-2"
PYTHON = RUNTIME / "env/bin/python"


def available():
    return all(
        path.is_file() and path.stat().st_size > 0
        for path in (
            PYTHON,
            RUNTIME / "installed-v1",
            RUNTIME / "ref_v2.py",
            RUNTIME / "engine/mlx_indextts/generate_v2.py",
            *(
                INDEX_MODEL / name
                for name in (
                    "hf_cache/facebook/w2v-bert-2.0/config.json",
                    "hf_cache/facebook/w2v-bert-2.0/preprocessor_config.json",
                    "config.yaml",
                    "tokenizer.model",
                    "feat1.pt",
                    "feat2.pt",
                    "gpt.safetensors",
                    "s2mel.safetensors",
                    "bigvgan.safetensors",
                    "vq2emb.safetensors",
                    "hf_cache/facebook/w2v-bert-2.0/model.safetensors",
                    "hf_cache/amphion/MaskGCT/semantic_codec/model.safetensors",
                    "hf_cache/funasr/campplus/campplus_cn_common.bin",
                    "wav2vec2bert_stats.pt",
                )
            ),
        )
    )


def catalog():
    records = {}
    BANK.mkdir(exist_ok=True, mode=0o700)
    for p in sorted(
        BANK.iterdir(), key=lambda d: (not d.name.startswith("vivian-"), d.name)
    ):
        if not re.fullmatch(r"vivian-[1-5]|r-[0-9a-f]{16}", p.name) or p.is_symlink():
            continue
        if any(
            not f.is_file() or f.is_symlink() for f in (p / "meta.json", p / "ref.wav")
        ):
            continue
        try:
            meta = json.loads((p / "meta.json").read_text())
            if meta["style"] in STYLES and isinstance(meta["source"], str):
                records[p.name] = dict(
                    id=p.name,
                    source=meta["source"],
                    style=meta["style"],
                    builtin=p.name.startswith("vivian-"),
                )
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return records


def add_reference(data, decode):
    source, style = data["source"].strip(), data["style"]
    if not 1 <= len(source) <= 40 or not source.isprintable() or style not in STYLES:
        raise ValueError("请输入 1–40 字的来源名称并选择情绪")
    if source.casefold() == "vivian":
        source = "Vivian"
    for entry in catalog().values():
        if entry["source"].casefold() == source.casefold():
            source = entry["source"]
            if entry["style"] == style:
                raise ValueError("此来源已有该情绪，请换一个来源名或先移除旧参考")
    key = "r-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory(dir=BANK) as tmp:
        p = Path(tmp)
        decode(p, data["data"])
        (p / "meta.json").write_text(
            json.dumps(dict(source=source, style=style), ensure_ascii=False)
        )
        p.rename(BANK / key)
    return key


def remove_reference(key):
    entry = catalog().get(key)
    if not entry or entry["builtin"]:
        raise ValueError("只能移除自行导入的情感参考")
    # Keep the recording recoverable without exposing it through the API.
    (BANK / key).rename(BANK / (".removed-" + key))


def resolve(row, chunk, records):
    if not chunk.strength or not row["source"]:
        return None
    if "_references" in row:
        return row["_references"].get(chunk.style)
    for item in records.values():
        if (item["source"], item["style"]) == (row["source"], chunk.style):
            return item["id"]
    return None
