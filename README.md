# B站批量下载 · bilibili-batch-downloader

粘贴一个 B 站链接 → 勾选要下载的集数 → 选择本地文件夹 → 自动下载，并按每集标题命名。

- 支持 **多P视频**、**合集**、单个视频，也支持 BV 号、b23.tv 短链和 App 里的“分享”文字
- 可按范围选集（如 `6-33`），已下载的文件自动跳过，失败后重跑即可续传
- 自动合并音视频，**不需要另外安装 ffmpeg**
- 三种用法：**本地网页界面**、**命令行**、**Claude Code 插件**

> 下载功能由 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 实现，本项目只提供界面、选集和命名。

## 一、网页界面（推荐给普通用户）

1. 安装 [Python 3.9+](https://www.python.org/downloads/)（Windows 安装时勾选 **Add Python to PATH**）
2. 下载本仓库（Code → Download ZIP）并解压
3. 运行启动脚本：
   - Windows：双击 `start.bat`
   - macOS / Linux：终端里运行 `./start.sh`

首次运行会自动安装依赖，然后浏览器会打开 `http://127.0.0.1:8765`：

| 步骤 | 操作 |
|---|---|
| 1 | 粘贴链接，点 **解析** |
| 2 | 勾选集数，或输入 `6-33` 后点 **按范围选** |
| 3 | 点 **选择文件夹…**，选择保存位置 |
| 4 | 点 **开始下载**，可以看到每集的进度 |

网页只在你自己的电脑上运行（只监听 127.0.0.1），文件直接保存到你选的文件夹。

## 二、命令行

```bash
# 列出所有集
python -m bili_dl "https://www.bilibili.com/video/BV1xxxxxxxxx/" --list

# 下载第 6~33 集到 D:\课程，最高 1080P
python -m bili_dl "https://www.bilibili.com/video/BV1xxxxxxxxx/" -o "D:\课程" -p 6-33 -q 1080

# 标题里已经有编号时，不加 01 - 前缀
python -m bili_dl BV1xxxxxxxxx -o ./videos --no-prefix
```

| 参数 | 说明 |
|---|---|
| `-o` | 保存文件夹 |
| `-p` | 集数：`all`、`6-33`、`1,3,5-8` |
| `-q` | 最高分辨率：360 / 480 / 720 / 1080 / 2160 |
| `--cookies-from-browser edge` | 使用你本机浏览器里的 B 站登录状态（高清 / 会员画质） |
| `--no-prefix` | 文件名不加序号 |
| 不带任何参数 | 启动网页界面 |

如果用启动脚本创建的虚拟环境，把 `python` 换成 `.venv\Scripts\python`（Windows）或 `.venv/bin/python`。

## 三、Claude Code 插件

在 Claude Code 里运行：

```
/plugin marketplace add YOUR_GITHUB_NAME/bilibili-batch-downloader
/plugin install bilibili-batch-downloader@bilibili-batch-downloader
```

之后直接说：

> 把 https://www.bilibili.com/video/BV1xxxxxxxxx 的第 6 到 33 集下载到 D:\课程

Claude 会使用插件里的 `bilibili-download` 技能：列出集数、确认后下载并汇报结果。

## 画质与登录

- 不登录时，B 站一般最高只提供 **720P**
- 想要 1080P、4K 或会员画质：先在浏览器里登录 B 站，然后在网页界面的“登录状态”里选择该浏览器（命令行用 `--cookies-from-browser`）。Chrome / Edge 读取 cookie 时需要先**完全关闭浏览器**。cookie 只在本机使用。

## 常见问题

**HTTP Error 412 / 567**：B 站风控或限流，短时间内下载太多时容易出现。等一段时间再试，或使用登录状态。

**下载到一半断了**：重新开始同一个任务即可，已完成的文件会跳过。

**更新 yt-dlp**（B 站接口变化后常需要）：
```bash
.venv\Scripts\python -m pip install -U yt-dlp
```

## 项目结构

```
bili_dl/
  core.py          解析链接、列出分P/合集、调用 yt-dlp 下载
  web.py           本地网页服务（Python 标准库，无需额外框架）
  static/index.html  网页界面
  __main__.py      命令行入口
skills/bilibili-download/SKILL.md   Claude Code 技能
.claude-plugin/    Claude Code 插件与 marketplace 清单
start.bat / start.sh  一键启动
```

## 免责声明

本工具仅供个人学习和备份。下载的内容版权归原作者所有，请勿二次上传、转载或用于商业用途，并遵守 [哔哩哔哩用户协议](https://www.bilibili.com/protocal/licence.html)。

## License

MIT
# bilibiliDownloader
