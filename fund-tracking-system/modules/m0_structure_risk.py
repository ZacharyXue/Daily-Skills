#!/usr/bin/env python3
"""modules/m0_structure_risk.py — 结构风险提前预判（子皓 2026-12 两条硬信号）

子皓原话：
  「怎么能够提前预判到呢？①规模过大 ②业绩中间有一段时间特别特别好」

① 规模过大 → 量化成「流动性约束」：
   单个基金规模 × 单股上限 = 单只股票要装多少钱，
   再对比这只股票每天能成交多少 → 算出要多少个交易日才能建/清仓。
   他的原话：「假如他连中证500都买不到，这个受限就太大了，规模真应该直接排除」。

② 业绩某段特别好 → 量化成「极致度」：
   他的原话：「把一个风格做到极致，风格一切换，摔的肯定很重很惨。
   真正成熟的选手一定带有风格倾向，但他一定有风控。这个一看就像没有风控的」。
   判据：**剔除最好的一年之后还剩多少** —— 如果去掉最好的那年就变成亏的，
   说明整个成绩单压在一次成功上，那不是能力是赌对了。

用法：python3 modules/m0_structure_risk.py 005827
"""
from __future__ import annotations

import os
import statistics
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/root/zach-skills/data-source-router")

from lib.nav import NavSeries                                    # noqa: E402
from lib.ttfund import base_infos, nav_items, trend_by_period, to_float  # noqa: E402

# 判定线（可按子皓偏好调）
DAYS_WARN = 10          # 一次换手需要 >10 个交易日 → 明显受限
DAYS_BAD = 30           # >30 个交易日 → 基本失去灵活性
CAPTURE_RATIO = 0.20    # 实操上基金最多吃掉某只股票日均成交额的 20%


def _market_symbol(code):
    """A股/港股行情代码。⚠️ 港股必须 hk 前缀：00883→hk00883，写成 sz00883 必失败"""
    c = str(code).strip()
    if not c.isdigit():
        return c
    if len(c) == 5:                       # 港股 5 位
        return "hk" + c
    if c.startswith(("6", "9")):
        return "sh" + c
    if c.startswith(("4", "8")):          # 北交所
        return "bj" + c
    return "sz" + c


def _daily_turnover(code, days=60, tries=3):
    """个股近 N 日的日均成交额（元）。腾讯K线 volume 单位=手(100股)

    ⚠️ 批量拉十只票时腾讯会偶发返回空序列（不是代码错），必须重试 + 间隔，
    否则一半股票静默缺失，流动性结论就只剩一只票支撑。
    """
    import time
    import data_router as R
    sym = _market_symbol(code)
    rows, last_err = [], None
    for i in range(tries):
        try:
            r = R.achieve("kline", symbol=sym, count=days)
            if r.ok:
                rows = R.fetch_detail(r.data_ref) or []
                if len(rows) >= 10:
                    break
            last_err = getattr(r, "reason", "空序列")
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}"
        time.sleep(3.0 * (i + 1))   # 腾讯限速 ≤1 req/s，间隔给足，否则会被打进 24h 冷却
    try:
        if len(rows) < 10:
            return None, f"K线取数失败:{last_err}"
        vals = []
        # ⚠️ 成交额单位坑（实测）：A股 volume 单位是「手」(×100股)，
        # 港股 volume 单位就是「股」。港股也 ×100 会把成交额放大 100 倍
        # （腾讯算成 8296 亿/天，实际 60-80 亿），流动性结论直接失效。
        lot = 1 if sym.startswith("hk") else 100
        for x in rows:
            try:
                vals.append(float(x["volume"]) * lot * float(x["close"]))
            except (KeyError, TypeError, ValueError):
                continue
        if not vals:
            return None, "成交额算不出"
        return statistics.median(vals), None      # 用中位数，避开极端放量日
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}"


