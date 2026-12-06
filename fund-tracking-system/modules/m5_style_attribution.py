#!/usr/bin/env python3
"""modules/m5_style_attribution.py — 风格归因：他赚的是认知的钱，还是风格的钱？

子皓 2026-12：「投资认知这里也需要看市场风格，是不是只是运气好。」

核心思路：把基金的涨跌，拿几只"纯风格"指数去解释。
  - 如果大部分涨跌能被某个风格指数解释掉（R² 高）→ 它本质上是那个风格的搬运工，
    超额来自"押对了风格"，不是选股能力。
  - 解释不掉的部分（残差）里，稳定为正的那块才是真本事（alpha）。

常用手法在这里叫：
  涨跌有多少能被风格解释 = R²（人话：「它像一只 XX 指数基金到什么程度」）
  解释不掉的年化部分     = alpha（人话：「真正靠自己本事赚的」）
  对某个风格的敏感度     = 暴露（人话：「这个风格动 1%，它动几%」）

输出人话，不出现 R²/alpha/beta 原词（放折叠区里）。
"""
from __future__ import annotations

import os
import sys
from datetime import date

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/root/zach-skills/data-source-router")

from lib.nav import NavSeries  # noqa: E402
from lib.ttfund import nav_items  # noqa: E402

# 风格/行业"标尺"：每只都是某个单一维度的纯暴露
YARDSTICKS = {
    "沪深300": ("sh000300", "A股大盘（最常见的基准）"),
    "中证1000": ("sh000852", "A股小盘"),
    "国证成长": ("sz399370", "成长风格"),
    "国证价值": ("sz399371", "价值风格"),
    "中证消费": ("sh000932", "消费行业"),   # ⚠️ 中证指数走 sh 前缀；
    "中证白酒": ("sz399997", "白酒行业（最细的一条）"),  # sz000932 只有 640 条残缺数据
    "恒生指数": ("hkHSI", "港股整体（这只基金持腾讯/阿里/中海油，不控港股会把港股超额误当本事）"),
}


def _weekly_from_kline(rows):
    """指数日线 → 周收益 {iso_week: ret}"""
    out, last = {}, {}
    for r in rows:
        try:
            d = date.fromisoformat(r["date"])
            c = float(r["close"])
        except (KeyError, ValueError, TypeError):
            continue
        y, w, _ = d.isocalendar()
        out.setdefault((y, w), None)
        last[(y, w)] = (d, c)
    # 保持有序
    weeks = sorted(last)
    res = {}
    for i in range(1, len(weeks)):
        k0, k1 = weeks[i - 1], weeks[i]
        c0, c1 = last[k0][1], last[k1][1]
        if c0 > 0:
            res[k1] = c1 / c0 - 1
    return res


def _weekly_from_nav(nav: NavSeries):
    res = {}
    for i in range(1, nav.n):
        d = nav.dates[i]
        y, w, _ = d.isocalendar()
        prev = nav.ljjz[i - 1]
        if prev > 0:
            res[(y, w)] = res.get((y, w), 1.0) * (nav.ljjz[i] / prev)
    return {k: v - 1 for k, v in res.items()}


def _pearson(a, b):
    if len(a) < 3:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0 or vb <= 0:
        return None
    return sum((a[i] - ma) * (b[i] - mb) for i in range(len(a))) / (va ** 0.5 * vb ** 0.5)


def fetch_yardsticks(weeks_back=260, days=None):
    """从 data-source-router 拉各标尺指数日线（失败单个不影响整体）

    ⚠️ days 必须覆盖基金成立以来的全程，否则分年度归因会把「指数还没数据」
    的那几个月直接丢掉。踩过：005827 的 2019 年只从 2 月开始有指数数据，
    1 月收益被丢，导致 2019 年算成 +18%（真实 +55%）。
    """
    import data_router as R
    if days is None:
        days = weeks_back * 7 + 30
    out, fails = {}, []
    for name, (sym, desc) in YARDSTICKS.items():
        try:
            r = R.achieve("kline", symbol=sym, count=days)
            if not r.ok:
                fails.append(f"{name}({sym}) 取数失败：{r.reason}")
                continue
            rows = R.fetch_detail(r.data_ref)
            if not rows:
                fails.append(f"{name}({sym}) 返回空")
                continue
            out[name] = {"weekly": _weekly_from_kline(rows), "symbol": sym, "desc": desc}
        except Exception as e:  # noqa: BLE001
            fails.append(f"{name}({sym}) 异常：{type(e).__name__}")
    return out, fails


