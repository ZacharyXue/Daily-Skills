#!/usr/bin/env python3
"""modules/screener.py — 淘汰清单：把「什么基金该出局」固化成机器能判的规则

子皓 2026-12 要求：「要有一个淘汰清单的，这个是必须的」
              「把这个流程比对，能够筛出来这种风险基金」

设计原则：
1. **一级是硬否决（R）**：触发任何一条直接出局，不给"综合评分"打圆场。
   理由：这些风险的共同点是「不可逆」或「结构性」，不是靠别的优点能补偿的。
2. **二级是严重扣分（Y）**：累计 3 条触发 → 出局。
3. **三级是观察（O）**：不扣分，但要在报告里点名。
4. 每条都标 `stage`：quick=只看净值和规模就能判（快筛，~30秒/只），
   deep=还要持仓穿透和风格归因（深度核，~3分钟/只）。
   这样 30 只基金的池子可以先用快筛过一遍，只对存活的做深度核。

判定一律**人话**，且每条给出「触发的具体数字」，不接受"疑似不佳"这种表述。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/root/zach-skills/data-source-router")

from lib.nav import NavSeries                                        # noqa: E402
from lib.ttfund import base_infos, nav_items, trend_by_period, to_float  # noqa: E402

RF = 0.02

# ==================== 淘汰清单定义 ====================
CHECKLIST = [
    # ---------- 一级：硬否决 ----------
    {"id": "R1", "stage": "quick", "level": "出局", "name": "打不过指数",
     "why": "主动基金的存在前提就是战胜指数。三项全输 = 没有任何理由买它",
     "rule": "近5年 vs 真实指数基金：年化 / 夏普 / 最大回撤 三项全输"},
    {"id": "R7", "stage": "quick", "level": "出局", "name": "长期同类垫底",
     "why": "连同类大多数都打不过，说明在它自己那个赛道上都不是好手——这比输给指数更直接",
     "rule": "近3年与近5年 同类排名分位 均 < 25%（= 排在同类后 75%）"},
    {"id": "R2", "stage": "quick", "level": "出局", "name": "成绩靠一次押注",
     "why": "剔除最好一年后就撑不起来 = 不是能力，是赌对了一次风格",
     "rule": "剔除最好一年后，剩余年份平均每年 < 3%"},
    {"id": "R3", "stage": "quick", "level": "出局", "name": "规模把自己锁死",
     "why": "规模大到清不掉持仓，经理就失去了主动调整的能力，只能被动挨着",
     "rule": "峰值规模下，清掉前十大最重那只需 > 30 个交易日"},
    {"id": "R5", "stage": "quick", "level": "出局", "name": "没有风控",
     "why": "成熟选手一定有风控。回撤比指数大一大截，说明风险敞口根本没管",
     "rule": "最大回撤比对照指数大 > 15 个百分点"},
    {"id": "R4", "stage": "deep", "level": "出局", "name": "身份错位（行业）",
     "why": "挂全市场的牌子做单一行业押注，等于你买的是混合盲盒，不是它宣称的东西",
     "rule": "名称/自述为全市场，但单一主题 > 50%，或归因显示最像某行业指数 > 70%"},
    {"id": "R6", "stage": "deep", "level": "出局", "name": "说的和做的相反",
     "why": "自述原则与实际行为直接矛盾（例：主张对抗追涨杀跌，实际大幅追涨）",
     "rule": "季报原文原则 vs 主题占比单季变动 > 15pt 方向相反"},

    # ---------- 二级：严重扣分（累计 3 条出局） ----------
    {"id": "Y1", "stage": "deep", "level": "扣分", "name": "持仓过于集中",
     "why": "个股/行业压太死，一次判断错就难承受", "rule": "前十大 > 65% 或单一行业 > 40%"},
    {"id": "Y2", "stage": "deep", "level": "扣分", "name": "资金在撤退",
     "why": "机构占比骤降或连续赎回 = 更懂的人先走 + 被动卖压", "rule": "机构占比单季降 > 15pt，或连续 3 期净赎回"},
    {"id": "Y3", "stage": "deep", "level": "扣分", "name": "无效折腾",
     "why": "换手极高但长期排名靠后 = 交易成本白花", "rule": "换手 > 300% 且近3年排名分位 < 50%"},
    {"id": "Y4", "stage": "quick", "level": "扣分", "name": "经理还没被验证",
     "why": "任职不足 2 年，没经历过完整周期", "rule": "现任经理任一任职 < 2 年且为独立主导"},
    {"id": "Y5", "stage": "quick", "level": "扣分", "name": "规模太小",
     "why": "小于 2 亿有清盘风险，且容易被大额申赎冲击", "rule": "最新规模 < 2 亿"},
    {"id": "Y6", "stage": "quick", "level": "扣分", "name": "近期明显变弱",
     "why": "近1年排名相比近3年大幅滑坡", "rule": "近1年排名分位比近3年低 > 30pt"},

    # ---------- 三级：观察 ----------
    {"id": "O1", "stage": "deep", "level": "观察", "name": "换人后风格断层",
     "why": "加/换经理后风格解释度骤降，组合逻辑换了但你没被告知",
     "rule": "风格解释度前后变化 > 30pt"},
    {"id": "O2", "stage": "deep", "level": "观察", "name": "主题剧烈摆动",
     "why": "单季主题变动 > 15pt 且季报无对应解释", "rule": "主题占比单季变动 > 15pt"},
]

PROXY_BENCH = {"大盘": "110020", "小盘": "000478"}   # 沪深300ETF联接A / 中证500指数增强A


# ==================== 各项判据实现 ====================
def _bench_series(kind="大盘"):
    """真实可买的指数基金净值（含分红再投、扣完费）"""
    proxy = PROXY_BENCH[kind]
    items, prof, _ = nav_items(proxy)
    return NavSeries.from_items(items), prof.get("fund_name") or proxy


def _metrics(nav, years):
    sub = nav if years is None else nav.window(years)
    if sub is None or sub.n < 60:
        return None
    c, v, m = sub.cagr(None), sub.volatility(None), sub.max_drawdown(None)
    return {"cagr": c, "vol": v, "mdd": m["mdd"] if m else None,
            "sharpe": ((c - RF) / v) if (c is not None and v) else None,
            "years": round((sub.end - sub.start).days / 365.25, 2)}


def check_R1(fund, bench, bench_name):
    """打不过指数：近5年三项全输"""
    f, b = _metrics(fund, 5), _metrics(bench, 5)
    if not f or not b:
        return None, "5年数据不足"
    lost = []
    if f["cagr"] is not None and b["cagr"] is not None and f["cagr"] < b["cagr"]:
        lost.append(f"年化 {f['cagr']:+.1%} vs {b['cagr']:+.1%}")
    if f["sharpe"] is not None and b["sharpe"] is not None and f["sharpe"] < b["sharpe"]:
        lost.append(f"夏普 {f['sharpe']:.2f} vs {b['sharpe']:.2f}")
    if f["mdd"] is not None and b["mdd"] is not None and f["mdd"] < b["mdd"]:
        lost.append(f"最大回撤 {f['mdd']:.1%} vs {b['mdd']:.1%}")
    hit = len(lost) == 3
    detail = (f"近5年三项全输「{bench_name}」：{'；'.join(lost)}" if hit
              else f"近5年 {len(lost)}/3 项落后「{bench_name}」" + (f"（{'；'.join(lost)}）" if lost else ""))
    return hit, detail


def check_R7(exp):
    """长期同类垫底：近3年与近5年排名分位都 < 25%"""
    pi = exp.get("comprehensive_info", {}).get("period_increase") or []
    q = {}
    for r in pi:
        t = r.get("title")
        rk, tot = to_float(r.get("rank")), to_float(r.get("sc"))
        if t in ("1N", "3N", "5N") and rk and tot:
            q[t] = (1 - rk / tot, int(rk), int(tot))
    if "3N" not in q or "5N" not in q:
        return None, "排名数据不足（缺近3年或近5年）"
    hit = q["3N"][0] < 0.25 and q["5N"][0] < 0.25
    return hit, (f"近3年排 {q['3N'][1]}/{q['3N'][2]}（分位 {q['3N'][0]:.0%}）、"
                 f"近5年排 {q['5N'][1]}/{q['5N'][2]}（分位 {q['5N'][0]:.0%}）"
                 + ("　→ 长期在同类后 1/4" if hit else ""))


def _theme_history(exp, n=8):
    """主题占比历史（dict{日期:[rows]}）→ [(日期, {主题:占比})] 升序"""
    fa = exp.get("comprehensive_info", {}).get("fund_profile_archive") or {}
    sth = fa.get("stock_theme_history") or {}
    if not isinstance(sth, dict):
        return []
    out = []
    for date in sorted(sth)[-n:]:
        row = {}
        for r in sth[date] or []:
            v = to_float(r.get("PCTNV"))
            if v is not None:
                row[r.get("TOPICCODE")] = v / 100
        if row:
            out.append((date, row))
    return out


INDUSTRY_WORDS = ("消费", "白酒", "医药", "医疗", "科技", "芯片", "半导体", "新能源",
                  "军工", "金融", "地产", "银行", "证券", "有色", "煤炭", "化工",
                  "农业", "食品", "饮料", "汽车", "机械", "传媒", "环保", "信息")


def check_R4(name, exp):
    """身份错位：挂全市场的牌子，实际长期压单一主题"""
    if any(w in (name or "") for w in INDUSTRY_WORDS):
        return None, f"名称含行业词，属于明确的行业基金 → 不算身份错位（应按行业基金的标准、当卫星仓评估）"
    hist = _theme_history(exp)
    if not hist:
        return None, "没有主题历史数据"
    peak_t, peak_v, peak_d = None, 0, None
    for date, row in hist:
        for t, v in row.items():
            if v > peak_v:
                peak_t, peak_v, peak_d = t, v, date
    hit = peak_v > 0.50
    return hit, (f"名称/类型未限定行业（全市场定位），但近 {len(hist)} 期里"
                 f"最高单一主题是「{peak_t}」{peak_v:.0%}（{peak_d}）"
                 + ("　→ 实际是单一行业押注，不是全市场选手" if hit else ""))


def check_O1(exp):
    """换人后风格断层：用主题结构的突变近似（主题最大变动幅度）"""
    hist = _theme_history(exp)
    if len(hist) < 3:
        return None, "主题历史不足 3 期"
    worst_gap, at_date, at_topic = 0, None, None
    for i in range(1, len(hist)):
        d0, r0 = hist[i - 1]
        d1, r1 = hist[i]
        for t in set(r0) | set(r1):
            gap = abs(r1.get(t, 0) - r0.get(t, 0))
            if gap > worst_gap:
                worst_gap, at_date, at_topic = gap, d1, t
    hit = worst_gap > 0.15
    return hit, (f"最大单期主题变动：「{at_topic}」在 {at_date} 一期变了 {worst_gap:.0%}"
                 + ("　→ 组合逻辑发生过突变" if hit else ""))


def check_R2(nav):
    """成绩靠一次押注：剔掉最好一年后年均 < 3%"""
    yearly = nav.yearly_returns()
    full = {y: v for y, v in yearly.items() if y not in (nav.start.year, nav.end.year)}
    if len(full) < 4:
        return None, "完整年份不足 4 年"
    best_y = max(full, key=lambda y: full[y])
    rest = {y: v for y, v in full.items() if y != best_y}
    import math
    cum = math.prod(1 + v for v in rest.values()) - 1
    cagr = (1 + cum) ** (1 / len(rest)) - 1 if cum > -1 else None
    hit = cagr is not None and cagr < 0.03
    detail = (f"剔掉最好的 {best_y} 年（{full[best_y]:+.1%}）后，剩余 {len(rest)} 年"
              f"累计 {cum:+.1%}，年均 {cagr:+.1%}" if cagr is not None
              else f"剔掉 {best_y} 年后累计 {cum:+.1%}")
    return hit, detail


def check_R5(fund, bench, bench_name):
    """没有风控：最大回撤比指数大 > 15pt"""
    f, b = _metrics(fund, None), _metrics(bench, None)
    if not f or not b or f["mdd"] is None or b["mdd"] is None:
        return None, "回撤数据不足"
    gap = abs(f["mdd"]) - abs(b["mdd"])
    hit = gap > 0.15
    return hit, (f"最深回撤 {f['mdd']:.1%} vs「{bench_name}」{b['mdd']:.1%}，"
                 f"多跌了 {gap:.1%}（{'超过15%红线' if hit else '在可容忍范围'}）")


def check_R3(code, basic, exp, peak_yi):
    """规模锁死：峰值规模下清掉最重一只 > 30 个交易日"""
    try:
        from modules.m0_structure_risk import _daily_turnover
    except ImportError:
        return None, "成交额模块不可用"
    fh = exp.get("comprehensive_info", {}).get("fund_profile_holdings") or {}
    stk = (fh.get("heavyweight_position_latest") or {}).get("fundStocks") or []
    if not stk or not peak_yi:
        return None, "持仓或规模数据不足"
    worst, worst_days = None, 0
    for s in stk[:10]:
        adv, _err = _daily_turnover(s.get("GPDM"))
        w = to_float(s.get("JZBL"))
        if not adv or w is None:
            continue
        hold = peak_yi * (w / 100)
        days = (hold * 1e8) / (adv * 0.20)
        if days > worst_days:
            worst, worst_days = s.get("GPJC"), days
    if worst is None:
        return None, "成交额全部取不到"
    hit = worst_days > 30
    return hit, (f"按峰值 {peak_yi:.0f} 亿算，清掉「{worst}」这一只需要 "
                 f"{worst_days:.0f} 个交易日（{'超过30天，已失去主动调整能力' if hit else '尚可'}）")


def check_Y5(scale_yi):
    if scale_yi is None:
        return None, "规模未知"
    hit = scale_yi < 2
    return hit, f"最新规模 {scale_yi:.1f} 亿"


def check_Y4(exp):
    mi = exp.get("comprehensive_info", {}).get("manager_information") or {}
    cur = mi.get("currentManagerInfos") or []
    if not cur:
        return None, "经理信息缺失"
    short = []
    for m in cur:
        si = m.get("SINFO") or {}
        days = to_float(si.get("TOTALDAYS"))
        if days is not None and days < 730:
            short.append(f"{m.get('MGRNAME') or si.get('MGRNAME')}({int(days)}天)")
    if len(cur) == 1:
        return (len(short) == 1), (f"唯一经理任职 {short[0]}" if short else "任职已满2年")
    return (len(short) == len(cur)), (
        f"共 {len(cur)} 人共管，其中 {len(short)} 人任职不足2年：{'、'.join(short)}"
        if short else f"共 {len(cur)} 人共管，任职均超2年")


def check_Y6(exp):
    pi = exp.get("comprehensive_info", {}).get("period_increase") or []
    rank = {}
    for r in pi:
        t = r.get("title")
        rk, tot = to_float(r.get("rank") or r.get("RANK")), to_float(r.get("sc") or r.get("TOTAL") or r.get("total"))
        if t in ("1N", "3N") and rk and tot:
            rank[t] = 1 - rk / tot
    if "1N" not in rank or "3N" not in rank:
        return None, "排名数据不足"
    drop = rank["3N"] - rank["1N"]
    hit = drop > 0.30
    return hit, (f"近1年排名分位 {rank['1N']:.0%} vs 近3年 {rank['3N']:.0%}，"
                 f"下滑 {drop:.0%}")


def check_Y1(exp):
    """持仓过于集中。

    ⚠️ 不能用证监会大类行业（制造业/电力热力…）判「单一行业」——
    实测会误杀：005827 的「制造业 45.1%」里同时装着茅台、汾酒、五粮液、
    川投能源、新易盛，横跨白酒/公用/通信，把它当"单一行业超40%"是错的。
    正确口径用**主题集中度**（消费/科技/周期/医药…），并用多期取峰值。
    """
    fh = exp.get("comprehensive_info", {}).get("fund_profile_holdings") or {}
    stk = (fh.get("heavyweight_position_latest") or {}).get("fundStocks") or []
    parts = []
    hit = False
    if stk:
        top10 = sum((to_float(s.get("JZBL")) or 0) for s in stk) / 100
        parts.append(f"前十大合计 {top10:.1%}")
        if top10 > 0.65:
            hit = True
            parts.append("前十大超 65% 红线")
    hist = _theme_history(exp)
    if hist:
        peak_t, peak_v = None, 0
        for _d, row in hist:
            for t, v in row.items():
                if v > peak_v:
                    peak_t, peak_v = t, v
        parts.append(f"单期最高主题「{peak_t}」{peak_v:.0%}")
        if peak_v > 0.50:
            hit = True
            parts.append("单一主题超 50% 红线")
    if not parts:
        return None, "持仓与主题都拿不到（FOF/联接/债基？）"
    return hit, "；".join(parts) + ("" if hit else "（在范围内）")


# ==================== 主流程 ====================
def screen(code, bench_kind="大盘", deep=False, skip_slow=True):
    ident_items, prof, fp = nav_items(code)
    fund = NavSeries.from_items(ident_items)
    name = prof.get("fund_name") or code
    ki = prof.get("fund_type") or ""

    d, fp_bi = base_infos(code)
    basic, exp = d["basic"], d["expansion"]

    rows = trend_by_period(exp.get("comprehensive_info", {}).get("fund_profile_archive", {})
                           .get("asset_scale_history") or [], n=60)
    scales = [to_float(r.get("NETNAV")) / 1e8 for r in rows if to_float(r.get("NETNAV"))]
    cur_scale = scales[-1] if scales else None
    peak_scale = max(scales) if scales else None

    bench, bench_name = _bench_series(bench_kind)

    results = []

    def add(item_id, status, detail):
        spec = next(c for c in CHECKLIST if c["id"] == item_id)
        if status is None:
            status = "skip"
        results.append({**spec, "status": status, "detail": detail})

    # ---- quick 项 ----
    add("R1", *check_R1(fund, bench, bench_name))
    add("R7", *check_R7(exp))
    add("R2", *check_R2(fund))
    if skip_slow:
        add("R3", None, "快筛模式跳过（需逐只拉个股成交额，较慢）")
    else:
        add("R3", *check_R3(code, basic, exp, peak_scale))
    add("R5", *check_R5(fund, bench, bench_name))
    add("Y5", *check_Y5(cur_scale))
    add("Y4", *check_Y4(exp))
    add("Y6", *check_Y6(exp))

    # ---- deep 项 ----
    # 身份错位 / 主题突变用持仓+主题历史就能判，不需要额外取数 → 始终查
    add("R4", *check_R4(name, exp))
    add("O1", *check_O1(exp))
    if deep:
        add("Y1", *check_Y1(exp))
        for iid in ("R6", "Y2", "Y3", "O2"):
            add(iid, None, "待接入（需季报原文语义比对 / 申赎历史 / 换手率）")
    else:
        for iid in ("R6", "Y1", "Y2", "Y3", "O2"):
            add(iid, None, "深度核才查")

    # ---- 汇总 ----
    hard = [r for r in results if r["level"] == "出局" and r["status"] is True]
    deduct = [r for r in results if r["level"] == "扣分" and r["status"] is True]
    watch = [r for r in results if r["level"] == "观察" and r["status"] is True]

    if hard:
        verdict, emoji = "出局", "🔴"
        summary = f"触发 {len(hard)} 条硬否决：" + "、".join(r["name"] for r in hard)
    elif len(deduct) >= 3:
        verdict, emoji = "出局", "🔴"
        summary = f"累计 {len(deduct)} 条严重扣分：" + "、".join(r["name"] for r in deduct)
    elif deduct:
        verdict, emoji = "观察", "🟡"
        summary = f"{len(deduct)} 条严重扣分：" + "、".join(r["name"] for r in deduct)
    else:
        verdict, emoji = "通过", "🟢"
        summary = "已查项均未触发否决"

    return {"code": code, "name": name, "type": ki, "verdict": verdict, "emoji": emoji,
            "summary": summary, "items": results,
            "scale": {"current_yi": cur_scale, "peak_yi": peak_scale},
            "bench": bench_name, "fingerprints": [fp, fp_bi]}


def print_human(res):
    print(f"\n{'='*72}")
    print(f"{res['emoji']} 【{res['verdict']}】{res['name']}（{res['code']}）{res['type']}")
    print(f"   {res['summary']}")
    print(f"   规模：现在 {res['scale']['current_yi'] or 0:.1f} 亿 / 峰值 {res['scale']['peak_yi'] or 0:.0f} 亿"
          f"　对照：{res['bench']}")
    print(f"{'='*72}")
    for lvl in ("出局", "扣分", "观察"):
        grp = [r for r in res["items"] if r["level"] == lvl]
        if not grp:
            continue
        print(f"\n  ── {lvl}项 ──")
        for r in grp:
            mark = {True: "✗触发", False: "✓通过", "skip": "—跳过", None: "—跳过"}.get(r["status"], "—")
            print(f"    [{mark}] {r['id']} {r['name']}（{r['stage']}）")
            print(f"           {r['detail']}")


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    deep = "--deep" in sys.argv
    print_human(screen(code, deep=deep))
