@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo 未找到 Python，请先安装：https://www.python.org/downloads/ （安装时勾选 Add to PATH） & pause & exit /b 1)
if not exist .venv\Scripts\python.exe (
  echo 首次运行，正在安装依赖……
  python -m venv .venv || (pause & exit /b 1)
  .venv\Scripts\python -m pip install -q --upgrade pip
  .venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
)
.venv\Scripts\python -m bili_dl %*
pause
