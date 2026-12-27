"""Local, immutable line takes. Timing and output format can change without re-rendering."""

import hashlib
import json
import re
import secrets
from pathlib import Path

ROOT = Path("outputs/.clips")
ID = r"[a-f0-9]{32}-[a-f0-9]{16}"
KEYS = (
    "voice",
    "model",
    "source",
    "text",
    "style",
    "strength",
    "speed",
    "pitch",
    "gain",
    "pan",
    "_references",
)


def assign(config):
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    for row in config["lines"]:
        settings = {k: row.get(k) for k in KEYS}
        settings.update({k: config[k] for k in ("temp", "pause", "norm")})
        signature = hashlib.sha256(
            json.dumps(settings, sort_keys=True).encode()
        ).hexdigest()[:32]
        requested = row.pop("take", None)
        if (
            isinstance(requested, str)
            and re.fullmatch(ID, requested)
            and requested.startswith(signature + "-")
            and valid(requested)
        ):
            row["_reuse"] = True
            row["_take"] = requested
        else:
            row["_reuse"] = False
            row["_take"] = signature + "-" + secrets.token_hex(8)


def valid(key):
    return all(
        f.is_file() and not f.is_symlink()
        for f in (ROOT / (key + ".wav"), ROOT / (key + ".caf"))
    )
