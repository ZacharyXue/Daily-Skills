#!/usr/bin/env python3
"""scripts/make_fund_dashboard.py — 单基金看板（M1 业绩 + M2 回撤 + M3 持仓）

用法：
  python3 scripts/make_fund_dashboard.py 005827 [--out /tmp/out]

产出自包含单文件 HTML，正文全人话，底部带数据溯源。
"""
from __future__ import annotations

import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.nav import NavSeries                                    # noqa: E402
from lib.ttfund import nav_items, verify_identity, to_float      # noqa: E402
from modules import m3_holdings                                  # noqa: E402
from render.build import (bar_rows, fp_details, gauge_band, kv_cards,  # noqa: E402
                          render, rolling_hist, stack_rows, verdict_box)

# 按基金类型的判定线（子皓 2026-12 定的两级坎）
CAMPS = {
    "权益": {"cuts": (0.10, 0.20, 0.30, 0.40),
             "desc": "权益类：10% 舒心 / 20% 起要留意 / 30-40% 是大的坎"},
    "固收": {"cuts": (0.03, 0.05, 0.10, 0.15),
             "desc": "固收+：3% 正常 / 5% 起要盯 / 10% 是警戒线"},
}


def pick_camp(category: str):
    c = category or ""
    if any(k in c for k in ("债", "货币", "固收")):
        return "固收"
    return "权益"


