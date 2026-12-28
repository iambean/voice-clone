"""Local model paths. Downloads run in a separate installer only after explicit selection."""

import os
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = Path.home() / "Models/TTS"
MODELS = Path(os.getenv("VOICE_MODELS", SHARED)).expanduser().resolve()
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


ASSETS = json.loads((ROOT / "qwen-assets.json").read_text())


def ready(directory):
    key = next((k for k, (name, _) in SOURCES.items() if name == directory.name), None)
    if not key:
        return False
    try:
        return all(
            (directory / a["file"]).stat().st_size == a["size"] for a in ASSETS[key]
        )
    except OSError:
        return False


FISH = MODELS / "Fish-S2-Pro-8bit"
FISH_ASSETS = json.loads((ROOT / "fish-assets.json").read_text())


def fish_ready():
    try:
        return all(
            (FISH / a["target"]).stat().st_size == a["size"] for a in FISH_ASSETS
        )
    except OSError:
        return False
