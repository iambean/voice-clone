"""Download only the pinned IndexTTS-2 assets. Verified files survive restarts."""

import hashlib
import json
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

MANIFEST = Path(__file__).with_name("index-assets.json")
CHUNK = 8 * 1024**2


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def fetch(url, dest, start, end):
    expected = end - start
    if dest.exists() and dest.stat().st_size == expected:
        return
    tmp = dest.with_suffix(".tmp")
    for attempt in range(6):
        r = subprocess.run(
            [
                "curl",
                "-q",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "-fsSL",
                "--connect-timeout",
                "15",
                "--max-time",
                "150",
                "--range",
                f"{start}-{end - 1}",
                "--max-filesize",
                str(expected),
                "-o",
                str(tmp),
                url,
            ]
        )
        if r.returncode == 0 and tmp.is_file() and tmp.stat().st_size == expected:
            tmp.replace(dest)
            return
        tmp.unlink(missing_ok=True)
        time.sleep(2**attempt)
    raise RuntimeError(f"下载失败，重新运行安装即可续传：{url} ({start}-{end - 1})")


def install_asset(item, root, workers=12):
    path = root / item["target"]
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError(f"请检查模型目录中的链接：{path}")
    size = item["size"]
    sha = item["sha256"]
    if path.is_file():
        if path.stat().st_size == size and digest(path) == sha:
            print("已校验", item["target"], flush=True)
            return
        raise ValueError(
            f"现有文件与固定版本不同，未覆盖：{path}。请指定独立的 VOICE_MODELS 目录。"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = root / ".index-parts" / sha
    parts.mkdir(parents=True, exist_ok=True)
    url = "https://huggingface.co/{repo}/resolve/{revision}/{file}".format(**item)
    chunks = [(parts / str(i), i, min(i + CHUNK, size)) for i in range(0, size, CHUNK)]
    print("下载", item["target"], f"{size / 1e6:.1f} MB", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(fetch, url, *c) for c in chunks]
        try:
            for n, job in enumerate(as_completed(jobs), 1):
                job.result()
                if n % 20 == 0 or n == len(jobs):
                    print(f"  {n}/{len(jobs)}", flush=True)
        except BaseException:
            for job in jobs:
                job.cancel()
            raise
    tmp = parts / "combined"
    with tmp.open("wb") as out:
        for part, *_ in chunks:
            with part.open("rb") as inp:
                shutil.copyfileobj(inp, out)
    if digest(tmp) != sha:
        shutil.rmtree(parts)
        raise ValueError("校验失败，已清理本次分片，请重试：" + item["target"])
    tmp.replace(path)
    shutil.rmtree(parts)


def download(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    items = json.loads(MANIFEST.read_text())
    for item in sorted(items, key=lambda x: x["size"]):
        install_asset(item, root)
