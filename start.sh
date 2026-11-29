#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python) || { echo "未找到 Python 3，请先安装"; exit 1; }
if [ ! -x .venv/bin/python ]; then
  echo "首次运行，正在安装依赖……"
  "$PY" -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements.txt
fi
exec .venv/bin/python -m bili_dl "$@"
