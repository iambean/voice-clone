"""Local model paths. Never download anything from the UI process."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = Path.home() / "Models/Voice"
DEFAULT = SHARED if SHARED.is_dir() else ROOT / "models"
MODELS = Path(os.getenv("VOICE_MODELS", DEFAULT)).expanduser().resolve()
SOURCES = {
    "base": (
        "Qwen3-TTS-12Hz-1.7B-Base-8bit",
        "e7dd0585652209fa0d7783659aad4e8a324de11c",
    ),
    "custom": (
        "Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16",
        "52f4770fd9726457eae3d3b6aa92047a25a10776",
    ),
}
BASE = MODELS / SOURCES["base"][0]
CUSTOM = MODELS / SOURCES["custom"][0]


def ready(directory):
    return all(
        (directory / file).is_file() and (directory / file).stat().st_size > 0
        for file in (
            "config.json",
            "model.safetensors",
            "speech_tokenizer/config.json",
            "speech_tokenizer/model.safetensors",
            "tokenizer_config.json",
            "vocab.json",
            "merges.txt",
        )
    )
