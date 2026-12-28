#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
export PATH="$PWD/.tools:/opt/homebrew/bin:/usr/local/bin:$PATH"
[[ -x .venv/bin/python ]] || { echo "请先运行 ./install.sh"; exit 1; }
exec ./.venv/bin/python -u server.py "$@"