def annual_attribution(fund_w, yards, years=None):
    """分年度做归因：每年单独回归，看 alpha 是否稳定

    子皓要的是「是不是只是运气好」。单看整段 alpha 不够 —— 整段平均会把
    「风格好的年份赢 + 风格差的年份输」平掉，看起来像没本事，但其实可能是
    「纯风格暴露」。分年拆开才能看出：他有没有在风格不利的年份也赢。

    因子用 沪深300 + 白酒超额（2 因子，52 周/年 的样本量够稳）。
    """
    if "沪深300" not in yards or "中证白酒" not in yards:
        return None
    dow, wht = yards["沪深300"]["weekly"], yards["中证白酒"]["weekly"]
    hk = (yards.get("恒生指数") or {}).get("weekly") or {}
    by_year = {}
    for k, v in fund_w.items():
        y = k[0]
        # ⚠️ 别写成 `if y in dow`——dow 的键是 (年, 周) 元组，用年份去查永远 False
        if k in dow and k in wht:
            by_year.setdefault(y, []).append((k, v))
    out = []
    for y in sorted(by_year):
        if years and y not in years:
            continue
        rows = by_year[y]
        if len(rows) < 30:
            continue
        has_hk = all(k in hk for k in [k for k, _ in rows])
        ks = [k for k, _ in rows]
        yy = np.array([v for _, v in rows])
        mk = np.array([dow[k] for k in ks])
        wt = np.array([wht[k] for k in ks]) - mk      # 白酒相对大盘的超额
        cols = [np.ones(len(ks)), mk, wt]
        if has_hk:
            cols.append(np.array([hk[k] for k in ks]) - mk)   # 港股相对A股的超额
        X = np.column_stack(cols)
        coef, *_ = np.linalg.lstsq(X, yy, rcond=None)
        pred = X @ coef
        ss_res = float(((yy - pred) ** 2).sum())
        ss_tot = float(((yy - yy.mean()) ** 2).sum())
        out.append({
            "year": y,
            "weeks": len(ks),
            "fund_return": float((1 + yy).prod() - 1),
            "market_return": float((1 + mk).prod() - 1),
            "baijiu_excess": float((1 + np.array([wht[k] for k in ks])).prod() - 1)
                             - float((1 + mk).prod() - 1),
            "style_explained": 1 - ss_res / ss_tot if ss_tot > 0 else None,
            "alpha_annual": float(coef[0]) * 52,
            "loading_market": float(coef[1]),
            "loading_baijiu": float(coef[2]),
            "loading_hk": float(coef[3]) if has_hk else None,
        })
    return out


