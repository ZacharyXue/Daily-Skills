#!/usr/bin/env python3
"""EPUB 后处理：重写 dc:language + 清 TOC 站点名后缀，并打印结构核验。

用法:
    python3 clean_epub_meta.py book.epub --lang auto --strip-suffix "Volcano"
    python3 clean_epub_meta.py book.epub --lang zh-CN          # 强制语言
    python3 clean_epub_meta.py book.epub                       # 只核验不改

为什么需要:
    - percollate 的语言探测会把中文页标成 en-us（franc 被代码段带偏）→ Kindle 字体/断词错
    - percollate 把 <title>（如「简介 | Volcano - ...」）整条塞进目录 → 目录脏
    - 本机没有 zip 命令 → 用 zipfile 重打包，mimetype 必须首位且不压缩
"""
import argparse
import os
import re
import shutil
import sys
import zipfile


def read_epub(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def write_epub(path, files):
    tmp = path + ".tmp"
    order = sorted(files, key=lambda n: 0 if n == "mimetype" else 1)
    with zipfile.ZipFile(tmp, "w") as z:
        for n in order:
            comp = zipfile.ZIP_STORED if n == "mimetype" else zipfile.ZIP_DEFLATED
            z.writestr(n, files[n], compress_type=comp)
    shutil.move(tmp, path)


def detect_lang(files):
    for n, d in files.items():
        if n.endswith(".xhtml"):
            m = re.search(rb'<html[^>]*?\blang="([^"]+)"', d, re.S)
            if m:
                return m.group(1).decode()
    return None


def report(path, files):
    opf = files.get("OEBPS/content.opf", b"").decode("utf-8", "ignore")
    title = re.search(r"<dc:title>([^<]*)", opf)
    lang = re.search(r"<dc:language>([^<]*)", opf)
    xhtml = [n for n in files if n.endswith(".xhtml")]
    imgs = [n for n in files if re.search(r"\.(png|jpe?g|gif|svg)$", n)]
    print("\n=== 结构核验 ===")
    print("标题      :", title.group(1) if title else "?")
    print("语言      :", lang.group(1) if lang else "?")
    print("体积      :", round(os.path.getsize(path) / 1024 / 1024, 2), "MB")
    print("xhtml 章节:", len(xhtml))
    print("图片      :", len(imgs))
    with zipfile.ZipFile(path) as z:
        print("zip 完整  :", z.testzip() is None)
        print("首项 mimetype:", z.namelist()[0] == "mimetype",
              "| 未压缩:", z.getinfo("mimetype").compress_type == 0)
    nav = files.get("OEBPS/nav.xhtml", b"").decode("utf-8", "ignore")
    links = re.findall(r"<a [^>]*>(.*?)</a>", nav, re.S)
    print("nav 目录项:", len(links))
    dirty = [re.sub(r"<[^>]+>", "", l).strip() for l in links
             if re.search(r"\s\|\s", re.sub(r"<[^>]+>", "", l))]
    if dirty:
        print("⚠️ 目录里仍有 ' | ' 分隔的脏标题:", dirty[:3], "..." if len(dirty) > 3 else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub")
    ap.add_argument("--lang", default="auto", help="auto | zh-CN | en ...")
    ap.add_argument("--strip-suffix", default=None, help="要清掉的站点名，如 Volcano")
    args = ap.parse_args()

    files = read_epub(args.epub)
    changed = []

    if args.lang == "auto":
        lang = detect_lang(files) or "en"
    else:
        lang = args.lang

    opf_key = "OEBPS/content.opf"
    if opf_key in files:
        txt = files[opf_key].decode("utf-8")
        new = re.sub(r"<dc:language>[^<]*</dc:language>",
                     f"<dc:language>{lang}</dc:language>", txt)
        if new != txt:
            files[opf_key] = new.encode("utf-8")
            changed.append(f"dc:language → {lang}")

    if args.strip_suffix:
        pat = re.compile(r"\s*\|\s*" + re.escape(args.strip_suffix) + r"[^<]*")
        n = 0
        for k in list(files):
            if k.endswith(("nav.xhtml", "toc.ncx")):
                txt = files[k].decode("utf-8")
                new = pat.sub("", txt)
                if new != txt:
                    files[k] = new.encode("utf-8")
                    n += 1
        if n:
            changed.append(f"清 TOC 后缀 '| {args.strip_suffix}'（{n} 个文件）")

    if changed:
        write_epub(args.epub, files)
        print("已改写:", "; ".join(changed))
        files = read_epub(args.epub)
    else:
        print("无需改写")

    report(args.epub, files)


if __name__ == "__main__":
    main()