def run(code):
    d, _ = base_infos(code)
    items, prof, _ = nav_items(code)
    nav = NavSeries.from_items(items)
    ci = d["expansion"].get("comprehensive_info") or {}
    fh = ci.get("fund_profile_holdings") or {}
    fa = ci.get("fund_profile_archive") or {}

    # ---- 规模：当前 vs 峰值 ----
    rows = trend_by_period(fa.get("asset_scale_history") or [], n=60)
    scale_hist = []
    for r in rows:
        v = to_float(r.get("NETNAV"))
        if v:
            scale_hist.append({"date": r.get("FSRQ"), "yi": v / 1e8})   # 亿元
    cur_scale = scale_hist[-1]["yi"] if scale_hist else None
    peak = max(scale_hist, key=lambda x: x["yi"]) if scale_hist else None

    out = {"module": "M0-structure", "code": code,
           "name": prof.get("fund_name") or code,
           "scale": {"current_yi": cur_scale, "peak_yi": peak["yi"] if peak else None,
                     "peak_date": peak["date"] if peak else None,
                     "history": scale_hist},
           "liquidity": [], "extreme": None, "verdicts": [], "gaps": []}

    # ---- ① 流动性约束：拿峰值规模和当前规模各算一遍 ----
    stk = (fh.get("heavyweight_position_latest") or {}).get("fundStocks") or []
    if stk and peak:
        for s in stk[:10]:
            time.sleep(1.5)                     # 合规：单域名 ≤1 req/s
            code_s = s.get("GPDM")
            w = to_float(s.get("JZBL"))
            if not code_s or w is None:
                continue
            adv, err = _daily_turnover(code_s)
            if adv is None or adv <= 0:
                out["gaps"].append(f"{s.get('GPJC')}({code_s}) 成交额算不出：{err}")
                continue
            wfrac = w / 100
            row = {"name": s.get("GPJC"), "code": code_s, "weight": wfrac,
                   "adv_yi": adv / 1e8}
            for tag, scale_yi in (("at_peak", peak["yi"]), ("now", cur_scale)):
                if not scale_yi:
                    continue
                hold_yi = scale_yi * wfrac
                raw_days = hold_yi / (adv / 1e8)
                real_days = raw_days / CAPTURE_RATIO
                row[f"{tag}_hold_yi"] = hold_yi
                row[f"{tag}_days_raw"] = raw_days
                row[f"{tag}_days_real"] = real_days
            out["liquidity"].append(row)

    if out["liquidity"]:
        worst_peak = max(out["liquidity"], key=lambda r: r.get("at_peak_days_real") or 0)
        worst_now = max(out["liquidity"], key=lambda r: r.get("now_days_real") or 0)
        out["liquidity_worst_peak"] = worst_peak
        out["liquidity_worst_now"] = worst_now
        dp = worst_peak.get("at_peak_days_real") or 0
        dn = worst_now.get("now_days_real") or 0
        if dp >= DAYS_BAD:
            out["verdicts"].append({
                "level": "🔴", "title": "规模过大（按峰值算）",
                "text": f"按 {peak['yi']:.0f} 亿的峰值规模，光是清掉「{worst_peak['name']}」"
                        f"这一只就要 {dp:.0f} 个交易日（按每天最多吃掉它日均成交额的 "
                        f"{CAPTURE_RATIO:.0%} 算）。规模大到这个程度，他根本没能力主动调仓。"})
        elif dp >= DAYS_WARN:
            out["verdicts"].append({
                "level": "🟡", "title": "规模偏大（按峰值算）",
                "text": f"峰值 {peak['yi']:.0f} 亿时，清掉「{worst_peak['name']}」需要约 "
                        f"{dp:.0f} 个交易日，调仓会有明显冲击成本。"})
        out["verdicts"].append({
            "level": "🟢" if dn < DAYS_WARN else "🟡",
            "title": "当前规模下的流动性",
            "text": f"按现在 {cur_scale:.0f} 亿，最难的一只「{worst_now['name']}」"
                    f"清仓约 {dn:.0f} 个交易日"
                    + ("——规模已经缩到能动了" if dn < DAYS_WARN else "——仍然偏重")})

    # ---- ② 极致度：剔除最好一年还剩多少 ----
    yearly = nav.yearly_returns()
    # 去掉不完整年份（首年、当年）
    full = {y: v for y, v in yearly.items() if y != nav.start.year and y != nav.end.year}
    if len(full) >= 4:
        yrs = sorted(full)
        best_y = max(full, key=lambda y: full[y])
        best = full[best_y]
        without_best = {y: v for y, v in full.items() if y != best_y}
        cum_all = float(np.prod([1 + v for v in full.values()]) - 1)
        cum_wo = float(np.prod([1 + v for v in without_best.values()]) - 1)
        n_wo = len(without_best)
        cagr_wo = (1 + cum_wo) ** (1 / n_wo) - 1 if cum_wo > -1 else None
        # 剔除后重算：把那一年当作等于大盘（中性化），看还剩多少
        out["extreme"] = {
            "best_year": best_y, "best_return": best,
            "years": len(full),
            "cum_all": cum_all, "cum_without_best": cum_wo,
            "cagr_without_best": cagr_wo,
            "share_from_best": (best / cum_all) if cum_all not in (0, None) else None,
            "yearly": full,
        }
        if cum_wo < 0:
            out["verdicts"].append({
                "level": "🔴", "title": "成绩单压在一次成功上",
                "text": f"{best_y} 年一年赚了 {best:+.0%}，但**把它剔掉之后，剩下的 "
                        f"{n_wo} 年累计是 {cum_wo:+.0%}**。这不是稳定的能力，"
                        f"是一次赌对——风格一换就会摔得很重。"})
        elif cagr_wo is not None and cagr_wo < 0.03:
            out["verdicts"].append({
                "level": "🟡", "title": "高度依赖最好的一年",
                "text": f"剔掉 {best_y} 年（{best:+.0%}）后，剩下 {n_wo} 年平均每年只有 "
                        f"{cagr_wo:+.1%}，几乎撑不起长期回报。"})
        else:
            out["verdicts"].append({
                "level": "🟢", "title": "不是靠单一年份",
                "text": f"即便剔掉最好的 {best_y} 年（{best:+.0%}），剩下 {n_wo} 年"
                        f"平均每年仍有 {cagr_wo:+.1%}，成绩分布不只靠一次。"})
    else:
        out["gaps"].append("完整年份不足 4 年，无法判断是否依赖单一年份")

    return out


