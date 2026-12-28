#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ "$(uname -s)-$(uname -m)" != Darwin-arm64 ]]; then
  echo '请在 Apple Silicon Mac 的原生终端中运行。' >&2
  exit 1
fi
for tool in uv ffmpeg sandbox-exec; do
  command -v "$tool" >/dev/null || { echo "缺少 $tool，请参考 README 安装。" >&2; exit 1; }
done
[[ -x .venv/bin/python ]] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
mkdir -p models profiles outputs emotion-library
if command -v swiftc >/dev/null && ! swiftc CloudStatus.swift -o cloud-status; then
  echo 'iCloud 状态工具未编译，仍可在本机合成。'
fi
if [[ "${1:-}" != index ]]; then
  echo '工作台已安装。可启动网页安装 IndexTTS-2，或运行 .venv/bin/python download_models.py base'
fi
