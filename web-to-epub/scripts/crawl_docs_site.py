#!/usr/bin/env python3
"""爬文档站，列出某路径下的全部页面（区分当前版 / 历史版本目录）。

用法:
    python3 crawl_docs_site.py https://volcano.sh /zh-Hans/docs/ [--max 500] [--out /tmp/docs_urls.tsv]

做法:
    1) 先试 sitemap.xml（含子 sitemap）
    2) 再从入口页 BFS 顺着 <a href> 爬（只跟同前缀路径）
    3) 合并去重，按「首个路径段」分组；形如 v1.16.0/ 的段识别为版本目录，单独统计
输出:
    终端分组清单 + TSV(kind / section / url / title)
"""
import argparse
import re
import sys
import time
import urllib.request
from collections import OrderedDict, deque

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
VER_RE = re.compile(r"^v\d+(?:\.\d+){1,3}$")


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                              "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def title_of(html):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    if m:
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
        if t:
            return t
    m2 = re.search(r"<title>([^<]*)</title>", html)
    return m2.group(1).strip() if m2 else ""


def sitemap_urls(base, prefix):
    out = []
    for sm in ("/sitemap.xml", "/sitemap_index.xml", prefix.rstrip("/") + "/sitemap.xml"):
        try:
            txt = get(base + sm)
        except Exception as e:
            print(f"[sitemap] {sm}: 失败 {e}", file=sys.stderr)
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", txt)
        print(f"[sitemap] {sm}: {len(locs)} 个 loc", file=sys.stderr)
        out.extend(locs)
        for sub in [l for l in locs if "sitemap" in l]:
            try:
                out.extend(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", get(sub)))
            except Exception:
                pass
    return [u.rstrip("/") for u in out if prefix in u]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="站点根，如 https://volcano.sh")
    ap.add_argument("prefix", help="文档路径前缀，如 /zh-Hans/docs/")
    ap.add_argument("--start", default=None, help="BFS 入口页（默认 base+prefix+Home/Introduction 或 prefix 本身）")
    ap.add_argument("--max", type=int, default=500, help="最多抓多少页（默认 500）")
    ap.add_argument("--out", default="/tmp/docs_urls.tsv")
    args = ap.parse_args()

    base = args.base.rstrip("/")
    prefix = args.prefix if args.prefix.endswith("/") else args.prefix + "/"
    start = args.start or (base + prefix)

    # 入口页：prefix 根经常是 404（很多文档站没有 index），依次试常见入口
    candidates = [start] + [base + prefix + c for c in (
        "Home/Introduction", "Introduction", "index.html", "Home", "README")]
    start = None
    for c in candidates:
        try:
            get(c)
            start = c.rstrip("/")
            print(f"[entry] 入口页: {start}", file=sys.stderr)
            break
        except Exception:
            continue
    if start is None:
        sys.exit(f"入口页都访问不了：{[c for c in candidates]}\n提示：用 --start 明确指定一个能打开的页面")

    pages = OrderedDict()
    q = deque([start])
    pages[start] = None
    while q and len(pages) < args.max:
        url = q.popleft()
        try:
            html = get(url)
        except Exception as e:
            pages.pop(url, None)          # 失败页不计入清单
            print(f"[fail] {url}: {e}", file=sys.stderr)
            continue
        pages[url] = title_of(html)
        for href in sorted(set(re.findall(r'href="(%s[^"#?]*)"' % re.escape(prefix), html))):
            full = (base + href).rstrip("/")
            if full not in pages:
                pages[full] = None
                q.append(full)
        time.sleep(0.12)

    for u in sitemap_urls(base, prefix):
        pages.setdefault(u, None)

    cur, ver = OrderedDict(), OrderedDict()
    for url, t in sorted(pages.items()):
        path = url.replace(base + prefix, "")
        seg = path.split("/")[0]
        if VER_RE.match(seg):
            ver.setdefault(seg, []).append((path, t))
        else:
            cur.setdefault(seg, []).append((path, t))

    ncur = sum(len(v) for v in cur.values())
    nver = sum(len(v) for v in ver.values())
    print(f"总发现 {len(pages)} 个 URL；当前文档 {ncur} 页；历史版本 {nver} 页"
          f"（{len(ver)} 个版本）")

    print("\n" + "=" * 70 + "\n【当前文档】")
    for sec, items in cur.items():
        print(f"\n## {sec}（{len(items)} 页）")
        for path, t in items:
            print(f"  - {path} ｜ {t or '(无标题)'}")
    if ver:
        print("\n" + "=" * 70 + "\n【历史版本】")
        for v, items in sorted(ver.items()):
            print(f"  {v}: {len(items)} 页")

    with open(args.out, "w", encoding="utf-8") as f:
        for sec, items in cur.items():
            for path, t in items:
                f.write(f"current\t{sec}\t{base + prefix + path}\t{t or ''}\n")
        for v, items in ver.items():
            for path, t in items:
                f.write(f"versioned\t{v}\t{base + prefix + path}\t{t or ''}\n")
    print(f"\n清单已写 {args.out}")


if __name__ == "__main__":
    main()
