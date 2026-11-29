#!/usr/bin/env python3
"""博客改造验收脚本（真实浏览器交互验证）。
前置: ① preview 已在 http://127.0.0.1:4321 运行（background=true 启动）
      ② venv 已装 playwright: uv venv bverify && uv pip install playwright
用法: source bverify/bin/activate && python3 verify-blog.py
EXE 路径按本机 ~/.cache/ms-playwright/chromium_headless_shell-* 实际版本号调整。
"""
import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:4321"
EXE = "/root/.cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell"
ok = True

def check(name, cond, extra=""):
    global ok
    print(("PASS" if cond else "FAIL"), name, extra)
    if not cond:
        ok = False

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EXE, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    # ---- 首页 ----
    page.goto(BASE + "/", wait_until="networkidle")
    check("首页 hero", page.locator("h1", has_text="Zachary Xue").count() >= 1)
    check("首页热门标签", page.locator(".hot-tag").count() > 0)
    check("首页文章卡片", page.locator(".post-item").count() > 0)

    # ---- 全文搜索 ----
    page.goto(BASE + "/blog", wait_until="networkidle")
    page.wait_for_timeout(800)
    page.fill("#search", "单调队列")
    try:
        page.wait_for_selector(".search-item", timeout=12000)  # 首次加载 pagefind.js+wasm 需时间
    except Exception:
        pass
    n = page.locator(".search-item").count()
    check("Pagefind 搜索命中", n >= 1, f"count={n}")

    # ---- 文章页（动态取第一篇，不写死 slug）----
    first = page.locator("#post-list .post-item a").first.get_attribute("href")
    if not first:
        print("FAIL 找不到文章链接")
        ok = False
    else:
        page.goto(BASE + first, wait_until="networkidle")
        check("文章meta(阅读时长)", page.locator(".article-meta").count() == 1)
        check("上一篇/下一篇导航", page.locator(".post-nav a").count() >= 1)
        check("阅读进度条", page.locator("#read-progress").count() == 1)
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(400)
        w = page.evaluate("document.getElementById('read-progress').style.width")
        check("进度条随滚动增长", w not in ("", "0%"), f"width={w}")
        page.wait_for_timeout(400)
        btn = page.locator(".copy-btn")
        check("代码复制按钮注入", btn.count() >= 1, f"count={btn.count()}")
        if btn.count():
            btn.first.click()
            page.wait_for_timeout(300)
            check("复制按钮反馈", "已复制" in btn.first.inner_text())
        check("shiki 语法高亮 span", page.locator(".astro-code code span").count() > 5)
        check("文章标签是链接", page.locator("header .tag").first.get_attribute("href") is not None)

    # ---- 标签体系 ----
    page.goto(BASE + "/tags", wait_until="networkidle")
    check("/tags 标签总数", page.locator(".tag-item").count() > 10)
    page.goto(BASE + "/tags/算法", wait_until="networkidle")
    check("/tags/算法 文章数", page.locator(".post-item").count() >= 1)

    # ---- 404 ----
    page.goto(BASE + "/nonexistent-page", wait_until="networkidle")
    check("404 页", page.locator("text=页面走丢了").count() == 1)

    # ---- 移动端汉堡菜单 ----
    mobile = browser.new_page(viewport={"width": 375, "height": 700})
    mobile.goto(BASE + "/", wait_until="networkidle")
    check("移动端导航隐藏", not mobile.locator("#nav-links").is_visible())
    mobile.locator("#menu-toggle").click()
    mobile.wait_for_timeout(300)
    check("移动端菜单展开", mobile.locator("#nav-links").is_visible())
    mobile.close()

    browser.close()

print("\nRESULT:", "ALL PASS" if ok else "HAS FAILURES")
sys.exit(0 if ok else 1)
