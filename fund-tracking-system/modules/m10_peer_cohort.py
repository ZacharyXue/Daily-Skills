#!/usr/bin/env python3
"""modules/m10_peer_cohort.py — 横向对照：这是「风格/行业环境问题」还是「他个人的问题」

子皓 2026-12 提出（也是淘汰清单最大的空白）：
  「同期别的消费/质量基金是不是也这样？如果整个风格都垫底，那是风格问题不是个人问题。」
  这一步不做，所有「出局」结论都有「行业环境」这个替代解释。

怎么做（三层对照，缺一层就说不清）：
  ① 同行主动基金（同风格/同赛道）—— 代表「同样做这件事的人」
  ② 行业指数基金（食品饮料/白酒/主要消费）—— 代表「这条赛道的 beta」，
     不用价格指数：价格指数不含分红，拿它比会白送主动基金 2-3 个点
  ③ 宽基指数基金（沪深300ETF联接）—— 代表「什么都不做能拿到什么」

判定（三项都用近3年；5年作为稳健性旁证）：
  - 同行中位数 < 宽基，且 本基金 在同行里也在中位数以下
      → 🔴 双重落后：风格烂 + 他在烂风格里还更差。个人问题为主。
  - 同行中位数 < 宽基，但 本基金 ≥ 同行中位数
      → 🟡 主要是赛道 beta 崩了，不是他一个人的问题；但这个风格的主动基金整体
        不值得配（要配也是配行业指数，费率低）。
  - 同行中位数 ≥ 宽基，本基金 < 同行中位数
      → 🔴 同伴能跑出来他跑不出来 = 纯个人问题，最该淘汰的一类。
  - 同行中位数 ≥ 宽基，本基金 ≥ 同行中位数
      → 🟢 在这个赛道里他是合格的（是否值得买回到 R1 去判）。

口径铁律：
  - 只用累计净值（LJJZ）算，避免分红跳空
  - 每个成员的 code→name 都现场核对（nav profile 的 fund_name），对不上就标 gap，
    绝不用「原本以为的那只」的数据顶替
  - 数据拿不到就标缺口，不补值

用法：
    python3 modules/m10_peer_cohort.py 005827
    python3 modules/m10_peer_cohort.py 005827 --cohort consumption-quality
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/root/zach-skills/data-source-router")

from lib.nav import NavSeries          # noqa: E402
from lib.ttfund import nav_items       # noqa: E402

RF = 0.02
COHORT_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "references", "peer-cohorts.json")


def load_cohorts(path=COHORT_FILE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["cohorts"]


def _metrics(series, years):
    if series is None:
        return None
    sub = series.window(years)
    if sub is None or sub.n < 60:
        return None
    c, v, m = sub.cagr(None), sub.volatility(None), sub.max_drawdown(None)
    if c is None:
        return None
    return {"cagr": c, "vol": v, "mdd": m["mdd"] if m else None,
            "sharpe": ((c - RF) / v) if v else None,
            "span": round((sub.end - sub.start).days / 365.25, 2)}


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _pct_rank(xs, value):
    """value 在 xs 里的百分位（0=最差）"""
    xs = [x for x in xs if x is not None]
    if not xs or value is None:
        return None
    below = sum(1 for x in xs if x < value)
    return below / max(len(xs) - 1, 1)


def run(code="005827", cohort_key="consumption-quality", years=(3, 5)):
    cohorts = load_cohorts()
    if cohort_key not in cohorts:
        raise SystemExit(f"未知 cohort: {cohort_key}，可选 {list(cohorts)}")
    cohort = cohorts[cohort_key]

    rows, gaps = [], []
    for m in cohort["members"]:
        c = m["code"]
        try:
            items, prof, fp = nav_items(c, max_age_hours=24)
        except Exception as e:                      # noqa: BLE001
            gaps.append(f"{c} {m['name']}：净值取数失败（{type(e).__name__}）")
            continue
        series = NavSeries.from_items(items)
        real_name = prof.get("fund_name") or ""
        # 身份核对：名字对不上就不认这条数据（6 位码极易错一位）
        if real_name and m["name"][:4] not in real_name and real_name[:4] not in m["name"]:
            gaps.append(f"{c} 身份不符：期望「{m['name']}」，实际「{real_name}」→ 已剔除，不参与统计")
            continue
        rec = {"code": c, "name": real_name or m["name"], "role": m["role"], "tag": m.get("tag"),
               "metrics": {f"{y}y": _metrics(series, y) for y in years},
               "fingerprint": fp["sha256"][:12], "source_file": fp["path"]}
        missing = [f"近{y}年" for y in years if rec["metrics"].get(f"{y}y") is None]
        if missing:
            gaps.append(f"{c} {rec['name']}：{'、'.join(missing)}数据不足"
                        f"（净值起点 {series.start}），该区间不参与统计")
        rows.append(rec)

    anchor = next((r for r in rows if r["code"] == code), None)
    if anchor is None:
        raise SystemExit(f"锚点 {code} 的数据没拿到，无法对照。缺口：{gaps}")

    peers = [r for r in rows if r["role"] == "peer"]
    index_members = [r for r in rows if r["role"] == "index"]
    bench = next((r for r in rows if r["role"] == "bench"), None)

    analysis = {}
    for y in years:
        wn = f"{y}y"
        peer_vals = [r["metrics"][wn]["cagr"] for r in peers if r["metrics"].get(wn)]
        idx_vals = [r["metrics"][wn]["cagr"] for r in index_members if r["metrics"].get(wn)]
        bench_val = (bench["metrics"].get(wn) or {}).get("cagr") if bench else None
        a_val = (anchor["metrics"].get(wn) or {}).get("cagr")
        analysis[f"{y}年"] = {
            "window": y,
            "anchor_cagr": a_val,
            "peer_median": _median(peer_vals),
            "peer_n": len(peer_vals),
            "anchor_pct_in_peers": _pct_rank(peer_vals, a_val),
            "index_median": _median(idx_vals),
            "index_n": len(idx_vals),
            "bench_cagr": bench_val,
        }

    def verdict_for(label, a):
        pm, bm, ap = a["peer_median"], a["bench_cagr"], a["anchor_pct_in_peers"]
        if pm is None or bm is None or ap is None:
            return {"level": "⚪", "text": f"近{label}：数据不足（同行 {a['peer_n']} 只 / 宽基 "
                                           f"{'有' if bm is not None else '无'}），不做判断"}
        style_bad = pm < bm
        self_bad = ap < 0.5
        if style_bad and self_bad:
            return {"level": "🔴", "text": (f"近{label}：**双重落后**。同行中位数 {pm:+.1%} 已不如宽基 {bm:+.1%}"
                                            f"（这条赛道本身在输），而他还排在同行 {ap:.0%} 分位"
                                            " → 风格烂，他在烂风格里更差。个人问题为主。")}
        if style_bad and not self_bad:
            return {"level": "🟡", "text": (f"近{label}：**赛道问题**。同行中位数 {pm:+.1%} 不如宽基 {bm:+.1%}，"
                                            f"但他在同行里排 {ap:.0%} 分位（不比同伴差）→ 主要是行业 beta 崩了，"
                                            "不是他一个人的责任。结论：这个风格整体不值得配"
                                            "（真要配就买行业指数，费率低）。")}
        if (not style_bad) and self_bad:
            return {"level": "🔴", "text": (f"近{label}：**纯个人问题**。同行中位数 {pm:+.1%} 不输宽基 {bm:+.1%}，"
                                            f"说明这条路走得通；他却只排在同行 {ap:.0%} 分位"
                                            " → 同伴能跑出来他跑不出来。最该淘汰的一类。")}
        return {"level": "🟢", "text": (f"近{label}：在这个赛道里他是合格的。同行中位数 {pm:+.1%}，"
                                        f"他在同行 {ap:.0%} 分位。但『合格』不等于『值得买』——"
                                        "是否跑赢宽基要回到 R1 判。")}

    verdicts = [verdict_for(label, a) for label, a in analysis.items()]

    return {"module": "M10-peer-cohort", "code": code, "name": anchor["name"],
            "cohort": {"key": cohort_key, "label": cohort["label"], "why": cohort["why"]},
            "rows": rows, "analysis": analysis, "verdicts": verdicts, "gaps": gaps}


def print_human(res):
    print(f"\n■ {res['name']}（{res['code']}）横向对照：{res['cohort']['label']}")
    print(f"  {res['cohort']['why']}\n")
    print(f"  {'基金':<32}{'类型':<10}{'近3年':>9}{'近5年':>9}{'近3年夏普':>10}{'近3年回撤':>10}")
    order = {"anchor": 0, "peer": 1, "index": 2, "bench": 3}
    for r in sorted(res["rows"], key=lambda r: order.get(r["role"], 9)):
        m3 = r["metrics"].get("3y") or {}
        m5 = r["metrics"].get("5y") or {}
        c3 = f"{m3['cagr']:+.1%}" if m3.get("cagr") is not None else "—"
        c5 = f"{m5['cagr']:+.1%}" if m5.get("cagr") is not None else "—"
        sh = f"{m3['sharpe']:.2f}" if m3.get("sharpe") is not None else "—"
        dd = f"{m3['mdd']:.1%}" if m3.get("mdd") is not None else "—"
        mark = {"anchor": "★", "peer": " ", "index": "▤", "bench": "≡"}.get(r["role"], " ")
        print(f" {mark}{r['name'][:30]:<31}{r.get('tag') or '':<10}"
              f"{c3:>9}{c5:>9}{sh:>10}{dd:>10}")
    print()
    for wn, a in res["analysis"].items():
        ac = f"{a['anchor_cagr']:+.1%}" if a["anchor_cagr"] is not None else "—"
        pm = f"{a['peer_median']:+.1%}" if a["peer_median"] is not None else "—"
        im = f"{a['index_median']:+.1%}" if a["index_median"] is not None else "—"
        bm = f"{a['bench_cagr']:+.1%}" if a["bench_cagr"] is not None else "—"
        ap = f"{a['anchor_pct_in_peers']:.0%}" if a["anchor_pct_in_peers"] is not None else "—"
        print(f"  近{wn}：本基金 {ac}　同行中位数 {pm}（{a['peer_n']} 只）　"
              f"行业指数中位数 {im}（{a['index_n']} 只）　宽基 {bm}　→ 他在同行 {ap} 分位")
    print()
    for v in res["verdicts"]:
        print(f"  {v['level']} {v['text']}")
    if res["gaps"]:
        print("\n  ⚠️ 缺口：")
        for g in res["gaps"]:
            print("   -", g)


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    key = "consumption-quality"
    if "--cohort" in sys.argv:
        key = sys.argv[sys.argv.index("--cohort") + 1]
    print_human(run(code, key))
