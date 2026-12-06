#!/usr/bin/env python3
"""modules/m1_vs_benchmark.py — 主动基金 vs 指数：打不过指数就没有存在意义

子皓 2026-12：
  「硬基础条件是沪深300。假如他偏中盘的话，应该跟中证500比。假如站在5年
   甚至8年的维度，他打不过沪深300，年化回报、夏普率、最大回撤都打不过，
   性价比上不如沪深300，那这个基金经理遵循自己的投资逻辑其实也是没有意义的。
   为什么不买指数呢？为什么要买呢？」

三个口径同时比，缺一不可：
  ① 价格指数（sh000300 / sh000905）—— 教科书口径，但**不含分红**，会低估指数
  ② 真实指数基金（110020 沪深300ETF联接A）—— 含分红再投、扣掉管理费，
     就是「你实际能买到的沪深300」，这是最公允的一把尺子
  ③ 基金自己选的对标（按它的实际风格暴露自动选 300 还是 500）

判定：年化 / 夏普 / 最大回撤 三项里
  - 全不如 → 🔴 无意义（买指数更好）
  - 有输有赢 → 🟡
  - 全胜 → 🟢
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/root/zach-skills/data-source-router")

from lib.nav import NavSeries                       # noqa: E402
from lib.ttfund import nav_items                   # noqa: E402

RF = 0.02            # 无风险利率，用于夏普
INDEXES = {
    "沪深300": "sh000300",
    "中证500": "sh000905",
}
REAL_PROXY = {"沪深300": "110020"}                 # 真实指数基金：沪深300ETF联接A


def _index_series(symbol, count=2000):
    import data_router as R
    r = R.achieve("kline", symbol=symbol, count=count)
    if not r.ok:
        return None, f"取数失败:{r.reason}"
    rows = R.fetch_detail(r.data_ref) or []
    if len(rows) < 100:
        return None, f"只有 {len(rows)} 条"
    from datetime import date
    ds, vs = [], []
    for x in rows:
        try:
            ds.append(date.fromisoformat(x["date"]))
            vs.append(float(x["close"]))
        except (KeyError, ValueError):
            continue
    return NavSeries(ds, vs), None


def _metrics(nav, years):
    """统一口径：年化 / 波动 / 最大回撤 / 夏普（三年期与全期都算）"""
    sub = nav if years is None else nav.window(years)
    if sub is None:
        return None
    c = sub.cagr(None)
    v = sub.volatility(None)
    m = sub.max_drawdown(None)
    return {
        "years": round((sub.end - sub.start).days / 365.25, 2),
        "cagr": c,
        "vol": v,
        "mdd": m["mdd"] if m else None,
        "sharpe": ((c - RF) / v) if (c is not None and v) else None,
        "start": sub.start.isoformat(), "end": sub.end.isoformat(),
    }


def _cmp(fund, bench):
    """逐项比较，返回 赢/输 及差值"""
    if not fund or not bench:
        return None
    out = {}
    for k, better_high in (("cagr", True), ("sharpe", True), ("mdd", True), ("vol", False)):
        a, b = fund.get(k), bench.get(k)
        if a is None or b is None:
            out[k] = {"fund": a, "bench": b, "win": None}
            continue
        win = (a > b) if better_high else (a < b)
        out[k] = {"fund": a, "bench": b, "win": win, "diff": a - b}
    return out


def run(code, windows=(3, 5, None)):
    items, prof, fp = nav_items(code)
    fund = NavSeries.from_items(items)
    name = prof.get("fund_name") or code

    benches, gaps = {}, []
    for bname, sym in INDEXES.items():
        s, err = _index_series(sym)
        if s is None:
            gaps.append(f"{bname} 价格指数：{err}")
            continue
        benches[bname + "（价格指数）"] = s
        proxy = REAL_PROXY.get(bname)
        if proxy:
            try:
                pitems, pprof, _ = nav_items(proxy)
                benches[bname + "（真实指数基金）"] = NavSeries.from_items(pitems)
            except Exception as e:  # noqa: BLE001
                gaps.append(f"{bname} 真实指数基金({proxy})：{type(e).__name__}")

    table = {}
    for label, bench in benches.items():
        table[label] = {}
        for w in windows:
            f = _metrics(fund, w)
            b = _metrics(bench, w)
            table[label][f"{w}年" if w else "全程"] = _cmp(f, b)

    # 判定：用真实指数基金、按 5 年与全程两个维度
    verdicts = []
    real = [k for k in table if "真实指数基金" in k]
    for label in real:
        for wn in ("5年", "全程"):
            cell = table[label].get(wn)
            if not cell:
                continue
            wins = [cell[k]["win"] for k in ("cagr", "sharpe", "mdd") if cell[k].get("win") is not None]
            if not wins:
                continue
            n_win = sum(1 for x in wins if x)
            if n_win == 0:
                verdicts.append({
                    "level": "🔴", "label": label, "window": wn,
                    "text": f"近{wn}里，年化收益/夏普/最大回撤三项**全都不如**{label}。"
                            f"那就没有任何理由买这只主动基金——买指数更省心、更便宜、还更好。"})
            elif n_win == len(wins):
                verdicts.append({
                    "level": "🟢", "label": label, "window": wn,
                    "text": f"近{wn}里三项**全部优于**{label}，主动管理确实创造了价值。"})
            else:
                verdicts.append({
                    "level": "🟡", "label": label, "window": wn,
                    "text": f"近{wn}里 {n_win}/{len(wins)} 项优于{label}，有赢有输。"})

    return {"module": "M1-benchmark", "code": code, "name": name,
            "windows": windows, "table": table, "verdicts": verdicts,
            "gaps": gaps, "fingerprints": [fp]}


def _fmt(v, kind):
    if v is None:
        return "—"
    if kind in ("cagr", "mdd", "vol"):
        return f"{v:+.1%}" if kind == "cagr" else f"{v:.1%}"
    return f"{v:.2f}"


def print_human(res):
    print(f"■ {res['name']}（{res['code']}）vs 指数　诚实对比\n")
    for label, wins in res["table"].items():
        print(f"── {label} ──")
        print(f"   {'区间':<6}{'':2}{'年化':>10}{'夏普':>9}{'最大回撤':>11}{'波动':>9}")
        for wn, cell in wins.items():
            if not cell:
                continue
            f, b = cell["cagr"]["fund"], cell["cagr"]["bench"]
            row = f"   {wn:<6} 基金 "
            row += f"{_fmt(f,'cagr'):>9}" if f is not None else "        —"
            row += f"{_fmt(cell['sharpe']['fund'],'sharpe'):>9}"
            row += f"{_fmt(cell['mdd']['fund'],'mdd'):>11}"
            row += f"{_fmt(cell['vol']['fund'],'vol'):>9}"
            print(row)
            row2 = f"   {'':<6} 对照 "
            row2 += f"{_fmt(b,'cagr'):>9}" if b is not None else "        —"
            row2 += f"{_fmt(cell['sharpe']['bench'],'sharpe'):>9}"
            row2 += f"{_fmt(cell['mdd']['bench'],'mdd'):>11}"
            row2 += f"{_fmt(cell['vol']['bench'],'vol'):>9}"
            print(row2)
            marks = []
            for k, cn in (("cagr", "年化"), ("sharpe", "夏普"), ("mdd", "回撤")):
                w = cell[k].get("win")
                marks.append(f"{cn}{'✓' if w else '✗' if w is not None else '?'}")
            print(f"   {'':<6} 结果 " + "  ".join(marks))
        print()
    for v in res["verdicts"]:
        print(f"  {v['level']} [{v['label']} / {v['window']}] {v['text'].replace('**','')}")
    if res["gaps"]:
        print("\n  ⚠️ 缺口：")
        for g in res["gaps"]:
            print("   -", g)


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    print_human(run(code))
