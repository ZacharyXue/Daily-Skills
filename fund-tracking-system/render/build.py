#!/usr/bin/env python3
"""render/build.py — 模块 JSON → 自包含单文件 HTML 看板

设计约束（子皓 2026-12）：
- 正文一律人话，术语只进折叠的「技术细节」
- 纯数字不配反例；下判断的地方才给正反证据
- 每个数字带数据指纹，底部有「数据溯源」折叠区，冲突/缺失显式标注
- 单文件自包含，可挂博客 public/exports/

组件：
  gauge_band     回撤范围条（区间可视化，一眼看出"正常的坑"和"极端的坑"差多远）
  rolling_hist   持有一年收益分布（看"稳不稳"，不用单点年化）
  bar_rows       横向条形（前十大持仓 / 行业）
  stack_rows     堆叠条（主题占比随时间变化）
  kv_cards       关键数字卡片
"""
from __future__ import annotations

import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CSS = """
:root{--bg:#f7f8fa;--card:#fff;--ink:#1a1d23;--muted:#6b7280;--line:#e5e7eb;
--g:#16a34a;--y:#f59e0b;--o:#f97316;--r:#dc2626;--b:#2563eb;--p:#7c3aed}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:var(--bg);color:var(--ink);
font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto}
h1{font-size:22px;margin:0 0 4px}
h2{font-size:16px;margin:0 0 14px;padding-bottom:8px;border-bottom:2px solid var(--line)}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:18px 20px;margin-bottom:16px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.headline{font-size:15px;background:#eef2ff;border-left:4px solid var(--b);
padding:12px 16px;border-radius:6px;margin-bottom:16px}
.kv{display:flex;gap:14px;flex-wrap:wrap}
.kv>div{flex:1 1 150px;background:#fafbfc;border:1px solid var(--line);
border-radius:8px;padding:12px 14px}
.kv .lab{font-size:12px;color:var(--muted);margin-bottom:4px}
.kv .val{font-size:19px;font-weight:600}
.kv .note{font-size:12px;color:var(--muted);margin-top:4px}
/* 回撤范围条 */
.band{position:relative;height:64px;margin:26px 0 8px;border-radius:5px;overflow:visible}
.band .seg{position:absolute;top:0;height:26px}
.band .mk{position:absolute;top:-4px;width:2px;height:34px;background:#1a1d23}
.band .mk b{position:absolute;top:-20px;left:50%;transform:translateX(-50%);
font-size:11px;white-space:nowrap;font-weight:600}
.band .scale{position:absolute;top:30px;width:1px;height:6px;background:#9ca3af}
.band .scale span{position:absolute;top:8px;left:50%;transform:translateX(-50%);
font-size:11px;color:var(--muted);white-space:nowrap}
/* 分布 */
.hist{display:flex;align-items:flex-end;gap:2px;height:130px;margin-top:10px}
.hist>div{flex:1;background:var(--b);border-radius:2px 2px 0 0;min-height:2px;position:relative}
.hist .axis{position:absolute;top:-22px;font-size:11px;color:var(--muted);
transform:translateX(-50%);white-space:nowrap}
.axline{position:relative;height:0;border-top:1px dashed var(--muted);margin-top:6px}
.axline span{position:absolute;top:2px;transform:translateX(-50%);font-size:11px;color:var(--muted)}
/* 条形 */
.rows{margin-top:6px}
.row{display:flex;align-items:center;gap:10px;padding:5px 0;font-size:13px}
.row .nm{width:110px;flex:none;text-align:right;color:#374151}
.row .bar{flex:1;background:#eef1f5;border-radius:4px;height:18px;position:relative}
.row .bar i{display:block;height:100%;border-radius:4px;background:var(--b)}
.row .vl{width:80px;flex:none;font-variant-numeric:tabular-nums;color:#374151}
.tags span{display:inline-block;font-size:11px;padding:1px 6px;border-radius:10px;
background:#f1f5f9;color:#475569;margin-left:4px}
/* 堆叠 */
.stack{margin-top:10px}
.stack .line{display:flex;align-items:center;gap:10px;margin-bottom:5px;font-size:12px}
.stack .line .dt{width:76px;flex:none;color:var(--muted);font-variant-numeric:tabular-nums}
.stack .line .stk{flex:1;display:flex;height:22px;border-radius:4px;overflow:hidden;background:#f1f5f9}
.stack .line .stk i{display:flex;align-items:center;justify-content:center;
font-size:10px;color:#fff;white-space:nowrap;overflow:hidden}
details{margin-top:10px}
summary{cursor:pointer;font-size:13px;color:var(--muted);outline:none}
details .inner{font-size:12px;color:#4b5563;background:#fafbfc;border-radius:6px;
padding:10px 14px;margin-top:8px;line-height:1.8}
.verdict{font-size:13px;padding:9px 12px;border-radius:6px;margin-top:10px}
.v-ok{background:#f0fdf4;border-left:3px solid var(--g)}
.v-warn{background:#fffbeb;border-left:3px solid var(--y)}
.v-bad{background:#fef2f2;border-left:3px solid var(--r)}
.gap{font-size:12px;color:#92400e;background:#fffbeb;border-radius:6px;
padding:8px 12px;margin-top:10px}
footer{font-size:11px;color:var(--muted);text-align:center;padding:16px 0 8px}
"""

