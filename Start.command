#!/bin/zsh
# Double-click entry point, local dependencies only.
set -eu
cd "${0:A:h}"
umask 077
export PATH="$PWD/.tools:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export UV_HTTP_TIMEOUT=180
[[ "$(uname -s)-$(uname -m)" == Darwin-arm64 ]] || { echo '需要 Apple Silicon Mac'; exit 1; }
mkdir -p .tools
if ! command -v uv >/dev/null; then
  echo '正在准备本地安装工具 uv…'
  tmp=$(mktemp -d "$PWD/.tools/uv.XXXXXXXX")
  curl -q -fLsS --proto '=https' --proto-redir '=https' --retry 4 --connect-timeout 20 --max-time 480 \
    https://github.com/astral-sh/uv/releases/download/0.10.7/uv-aarch64-apple-darwin.tar.gz -o "$tmp/uv.tar.gz"
  actual=$(shasum -a 256 "$tmp/uv.tar.gz" | cut -d' ' -f1)
  [[ "$actual" == 1eb4dcc5e0fc8669fa0b33cf1151b64ba3b8c26b60dceff4f7a686129e2af22b ]] || { echo '安装工具校验失败'; exit 1; }
  tar -xzf "$tmp/uv.tar.gz" -C "$tmp" uv-aarch64-apple-darwin/uv
  mv "$tmp/uv-aarch64-apple-darwin/uv" .tools/uv
  unlink "$tmp/uv.tar.gz"
  rmdir "$tmp/uv-aarch64-apple-darwin" "$tmp"
  rehash
fi
if ! command -v ffmpeg >/dev/null; then
  echo '正在准备本地音频工具 FFmpeg…'
  [[ -x .venv/bin/python ]] || uv venv --python 3.12 .venv
  uv pip install --python .venv/bin/python --target .tools/media imageio-ffmpeg==0.6.0
  binaries=(.tools/media/imageio_ffmpeg/binaries/ffmpeg-*(N.))
  (( ${#binaries} == 1 )) || { echo '未找到可用的 FFmpeg'; exit 1; }
  chmod +x "$binaries[1]"
  ln -sf "${binaries[1]#.tools/}" .tools/ffmpeg
  rehash
fi
stamp=$(shasum -a 256 requirements.txt | cut -d' ' -f1)
if [[ ! -x .venv/bin/python || ! -f .tools/installed || "$(cat .tools/installed)" != "$stamp" ]]; then
  echo '正在安装工作台依赖…'
  ./install.sh auto
  echo "$stamp" > .tools/installed
fi
exec ./start.sh "$@"