def build(code, out_dir="/tmp/out"):
    ident, fp_id = verify_identity(code)
    items, prof, fp_nav = nav_items(code)
    nav = NavSeries.from_items(items)
    m3 = m3_holdings.run(code)

    camp = pick_camp(ident["category"])
    cuts = CAMPS[camp]["cuts"]

    # ---------- M1 ----------
    cagr = {k: nav.cagr(v) for k, v in
            (("近1年", 1), ("近3年", 3), ("近5年", 5), ("成立至今", None))}
    roll1 = nav.rolling_summary(1.0)
    roll3 = nav.rolling_summary(3.0)
    yearly = nav.yearly_returns()

    # ---------- M2 ----------
    mdd_all = nav.max_drawdown(None)
    mdd_3y = nav.max_drawdown(3)
    r1 = nav.rolling_mdd(1.0)
    segs = nav.drawdown_segments(0.15)

    # 一句话判断（机械规则，不是主观推断）
    bits = []
    if roll1 and roll1["positive_prob"] < 0.65:
        bits.append(f"随便哪天买入持有一年，只有 {roll1['positive_prob']:.0%} 的概率不亏钱——"
                    f"这不叫平稳")
    elif roll1:
        bits.append(f"随便哪天买入持有一年，{roll1['positive_prob']:.0%} 的概率不亏钱")
    if mdd_all and abs(mdd_all["mdd"]) > cuts[-1]:
        bits.append(f"最惨时从高点亏过 {abs(mdd_all['mdd']):.0%}，超过{camp}类的大的坎")
    headline = "；".join(bits) if bits else "见下方各项"

    sections = []

    # 概览卡
    cards = [{"label": "股票仓位", "value": next((m["human"].split(" ")[0] for m in m3["metrics"]
                                              if m["id"] == "stock_position"), "—"),
              "note": "钱的多少在股票上"}]
    for k in ("近1年", "近3年", "成立至今"):
        v = cagr.get(k)
        cards.append({"label": f"{k} 平均每年", "value": f"{v:+.2%}" if v is not None else "—",
                      "note": "复利算"})
    if roll1:
        cards.append({"label": "持有一年不亏的概率", "value": f"{roll1['positive_prob']:.0%}",
                      "note": f"样本 {roll1['samples']} 个起点"})
    sections.append(f'<div class="card">{kv_cards(cards)}</div>')

    # M2 回撤
    if r1:
        sec = ['<div class="card"><h2>最惨会亏多少（这份报告的核心）</h2>']
        sec.append(f'<div style="font-size:14px;margin-bottom:4px">'
                   f'从最高点跌下来，<b>最深亏过 {mdd_all["mdd"]:.1%}</b>'
                   f'（{mdd_all["peak_date"]} 见顶 → {mdd_all["trough_date"]} 见底）</div>')
        if mdd_all["recovered"]:
            sec.append(f'<div style="font-size:13px;color:#6b7280">'
                       f'已在 {mdd_all["recovery_date"]} 爬回前高，用了 {mdd_all["days_trough_to_recover"]} 天</div>')
        else:
            sec.append(f'<div style="font-size:13px;color:#b45309">'
                       f'<b>至今没爬回前高</b>，从见顶到现在已经 {mdd_all["days_peak_to_trough"] + (mdd_all["pending_days"] or 0)} 天</div>')
        sec.append(f'<div style="font-size:15px;margin-top:18px;font-weight:600">'
                   f'随便哪天买入、持有一年，会经历多深的回撤？</div>')
        sec.append(gauge_band(r1["median"], r1["p90"], r1["p95"], r1["worst"], cuts=cuts))
        sec.append(f'<div style="font-size:12px;color:#6b7280;margin-top:8px">{CAMPS[camp]["desc"]}</div>')
        # 各期回撤事件
        if segs:
            rows = []
            for e in segs:
                rec = e["recovery_date"] or f"还没爬回（已 {e['pending_days']} 天）"
                rows.append(f'<div class="row"><div class="nm">{e["peak_date"]}</div>'
                            f'<div class="bar"><i style="width:{min(abs(e["mdd"])/max(abs(s["mdd"]) for s in segs)*100,100):.0f}%;'
                            f'background:{"#dc2626" if abs(e["mdd"])>0.4 else "#f59e0b"}"></i></div>'
                            f'<div class="vl">亏 {abs(e["mdd"]):.0%}</div>'
                            f'<div style="font-size:11px;color:#6b7280;width:190px;flex:none">'
                            f'爬回：{html_esc(rec)}</div></div>')
            sec.append(f'<div style="margin-top:20px;font-size:14px;font-weight:600">历史上每一次大跌</div>'
                       f'<div class="rows">{"".join(rows)}</div>')
        sec.append('</div>')
        sections.append("".join(sec))

    # M1 分布
    if roll1:
        rr = nav.rolling_returns(1.0)
        sec = ['<div class="card"><h2>稳不稳（看分布，不看单点年化）</h2>']
        sec.append(rolling_hist(rr))
        if roll3:
            sec.append(f'<div style="font-size:13px;color:#4b5563;margin-top:12px">'
                       f'如果持有 3 年：最惨 {roll3["worst"]:+.0%}，中位数 {roll3["median"]:+.0%}，'
                       f'不亏钱概率 {roll3["positive_prob"]:.0%}</div>')
        # 年度收益
        yr_rows = []
        yrs = sorted(yearly)
        mx = max(abs(v) for v in yearly.values()) or 1
        for y in yrs:
            v = yearly[y]
            tag = ""
            if y == nav.start.year:
                tag = "（不完整年，自成立日算起）"
            elif y == nav.end.year:
                tag = "（年初至今）"
            col = "#16a34a" if v >= 0 else "#dc2626"
            w = abs(v) / mx * 50
            left = 50 if v >= 0 else 50 - w
            yr_rows.append(f'<div class="row"><div class="nm">{y}</div>'
                           f'<div class="bar" style="background:#f1f5f9">'
                           f'<i style="position:absolute;left:{left:.1f}%;width:{w:.1f}%;background:{col}"></i></div>'
                           f'<div class="vl">{v:+.1%}<span style="font-size:10px;color:#6b7280">{tag}</span></div></div>')
        sec.append(f'<div style="margin-top:18px;font-size:14px;font-weight:600">每年的赚亏</div>'
                   f'<div class="rows">{"".join(yr_rows)}</div>')
        sec.append('</div>')
        sections.append("".join(sec))

    # M3 持仓
    t = m3["tables"]
    if t.get("top10"):
        sec = ['<div class="card"><h2>钱压在哪些股票上</h2>']
        sec.append(bar_rows(t["top10"], key_name="name", key_value="weight",
                            tags_key="change", max_items=10))
        if t.get("industries"):
            sec.append('<div style="margin-top:20px;font-size:14px;font-weight:600">行业分布</div>')
            sec.append(bar_rows(t["industries"], key_name="industry", key_value="weight",
                                max_items=8, color="#7c3aed"))
        sec.append('</div>')
        sections.append("".join(sec))

    # 主题变化
    if t.get("theme_history"):
        sec = ['<div class="card"><h2>它押的主题是怎么变的（看方向有没有漂）</h2>']
        sec.append(stack_rows(t["theme_history"]))
        sec.append('</div>')
        sections.append("".join(sec))

    # M3 判断
    judged = [m for m in m3["metrics"] if m.get("verdict")]
    if judged:
        sec = ['<div class="card"><h2>持仓判断</h2>']
        for m in judged:
            lvl = {"🟢": "ok", "🟡": "warn", "🔴": "bad"}.get(m["verdict"], "ok")
            sec.append(verdict_box(f'<b>{m["verdict"]} {m["label"]}：{m["human"]}</b>'
                                   f'<br>{html_esc(m.get("narrative") or "")}', lvl))
        sec.append('</div>')
        sections.append("".join(sec))

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"fund_{code}.html")
    html_doc = render(
        title=f'{ident["name"]}（{code}）',
        subtitle=f'{ident["category"]}　持仓报告期 {m3["report_date"]}　'
                 f'净值 {nav.n} 个交易日（{nav.start} ~ {nav.end}）',
        headline=f'一句话：{headline}',
        sections=sections,
        fingerprints=[fp_id, fp_nav] + m3.get("fingerprints", []),
        gaps=m3.get("gaps"),
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return path


def html_esc(s):
    import html as _h
    return _h.escape(str(s))


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    out = "/tmp/out"
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    p = build(code, out)
    print("生成:", p, os.path.getsize(p), "字节")