PALETTE = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#7c3aed",
           "#0891b2", "#ca8a04", "#be123c", "#4d7c0f", "#9333ea"]


# ---------------- 组件 ----------------
def gauge_band(p50, p90, p95, worst, *, cuts=(0.10, 0.20, 0.30, 0.40),
               colors=("#16a34a", "#65a30d", "#f59e0b", "#f97316", "#dc2626")):
    """回撤范围条：横轴深度 0 → worst*1.15，按类型级坎铺色块"""
    mx = max(worst * 1.15, max(cuts) * 1.05, 0.05)
    segs, prev = [], 0.0
    for i, c in enumerate(cuts + (mx,)):
        w = (min(c, mx) - prev) / mx * 100
        if w > 0:
            segs.append(f'<div class="seg" style="left:{prev/mx*100:.2f}%;width:{w:.2f}%;'
                        f'background:{colors[min(i,len(colors)-1)]};opacity:.22"></div>')
        prev = min(c, mx)
    mks = []
    for label, v, bold in (("最常见", p50, True), ("90%不超", p90, False),
                           ("95%不超", p95, True), ("历史最差", worst, False)):
        mks.append(f'<div class="mk" style="left:{min(v/mx*100,99.4):.2f}%">'
                   f'<b>{"‣" if not bold else ""}{label} {v:.0%}</b></div>')
    scales = []
    step = 0.10
    x = 0.0
    while x <= mx + 1e-9:
        scales.append(f'<div class="scale" style="left:{x/mx*100:.2f}%">'
                      f'<span>{x:.0%}</span></div>')
        x += step
    return (f'<div class="band">{"".join(segs)}{"".join(mks)}{"".join(scales)}</div>'
            f'<div style="font-size:12px;color:#6b7280">横轴＝跌幅深度。绿色区间＝正常波动，'
            f'黄色起＝需要留意，橙色/红色＝大的坎</div>')


def rolling_hist(returns: list, bins=18):
    """持有一年收益分布（直方图）。用 CSS flex 柱，标注中位数与最惨"""
    if not returns:
        return '<div class="muted">数据不足</div>'
    lo, hi = min(returns), max(returns)
    if hi <= lo:
        return '<div class="muted">收益无波动</div>'
    span = hi - lo
    counts = [0] * bins
    for r in returns:
        idx = min(int((r - lo) / span * bins), bins - 1)
        counts[idx] += 1
    peak = max(counts) or 1
    bars = []
    for i, c in enumerate(counts):
        center = lo + (i + 0.5) * span / bins
        color = "#16a34a" if center >= 0 else "#dc2626"
        bars.append(f'<div style="height:{c/peak*100:.1f}%;background:{color};opacity:.75" '
                    f'title="{center:.0%} 区间：{c} 个样本"></div>')
    # 分位标线
    srt = sorted(returns)
    def q(p):
        k = (len(srt) - 1) * p
        i = int(k)
        return srt[i] if i + 1 >= len(srt) else srt[i] + (srt[i + 1] - srt[i]) * (k - i)
    marks = []
    for lab, p in (("最惨", 0.0), ("偏惨", 0.10), ("中位数", 0.50), ("偏好", 0.90), ("最好", 1.0)):
        v = q(p)
        pos = min(max((v - lo) / span, 0), 1) * 100
        marks.append(f'<div style="position:absolute;left:{pos:.2f}%;top:0;bottom:0;'
                     f'border-left:1px dashed #374151;opacity:.5" title="{lab} {v:.0%}"></div>')
    axis = (f'<div style="position:relative;height:0">'
            + "".join(f'<div style="position:absolute;left:{min(max((v-lo)/span,0),1)*100:.2f}%;'
                      f'top:2px;transform:translateX(-50%);font-size:10px;color:#6b7280;'
                      f'white-space:nowrap">{lab}{v:+.0%}</div>'
                      for lab, v in (("最惨", q(0)), ("中位", q(.5)), ("偏好", q(.9))))
            + '</div>')
    return (f'<div style="position:relative"><div class="hist">{"".join(bars)}{"".join(marks)}</div>'
            f'{axis}</div>'
            f'<div style="font-size:12px;color:#6b7280;margin-top:14px">'
            f'横轴＝持有一年的收益，每根柱＝有多少个"随便哪天买入"的起点落在这个区间。'
            f'绿的赚钱、红的亏钱。</div>')


