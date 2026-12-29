#!/bin/zsh
set -eu
umask 077
cd "${0:A:h:h}"
if [[ ! -x .venv/bin/python ]]; then
  echo "请先双击 Start.command 完成首次安装，再关闭终端中的工作台。"
  exit 1
fi
exec .venv/bin/python Desktop/manage.py install
