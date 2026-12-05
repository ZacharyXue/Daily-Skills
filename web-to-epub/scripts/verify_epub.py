#!/usr/bin/env python3
"""逐章校验 EPUB：确认没有空白页 / 截断页，并打印每章字数与代码块数。

用法: python3 verify_epub.py book.epub [--thin 400]

判定「内容偏少」的两种情形要分开报：
  ① 源站该页本来就短（索引页/占位页）→ 正常，报告里点名说明
  ② 抓取被 Readability 截断 → 需要重抓，看字数明显低于同板块其他页
"""
import argparse
import re
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub")
    ap.add_argument("--thin", type=int, default=400, help="低于多少字标记为偏少（默认 400）")
    args = ap.parse_args()

    z = zipfile.ZipFile(args.epub)
    names = z.namelist()
    try:
        nav = z.read("OEBPS/nav.xhtml").decode("utf-8", "ignore")
    except KeyError:
        print("没找到 OEBPS/nav.xhtml，可能不是 percollate 产出")
        return 1
    order = re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', nav, re.S)

    print(f"=== 逐章（{len(order)} 条目录项）===")
    total = 0
    thin = []
    for href, label in order:
        label = re.sub(r"<[^>]+>", "", label).strip()
        key = href.split("/")[-1].split("#")[0]
        match = [n for n in names if n.endswith(key)]
        if not match:
            print(f"  [缺文件] {label} -> {href}")
            continue
        html = z.read(match[0]).decode("utf-8", "ignore")
        text = re.sub(r"<[^>]+>", "", html)
        chars = len(re.sub(r"\s+", "", text))
        total += chars
        pres = len(re.findall(r"<pre", html))
        mark = ""
        if chars < args.thin:
            mark = "  ⚠️ 内容偏少"
            thin.append((label, chars))
        print(f"  {label[:34]:36s} {chars:6d} 字  {pres:3d} 代码块{mark}")

    print(f"\n正文字符合计: {total}")
    print("章节数:", len(order), "| 薄章节:", len(thin))
    if thin:
        print("薄章节清单（需人工确认是源站就短，还是抓取截断）:")
        for l, c in thin:
            print(f"  - {l} ({c} 字)")

    # 结构合规
    print()
    opf = z.read("OEBPS/content.opf").decode("utf-8", "ignore")
    print("dc:language:", (re.search(r"<dc:language>([^<]*)", opf) or ["", "?"])[1])
    print("zip 完整   :", zipfile.ZipFile(args.epub).testzip() is None)
    print("首项 mimetype:", names[0] == "mimetype",
          "| 未压缩:", z.getinfo("mimetype").compress_type == 0)
    print("图片数     :", len([n for n in names if re.search(r"\.(png|jpe?g|gif|svg)$", n)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
