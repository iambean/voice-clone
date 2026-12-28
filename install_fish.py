"""Fetch only pinned MLX weights. No access to reference recordings."""

import os
from models import FISH, FISH_ASSETS
from index_download import install_asset

if __name__ == "__main__":
    os.umask(0o077)
    FISH.mkdir(exist_ok=True, parents=True)
    done = 0
    total = sum(a["size"] for a in FISH_ASSETS)
    for a in sorted(FISH_ASSETS, key=lambda f: f["size"]):
        print("ASSET", done, a["size"], total, a["target"], flush=True)
        install_asset(a, FISH)
        done += a["size"]
