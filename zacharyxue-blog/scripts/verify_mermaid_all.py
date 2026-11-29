#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量验证博客全部含 mermaid 的文章页面,断言渲染结果无 'error' 图。

用法(先 /root/ZacharyXue.github.io 里 npm run build, 然后):
    /usr/bin/python3 scripts/verify_mermaid_all.py [--dist 路径] [--port 端口] [--wait 秒]

流程:
  1. 在 dist 目录自动起 python3 -m http.server(自动找空闲端口,结束后关闭)
  2. 扫 dist/blog/*/index.html 中含 data-language="mermaid" 的页面
  3. playwright headless 逐页打开,等 --wait 秒,统计 .mermaid-wrapper 里
     svg[aria-roledescription='error'] 数量
  4. 打印 ✅/❌;任一 error 或页面异常 => exit code 1

关键坑(2026-09-13 实测):
  - 构建通过 != mermaid 渲染成功:mermaid 是浏览器端异步渲染
  - 渲染失败时会生成 aria-roledescription="error" 的 SVG(文本 "Syntax error in text
    / mermaid version X"),不是留空 wrapper —— 只数 SVG 数量会漏判
  - 曾因复制按钮文本("复制")混入 mermaid 源码导致词法错误,见 SKILL.md Pitfalls
"""
import argparse
import glob
import http.server
import os
import socket
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

DEFAULT_DIST = "/root/ZacharyXue.github.io/dist"


def find_chrome():
    hits = sorted(glob.glob(os.path.expanduser(
        "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell")))
    return hits[-1] if hits else None


def find_free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=DEFAULT_DIST)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--wait", type=float, default=3.0)
    args = ap.parse_args()

    pages = []
    for f in sorted(glob.glob(os.path.join(args.dist, "blog", "*", "index.html"))):
        try:
            if 'data-language="mermaid"' in open(f, encoding="utf-8").read():
                slug = f.split("/blog/")[1].split("/index.html")[0]
                pages.append((slug, "/blog/" + slug + "/"))
        except (OSError, UnicodeDecodeError):
            continue
    if not pages:
        print("没有找到含 mermaid 的页面(先 npm run build)")
        return 1
    print(f"待验证页面数(含 mermaid): {len(pages)}")

    port = args.port or find_free_port()
    os.chdir(args.dist)
    httpd = socketserver.TCPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    exe = find_chrome()
    if not exe:
        print("找不到 headless chromium,先按 SKILL.md 构建验证流水线装 playwright")
        httpd.shutdown()
        return 1

    failed = False
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        page = browser.new_page()
        base = f"http://127.0.0.1:{port}"
        for slug, path in pages:
            try:
                page.goto(base + path, wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(int(args.wait * 1000))
                info = page.evaluate("""() => {
                  const ws = document.querySelectorAll('.mermaid-wrapper');
                  let errs = 0;
                  const kinds = [];
                  ws.forEach(w => {
                    const svg = w.querySelector('svg');
                    const cls = svg ? (svg.getAttribute('aria-roledescription') || 'none') : 'NO-SVG';
                    kinds.push(cls);
                    if (cls === 'error') errs++;
                  });
                  return { count: ws.length, errs, kinds };
                }""")
                ok = info["errs"] == 0 and info["count"] > 0
                flag = "✅" if ok else "❌"
                print(f"{flag} {slug[:50]:52s} blocks={info['count']:2d} errors={info['errs']} {info['kinds']}")
                if not ok:
                    failed = True
            except Exception as e:
                print(f"❌ {slug[:50]:52s} 页面异常: {str(e)[:80]}")
                failed = True
        browser.close()
    httpd.shutdown()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