def bar_rows(items, *, key_name="name", key_value="weight", max_items=10,
             suffix=None, tags_key=None, color="#2563eb"):
    if not items:
        return '<div class="muted">数据不足</div>'
    top = items[:max_items]
    mx = max((it[key_value] for it in top), default=0) or 1
    rows = []
    for it in top:
        v = it[key_value]
        tag = ""
        if tags_key and it.get(tags_key):
            tag = f'<span class="tags"><span>{html.escape(str(it[tags_key]))}</span></span>'
        note = ""
        if suffix and it.get(suffix):
            note = f'<span style="font-size:11px;color:#6b7280">（{html.escape(str(it[suffix]))}）</span>'
        rows.append(
            f'<div class="row"><div class="nm">{html.escape(str(it.get(key_name)))}</div>'
            f'<div class="bar"><i style="width:{v/mx*100:.1f}%;background:{color}"></i></div>'
            f'<div class="vl">{v:.2%}{note}</div>{tag}</div>')
    return f'<div class="rows">{"".join(rows)}</div>'


def stack_rows(history: dict):
    """主题占比随报告期变化（堆叠条）"""
    if not history:
        return '<div class="muted">数据不足</div>'
    themes = []
    for row in history.values():
        for k in row:
            if k not in themes:
                themes.append(k)
    colors = {t: PALETTE[i % len(PALETTE)] for i, t in enumerate(themes)}
    lines = []
    for d in sorted(history):
        row = history[d]
        total = sum(v for v in row.values() if v) or 1
        segs = []
        for t in themes:
            v = row.get(t) or 0
            if v <= 0:
                continue
            label = f"{t}{v:.0%}" if v / total > 0.06 else ""
            segs.append(f'<i style="width:{v/total*100:.2f}%;background:{colors[t]}" '
                        f'title="{html.escape(t)} {v:.1%}">{label}</i>')
        lines.append(f'<div class="line"><div class="dt">{d}</div>'
                     f'<div class="stk">{"".join(segs)}</div></div>')
    legend = "".join(f'<span style="display:inline-block;width:10px;height:10px;'
                     f'background:{colors[t]};border-radius:2px;margin:0 4px 0 10px"></span>'
                     f'<span style="font-size:12px;color:#4b5563">{html.escape(t)}</span>'
                     for t in themes)
    return f'<div class="stack">{"".join(lines)}</div><div style="margin-top:10px">{legend}</div>'


def kv_cards(cards):
    out = []
    for c in cards:
        note = f'<div class="note">{html.escape(c["note"])}</div>' if c.get("note") else ""
        out.append(f'<div><div class="lab">{html.escape(c["label"])}</div>'
                   f'<div class="val">{html.escape(str(c["value"]))}</div>{note}</div>')
    return f'<div class="kv">{"".join(out)}</div>'


def verdict_box(text, level="ok"):
    cls = {"ok": "v-ok", "warn": "v-warn", "bad": "v-bad"}.get(level, "v-ok")
    return f'<div class="verdict {cls}">{text}</div>'


def fp_details(fingerprints, extra_rows=None):
    rows = []
    for fp in fingerprints or []:
        rows.append(
            f'<div>📄 {html.escape(os.path.basename(fp["path"]))}　'
            f'{fp["bytes"]:,} 字节　sha256 <code>{fp["sha256"][:16]}…</code>　'
            f'抓取于 {fp.get("fetched_at","—")}'
            + ('　<em>（复用当天已落盘响应）</em>' if fp.get("from_cache") else "") + '</div>')
    for r in extra_rows or []:
        rows.append(f'<div>{r}</div>')
    return ('<details><summary>▸ 数据溯源（可展开核对每个数字的来源）</summary>'
            f'<div class="inner">{"".join(rows)}</div></details>')


def render(title, subtitle, headline, sections, fingerprints, gaps=None):
    body = "".join(sections)
    gap_html = ""
    for g in gaps or []:
        gap_html += f'<div class="gap">⚠️ {html.escape(g)}</div>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class="wrap">
<h1>{html.escape(title)}</h1>
<div class="sub">{subtitle}</div>
<div class="headline">{headline}</div>
{body}
{gap_html}
{fp_details(fingerprints)}
<footer>本页由 fund-tracking-system 生成 · 所有数字均来自公开接口 · 每个数字的出处见上方「数据溯源」</footer>
</div></body></html>"""
