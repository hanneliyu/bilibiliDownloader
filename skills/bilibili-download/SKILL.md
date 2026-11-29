---
name: bilibili-download
description: 批量下载 B 站（bilibili）视频到本地文件夹——支持多P视频、合集、单个视频，可选集数范围，按每集标题命名。当用户给出 bilibili.com / b23.tv 链接、BV 号或分享文字，并想把视频保存/下载/备份到本地时使用。
---

# B站批量下载

本技能调用本插件自带的 Python 工具 `bili_dl`（基于 yt-dlp），把 B 站视频下载到用户指定的本地文件夹。

## 1. 准备环境（每台电脑只需一次）

插件目录是 `${CLAUDE_PLUGIN_ROOT}`。检查 `${CLAUDE_PLUGIN_ROOT}/.venv` 是否存在；不存在则创建并安装依赖：

- Windows：
  ```
  python -m venv "${CLAUDE_PLUGIN_ROOT}/.venv"
  "${CLAUDE_PLUGIN_ROOT}/.venv/Scripts/python" -m pip install -q -r "${CLAUDE_PLUGIN_ROOT}/requirements.txt"
  ```
- macOS / Linux：把 `.venv/Scripts/python` 换成 `.venv/bin/python`。

下文中的 `PY` 指上面的 venv Python。所有命令都要在 `${CLAUDE_PLUGIN_ROOT}` 目录下运行（`python -m bili_dl` 需要能找到 `bili_dl` 包），可用 `cd "${CLAUDE_PLUGIN_ROOT}" && PY -m bili_dl ...`。

## 2. 列出集数

```
PY -m bili_dl "<链接或BV号>" --list
```

输出每集的序号和标题。把总集数告诉用户；如果用户还没说要哪几集、存到哪个文件夹，就问清楚（默认：全部集数，保存到用户说的文件夹）。

## 3. 下载

```
PY -m bili_dl "<链接>" -o "<保存文件夹>" -p 6-33 -q 1080
```

- `-p`：集数，如 `6-33`、`1,3,5-8`、`all`
- `-q`：最高分辨率（360/480/720/1080/2160）
- `--no-prefix`：文件名不加 `01 - ` 序号前缀（适合标题里已有编号的课程）
- `--cookies-from-browser edge|chrome|firefox`：读取用户本机浏览器里的 B 站登录状态，以获得 1080P 以上或会员画质。**只有在用户同意后**才加这个参数，因为它会读取浏览器 cookie。

下载耗时较长，在后台运行命令，结束后再汇报。已存在的同名文件会自动跳过，所以失败后重新运行同一命令即可续传剩下的。

## 4. 汇报

报告完成 / 跳过 / 失败的数量和保存路径。常见失败原因：

- `HTTP Error 412` 或 `567`：B 站风控或限流。等一段时间再试，或经用户同意后使用 `--cookies-from-browser`。
- 会员 / 付费内容：需要登录且账号有权限。

## 可视化界面

用户想要自己点选时，运行 `PY -m bili_dl`（不带参数），会在 http://127.0.0.1:8765 打开本地网页：粘贴链接 → 勾选集数 → 选择文件夹 → 下载。

## 版权

仅用于个人学习备份。不要帮助用户下载后再上传、转载或商用他人作品。