def run(code, *, weeks_back=260, name=None):
    items, prof, fp = nav_items(code)
    nav = NavSeries.from_items(items)
    fund_w = _weekly_from_nav(nav)

    # 指数历史要覆盖基金全程（+60天缓冲），否则早年月份会被静默丢掉
    span_days = (nav.end - nav.start).days + 60
    yards, fails = fetch_yardsticks(weeks_back, days=max(span_days, weeks_back * 7 + 30))

    # 只保留重叠周
    def common_weeks(other):
        return sorted(set(fund_w) & set(other))[-weeks_back:]

    results = []
    for yname, y in yards.items():
        ks = common_weeks(y["weekly"])
        if len(ks) < 40:
            continue
        f = [fund_w[k] for k in ks]
        g = [y["weekly"][k] for k in ks]
        r = _pearson(f, g)
        if r is None:
            continue
        results.append({"yardstick": yname, "desc": y["desc"], "corr": r,
                        "r2": r * r, "weeks": len(ks), "keys": ks})
    results.sort(key=lambda x: -x["r2"])

    out = {
        "module": "M5",
        "code": code,
        "name": name or prof.get("fund_name") or code,
        "weeks_analyzed": None,
        "yardsticks": results,
        "gaps": fails,
        "fingerprints": [fp],
        "decomposition": None,
        "verdict": None,
    }
    if not results:
        out["gaps"].append("没有任何标尺指数与基金有足够重叠周，无法做归因")
        return out

    best = results[0]
    out["weeks_analyzed"] = best["weeks"]
    out["best_match"] = best

    # ---- 多元分解：把所有标尺一起放进回归，看谁真的在起作用 ----
    # 因子设计：大盘 / 小盘-大盘 / 成长-价值 / 消费-大盘
    try:
        avail = {r["yardstick"]: r["keys"] for r in results}
        need = ["沪深300", "中证1000", "国证成长", "国证价值", "中证消费", "恒生指数"]
        if all(k in avail for k in need):
            ks = sorted(set.intersection(*[set(v) for v in avail.values()]))[-weeks_back:]
            if len(ks) >= 60:
                y = np.array([fund_w[k] for k in ks])
                mkt = np.array([yards["沪深300"]["weekly"][k] for k in ks])
                small = np.array([yards["中证1000"]["weekly"][k] for k in ks])
                growth = np.array([yards["国证成长"]["weekly"][k] for k in ks])
                value = np.array([yards["国证价值"]["weekly"][k] for k in ks])
                cons = np.array([yards["中证消费"]["weekly"][k] for k in ks])
                hkv = np.array([yards["恒生指数"]["weekly"][k] for k in ks])
                X = np.column_stack([np.ones(len(ks)), mkt, small - mkt,
                                     growth - value, cons - mkt, hkv - mkt])
                coef, *_ = np.linalg.lstsq(X, y, rcond=None)
                pred = X @ coef
                ss_res = float(((y - pred) ** 2).sum())
                ss_tot = float(((y - y.mean()) ** 2).sum())
                r2 = 1 - ss_res / ss_tot if ss_tot > 0 else None
                out["decomposition"] = {
                    "weeks": len(ks),
                    "r2": r2,
                    "alpha_annual": float(coef[0]) * 52,
                    "loading_market": float(coef[1]),
                    "loading_small": float(coef[2]),
                    "loading_growth_value": float(coef[3]),
                    "loading_consumption": float(coef[4]),
                    "loading_hk": float(coef[5]),
                }
    except Exception as e:  # noqa: BLE001
        out["gaps"].append(f"多元分解失败：{type(e).__name__}: {e}")

    # ---- 人话结论（机械规则，不含主观推断） ----
    d = out["decomposition"]
    lines = []
    lines.append(f"把它的涨跌跟几只「纯风格标尺」比：最像的是「{best['yardstick']}」"
                 f"（{best['desc']}），像到 {best['r2']:.0%} 的程度")
    if d and d["r2"] is not None:
        if d["r2"] >= 0.80:
            lines.append(f"合起来看，它 {d['r2']:.0%} 的涨跌能被风格解释掉——"
                         f"**它赚的主要是「押对这个风格」的钱**")
        elif d["r2"] >= 0.60:
            lines.append(f"风格能解释 {d['r2']:.0%}，剩下一部分来自选股或别的因素")
        else:
            lines.append(f"风格只能解释 {d['r2']:.0%}，说明它的走法跟常见风格标尺都不太像")
        a = d["alpha_annual"]
        if a > 0.02:
            lines.append(f"扣掉风格之后，每年还有 {a:+.1%} 说明它确实有超额能力")
        elif a < -0.02:
            lines.append(f"扣掉风格之后每年是 {a:+.1%}——**它的风格暴露还吃掉了收益**")
        else:
            lines.append(f"扣掉风格之后每年 {a:+.1%}，基本等于零——**没有看到选股带来的超额**")
        if d["loading_small"] > 0.2:
            lines.append(f"它偏小盘（小盘动 1%，它多动 {d['loading_small']:.2f}%）")
        elif d["loading_small"] < -0.2:
            lines.append(f"它偏大盘（小盘动 1%，它反向动 {d['loading_small']:.2f}%）")
        if d["loading_growth_value"] > 0.2:
            lines.append(f"它偏成长（风格差动 1%，它多动 {d['loading_growth_value']:.2f}%）")
        elif d["loading_growth_value"] < -0.2:
            lines.append(f"它偏价值（风格差动 1%，它-{abs(d['loading_growth_value']):.2f}%）")
    out["annual"] = annual_attribution(fund_w, yards)
    if out["annual"]:
        pos = sum(1 for a in out["annual"] if (a["alpha_annual"] or 0) > 0)
        lines.append(f"分年度看，{len(out['annual'])} 个完整年份里有 **{pos} 年扣掉风格后为正**"
                     f"（各年明细见下）")
    out["verdict"] = lines
    return out


def print_human(res):
    print(f"■ {res['name']}（{res['code']}）风格归因　样本 {res.get('weeks_analyzed')} 周\n")
    if res.get("verdict"):
        for l in res["verdict"]:
            print("  " + l.replace("**", ""))
    print("\n  各标尺的「像」的程度：")
    for r in res["yardsticks"]:
        print(f"    {r['yardstick']:<8} 像到 {r['r2']:>5.0%}  （{r['desc']}，{r['weeks']} 周）")
    ann = res.get("annual")
    if ann:
        print("\n  哪年靠本事、哪年靠风格：")
        print("     年份   基金涨跌   大盘     白酒超额  对白酒敏感度  风格能解释  扣掉风格后")
        for a in ann:
            se = f"{a['style_explained']:.0%}" if a["style_explained"] is not None else "—"
            print(f"    {a['year']}  {a['fund_return']:>+7.1%}  {a['market_return']:>+7.1%}  "
                  f"{a['baijiu_excess']:>+8.1%}  {a['loading_baijiu']:>9.2f}  {se:>8}  {a['alpha_annual']:>+9.1%}")
    d = res.get("decomposition")
    if d:
        print("\n  【技术细节】多元分解：")
        print(f"    风格解释度 R² = {d['r2']:.4f}   alpha(年化) = {d['alpha_annual']:+.4%}")
        print(f"    loading: 大盘={d['loading_market']:.3f}  小盘={d['loading_small']:.3f}  "
              f"成长-价值={d['loading_growth_value']:.3f}  消费={d['loading_consumption']:.3f}")
    if res["gaps"]:
        print("\n  ⚠️ 数据缺口：")
        for g in res["gaps"]:
            print("    -", g)


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    print_human(run(code))
