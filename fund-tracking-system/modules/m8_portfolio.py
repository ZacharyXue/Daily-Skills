#!/usr/bin/env python3
"""modules/m8_portfolio.py — M8 组合层：这堆基金其实是几样东西

方法（沿用已验证的 two-layer 规则）：
- **主判 = 涨跌有多像**（周收益相关性）。单看前十大重叠会系统性低估：
  指数/宽基/增强基金前十大只覆盖 3%-60%，不同指数权重不同但涨跌几乎一样。
- **辅判 = 买了多少相同的东西**（前十大 Σmin）。只对主动基金选股重合有信息量。
- 两层冲突时以净值层为准。

输出「N 只基金 ≈ K 样东西」——结论要是判断，不是相关系数表。

人话口径（子皓 2026-12）：报告不许出现 r / Pearson / Σmin / beta 这些词。
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.nav import NavSeries  # noqa: E402
from lib.ttfund import base_infos, nav_items, to_float  # noqa: E402

# 阈值（固定，不许临时改口径）
SIM_VERY_HIGH = 0.97   # 几乎是同一个东西
SIM_SAME = 0.90        # 可以并成一簇
SIM_HIGH = 0.80
SIM_MID = 0.60
MIN_COMMON_WEEKS = 40


# ---------------- 周收益 ----------------
def weekly_returns(nav: NavSeries, weeks_back=156):
    """日涨跌 → 周收益（按 ISO 周）。用相邻累计净值的比值，避开分红除权。"""
    out = {}
    for i in range(1, nav.n):
        d0, v0 = nav.dates[i - 1], nav.ljjz[i - 1]
        d1, v1 = nav.dates[i], nav.ljjz[i]
        if v0 <= 0:
            continue
        y, w, _ = d1.isocalendar()
        key = (y, w)
        if key not in out:
            out[key] = 1.0
        # 只在同一周内累乘（跨周不混）
        y0, w0, _ = d0.isocalendar()
        if (y0, w0) == key:
            out[key] *= v1 / v0
        else:
            out[key] *= v1 / v0  # 跨周边界的收益归到新周
    return {k: v - 1 for k, v in out.items()}


def pearson(a, b):
    n = len(a)
    if n < 2:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0 or vb <= 0:
        return None
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    return cov / (va ** 0.5 * vb ** 0.5)


def corr_matrix(series: dict):
    """series: {code: {week_key: ret}} → {(a,b): (r, n_common)}"""
    out = {}
    codes = sorted(series)
    for i in range(len(codes)):
        for j in range(i + 1, len(codes)):
            a, b = codes[i], codes[j]
            common = sorted(set(series[a]) & set(series[b]))
            if len(common) < MIN_COMMON_WEEKS:
                out[(a, b)] = (None, len(common))
                continue
            xa = [series[a][k] for k in common]
            xb = [series[b][k] for k in common]
            out[(a, b)] = (pearson(xa, xb), len(common))
    return out


def cluster(series: dict, pairs: dict, threshold: float):
    """并查集聚类：涨跌像到一定程度就归成一组"""
    parent = {c: c for c in series}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for (a, b), (r, _n) in pairs.items():
        if r is not None and r >= threshold:
            union(a, b)
    groups = {}
    for c in series:
        groups.setdefault(find(c), []).append(c)
    return sorted(groups.values(), key=lambda g: -len(g))


def holdings_overlap(code_a, code_b, raw_dir=None):
    """前十大买了多少相同的东西：Σmin(占比)"""
    def top(code):
        d, _ = base_infos(code, raw_dir=raw_dir)
        fh = d["expansion"].get("comprehensive_info", {}).get("fund_profile_holdings") or {}
        stk = (fh.get("heavyweight_position_latest") or {}).get("fundStocks") or []
        return {s.get("GPDM"): (to_float(s.get("JZBL")) or 0) / 100
                for s in stk if s.get("GPDM")}

    ta, tb = top(code_a), top(code_b)
    common = set(ta) & set(tb)
    s_min = sum(min(ta[c], tb[c]) for c in common)
    return {"sum_min": s_min, "common_names": len(common),
            "names": sorted(common), "n_a": len(ta), "n_b": len(tb)}


def _label(r):
    if r is None:
        return "数据不足"
    if r >= SIM_VERY_HIGH:
        return "几乎就是同一个东西"
    if r >= SIM_SAME:
        return "涨跌基本同步，可算同一个东西"
    if r >= SIM_HIGH:
        return "高度同向"
    if r >= SIM_MID:
        return "中度相关"
    return "确实是两回事"


def run(codes, *, raw_dir=None, names=None):
    names = names or {}
    series, metas, gaps, fps = {}, {}, [], []

    for c in codes:
        try:
            items, prof, fp = nav_items(c, raw_dir=raw_dir)
            nav = NavSeries.from_items(items)
            if nav.n < 60:
                gaps.append(f"{c} 净值点太少({nav.n})，跳过")
                continue
            wr = weekly_returns(nav)
            if len(wr) < MIN_COMMON_WEEKS:
                gaps.append(f"{c} 共同周数不足({len(wr)})，跳过")
                continue
            series[c] = wr
            metas[c] = {"code": c,
                        "name": names.get(c) or prof.get("fund_name") or c,
                        "type": prof.get("fund_type"),
                        "weeks": len(wr),
                        "start": nav.start.isoformat(), "end": nav.end.isoformat(),
                        "fp": fp}
            fps.append(fp)
        except Exception as e:  # noqa: BLE001
            gaps.append(f"{c} 取数失败：{e}")

    if len(series) < 2:
        return {"module": "M8", "error": "有效基金不足 2 只", "gaps": gaps}

    pairs = corr_matrix(series)
    tiers = {t: cluster(series, pairs, t) for t in (SIM_SAME, SIM_HIGH, SIM_MID)}

    # 重复持有对（几乎同一个东西）
    dups = [{"a": a, "b": b, "r": r} for (a, b), (r, _n) in pairs.items()
            if r is not None and r >= SIM_VERY_HIGH]

    top_pairs = sorted([{"a": a, "b": b, "r": r, "n": n}
                        for (a, b), (r, n) in pairs.items() if r is not None],
                       key=lambda x: -x["r"])

    n = len(series)
    k = len(tiers[SIM_SAME])
    headline = f"{n} 只基金 ≈ {k} 样东西" + (
        f"（其中有 {len(dups)} 对几乎是同一个东西，留着没有分散意义）" if dups else "")

    return {
        "module": "M8",
        "n_funds": n,
        "independent_betas": k,
        "headline": headline,
        "funds": metas,
        "pairs": top_pairs,
        "duplicates": dups,
        "clusters": {
            "same_0.90": [[metas[c]["name"] for c in g] for g in tiers[SIM_SAME]],
            "high_0.80": [[metas[c]["name"] for c in g] for g in tiers[SIM_HIGH]],
            "mid_0.60": [[metas[c]["name"] for c in g] for g in tiers[SIM_MID]],
        },
        "gaps": gaps,
        "fingerprints": fps,
        "_series": series,
        "_metas": metas,
    }


def print_human(res):
    if res.get("error"):
        print("❌", res["error"], res.get("gaps"))
        return
    print(f"■ {res['headline']}\n")
    groups = res["clusters"]["same_0.90"]
    multi = [g for g in groups if len(g) > 1]
    single = [g for g in groups if len(g) == 1]
    if multi:
        print("  这几组内部的基金涨跌基本同步（买其中多只 = 重复）：")
        for i, g in enumerate(multi, 1):
            print(f"    第{i}组：{' ／ '.join(g)}")
    if single:
        print(f"  自成一路的（跟谁都不太像）：{' ／ '.join(g[0] for g in single)}")
    mid = res["clusters"]["mid_0.60"]
    if len(mid) > len(res["clusters"]["same_0.90"]):
        print("\n  放宽到「中度相关以上」才浮现的独立方向：")
        for g in mid:
            if len(g) <= 2:
                print(f"    · {' ／ '.join(g)}")
    if res["pairs"]:
        print("\n  涨跌最像的几对：")
        for p in res["pairs"][:5]:
            a = res["funds"][p["a"]]["name"]
            b = res["funds"][p["b"]]["name"]
            print(f"    {a} ↔ {b}：{p['r']:.3f}（{_label(p['r'])}，共同 {p['n']} 周）")
    if res["duplicates"]:
        print("\n  ⚠️ 几乎是同一个东西（留着=重复买）：")
        for d in res["duplicates"]:
            print(f"    {res['funds'][d['a']]['name']} ↔ {res['funds'][d['b']]['name']}：{d['r']:.3f}")
    if res["gaps"]:
        print("\n  ⚠️ 数据缺口：")
        for g in res["gaps"]:
            print("    -", g)


if __name__ == "__main__":
    codes = sys.argv[1:] or ["005827", "110020", "000478", "110027"]
    print_human(run(codes))
