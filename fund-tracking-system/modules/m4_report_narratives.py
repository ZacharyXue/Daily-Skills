#!/usr/bin/env python3
"""modules/m4_report_narratives.py — M4 认知挖掘：把经理的"想法"从定期报告里挖出来

子皓 2026-12 要求：
- 不止「投资策略和运作分析」，年报/半年报里还有对过去的总结和对未来的判断
- 要标注每一段的出处（哪份报告、哪一节、发布日期）

提取四类内容（人话标题）：
  ① 投资策略和运作分析  —— 报告期内他做了什么、为什么这么做
  ② 业绩表现            —— 他自己怎么解释这段时间的结果
  ③ 市场展望            —— 他对后市的判断（认知的最直接暴露）
  ④ 基金经理变动        —— 谁在管、什么时候换的（4.1 节）

依赖：PDF 提取走 /tmp/pdfenv/bin/python（主 venv 没有 pymupdf）

坑（实测）：
- 报告有目录页，章节名在目录里也出现且后面带点线 → 必须排除
- 各报告章节编号不同（年报 4.4/4.5，季报 3.x/5.x）→ 按标题关键词定位，不按编号
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PDF_PY = "/tmp/pdfenv/bin/python"          # 有 pymupdf 的解释器
REPORT_DIR = os.environ.get("FUND_REPORT_DIR", "/tmp/reports")
JJGG_API = ("https://api.fund.eastmoney.com/f10/JJGG?fundcode={code}"
            "&pageIndex=1&pageSize=80&type=3")
PDF_URL = "https://pdf.dfcfw.com/pdf/H2_{artcode}_1.pdf"

# 一节的标题关键词 → 人话名
SECTIONS = [
    ("投资策略和运作分析", "报告期内他做了什么、为什么"),
    ("业绩表现", "他自己怎么解释这段时间的结果"),
    ("简要展望", "他对后市的判断"),
    ("基金经理", "谁在管这只基金（含变动）"),
]

# 用于切段落的"下一个章节"标记
SECTION_BREAK = re.compile(r"\n\s*(?:§\s*\d+|\d+\.\d+\s+\S)")


def _http_json(url, timeout=40):
    req = urllib.request.Request(url, headers={
        "Referer": "https://fundf10.eastmoney.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def list_reports(code, years=3):
    """拉定期报告清单，按年份过滤。返回 [{title, date, artcode, kind}]"""
    d = _http_json(JJGG_API.format(code=code))
    cutoff = date.today().year - years
    out = []
    for r in d.get("Data") or []:
        title = r.get("TITLE") or ""
        dt = (r.get("PUBLISHDATEDesc") or "")[:10]
        if not (title.endswith(("季度报告", "中期报告", "年度报告"))):
            continue
        try:
            if int(dt[:4]) < cutoff:
                continue
        except ValueError:
            continue
        if "季度报告" in title:
            kind = "季报"
        elif "中期报告" in title:
            kind = "中报"
        else:
            kind = "年报"
        out.append({"title": title, "date": dt, "artcode": r.get("ID"), "kind": kind})
    return sorted(out, key=lambda x: x["date"])


def download(code, reports):
    base = os.path.join(REPORT_DIR, code)
    os.makedirs(base, exist_ok=True)
    got, fails = [], []
    for r in reports:
        path = os.path.join(base, f"{r['date']}_{r['kind']}_{r['artcode']}.pdf")
        r["pdf"] = path
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            got.append(r)
            continue
        try:
            req = urllib.request.Request(PDF_URL.format(artcode=r["artcode"]),
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = resp.read()
            if len(data) < 20000:
                fails.append(f"{r['title']} 下载内容过小({len(data)}B)")
                continue
            open(path, "wb").write(data)
            got.append(r)
        except Exception as e:  # noqa: BLE001
            fails.append(f"{r['title']} 下载失败：{type(e).__name__}")
    return got, fails


_EXTRACT_SNIPPET = r'''
import fitz, json, re, sys
path = sys.argv[1]
kws = json.loads(sys.argv[2])
doc = fitz.open(path)
full = "\n".join(p.get_text() for p in doc)
out = {}
for kw, _cn in kws:
    # 排除目录行（以点线结尾）
    hits = []
    for m in re.finditer(re.escape(kw), full):
        line_end = full.find("\n", m.end())
        line = full[m.start(): line_end if line_end > 0 else m.end() + 80]
        if "......" in line or line.rstrip().endswith("。"):
            continue
        hits.append(m.start())
    if not hits:
        out[kw] = None
        continue
    start = hits[-1] if kw != "基金经理" else hits[0]
    seg = full[start: start + 8000]
    brk = re.search(r"\n\s*(?:§\s*\d+|\d+\.\d+\s+\S)", seg[1:])
    if brk:
        seg = seg[: brk.start() + 1]
    out[kw] = re.sub(r"\s*\n\s*", " ", seg).strip()
print(json.dumps(out, ensure_ascii=False))
'''


def extract_sections(pdf_path):
    """提取四节原文。返回 {kw: text or None}"""
    kws = [[k, c] for k, c in SECTIONS]
    p = subprocess.run([PDF_PY, "-c", _EXTRACT_SNIPPET, pdf_path, json.dumps(kws, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=180)
    if p.returncode != 0:
        return {"__error__": (p.stderr or "")[-300:]}
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"__error__": "解析失败"}


def run(code, *, years=3, max_reports=None):
    reports = list_reports(code, years=years)
    if max_reports:
        # 优先年报/中报，再补最近的季报
        reports = ([r for r in reports if r["kind"] in ("年报", "中报")][-3:] +
                   [r for r in reports if r["kind"] == "季报"][-max_reports:])
        reports.sort(key=lambda x: x["date"])
    got, fails = download(code, reports)

    timeline = []
    for r in got:
        sec = extract_sections(r["pdf"])
        if "__error__" in sec:
            fails.append(f"{r['title']} 解析失败：{sec['__error__'][:120]}")
            continue
        timeline.append({"date": r["date"], "kind": r["kind"], "title": r["title"],
                         "pdf": r["pdf"], "sections": sec})

    return {"module": "M4-narratives", "code": code,
            "reports_requested": len(reports), "reports_parsed": len(timeline),
            "timeline": timeline, "gaps": fails}


def print_human(res, only_kinds=("年报", "中报")):
    print(f"■ {res['code']} 定期报告原文提取：请求 {res['reports_requested']} 份，"
          f"解析成功 {res['reports_parsed']} 份\n")
    for r in res["timeline"]:
        if only_kinds and r["kind"] not in only_kinds:
            continue
        print(f"─── {r['date']}　{r['kind']} ───")
        for kw, cn in SECTIONS:
            t = r["sections"].get(kw)
            if not t:
                continue
            print(f"  【{cn}】")
            print(f"    {t[:600]}{'…' if len(t) > 600 else ''}")
            print()
    if res["gaps"]:
        print("⚠️ 缺口：")
        for g in res["gaps"]:
            print("  -", g)


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    yrs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    res = run(code, years=yrs, max_reports=4)
    print_human(res)
