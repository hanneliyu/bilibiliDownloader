"""Command line entry.

  python -m bili_dl                         # 打开本地网页界面
  python -m bili_dl URL --list              # 只列出分P / 合集
  python -m bili_dl URL -o D:/视频 -p 6-33   # 下载第 6 到 33 集
"""
from __future__ import annotations

import argparse
import sys

from . import core


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

    ap = argparse.ArgumentParser(prog="bili_dl", description="B站视频批量下载（基于 yt-dlp）")
    ap.add_argument("url", nargs="?", help="视频链接 / BV 号 / 分享文字；不填则打开网页界面")
    ap.add_argument("-o", "--output", default=".", help="保存文件夹（默认当前目录）")
    ap.add_argument("-p", "--pages", default="all", help="选择集数，如 6-33 或 1,3,5-8（默认全部）")
    ap.add_argument("-q", "--quality", type=int, default=1080, help="最高分辨率，如 480/720/1080（默认 1080）")
    ap.add_argument("--cookies-from-browser", metavar="BROWSER",
                    help="读取你本机浏览器里的 B 站登录状态以获得更高画质：chrome / edge / firefox …")
    ap.add_argument("--no-prefix", action="store_true", help="文件名不加 01 - 这样的序号前缀")
    ap.add_argument("--list", action="store_true", help="只列出集数和标题，不下载")
    ap.add_argument("--port", type=int, default=8765, help="网页界面端口（默认 8765）")
    ap.add_argument("--no-browser", action="store_true", help="启动网页界面时不自动打开浏览器")
    args = ap.parse_args(argv)

    if not args.url:
        from .web import serve
        serve(args.port, not args.no_browser)
        return 0

    info = core.get_info(args.url, args.cookies_from_browser)
    print(f"{info.title}  [{info.kind}, 共 {len(info.episodes)} 集]")
    if args.list:
        for ep in info.episodes:
            print(f"{ep.index:>3}  {ep.title}")
        return 0

    wanted = set(core.parse_selection(args.pages, len(info.episodes)))
    episodes = [ep for ep in info.episodes if ep.index in wanted]
    if not episodes:
        print("没有匹配的集数", file=sys.stderr)
        return 1

    def on_event(ev):
        if ev["status"] in ("starting", "done", "skipped", "error", "cancelled"):
            extra = ev.get("message") or (f"{ev['size'] / 1e6:.1f} MB" if ev.get("size") else "")
            print(f"[{ev['status']:>9}] {ev['file']} {extra}".rstrip(), flush=True)

    results = core.download(episodes, args.output, args.quality, args.cookies_from_browser,
                            not args.no_prefix, on_event)
    failed = [r for r in results if r["status"] == "error"]
    print(f"完成：{sum(r['status'] == 'done' for r in results)} 下载，"
          f"{sum(r['status'] == 'skipped' for r in results)} 跳过，{len(failed)} 失败")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