def print_human(res):
    print(f"■ {res['name']}（{res['code']}）结构风险体检\n")
    s = res["scale"]
    if s["peak_yi"]:
        print(f"  规模：现在 {s['current_yi']:.0f} 亿　峰值 {s['peak_yi']:.0f} 亿（{s['peak_date']}）"
              f"　距峰值 {s['current_yi']/s['peak_yi']-1:+.0%}")
    for v in res["verdicts"]:
        print(f"\n  {v['level']} 【{v['title']}】")
        print(f"     {v['text'].replace('**','')}")
    if res["liquidity"]:
        print("\n  前十大每只股票，清仓要几个交易日（按每天最多吃它日均成交额的 20%）：")
        print(f"     {'股票':<8}{'占比':>7}{'日均成交':>10}{'峰值规模时':>12}{'现在':>10}")
        for r in res["liquidity"]:
            print(f"     {r['name']:<8}{r['weight']:>7.2%}{r['adv_yi']:>9.1f}亿"
                  f"{r.get('at_peak_days_real',0):>11.0f}天{r.get('now_days_real',0):>9.0f}天")
    e = res["extreme"]
    if e:
        print(f"\n  成绩单分布（完整年份 {e['years']} 个）：")
        for y in sorted(e["yearly"]):
            mark = "  ← 最好的一年" if y == e["best_year"] else ""
            print(f"     {y}: {e['yearly'][y]:+7.1%}{mark}")
        print(f"     全部累计 {e['cum_all']:+.1%}　"
              f"剔掉最好一年后累计 {e['cum_without_best']:+.1%}"
              + (f"（年均 {e['cagr_without_best']:+.1%}）" if e['cagr_without_best'] is not None else ""))
    if res["gaps"]:
        print("\n  ⚠️ 缺口：")
        for g in res["gaps"]:
            print("   -", g)


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    print_human(run(code))
