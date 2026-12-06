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
import re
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
    if short and len(short) < len(cur):
        return False, (f"共 {len(cur)} 人共管，{'、'.join(short)} 任职不足2年，"
                       "但有老将带 → 按「有老将带新人」不算未验证")
    return (len(short) == len(cur)), (
        f"共 {len(cur)} 人共管，全部任职不足2年：{'、'.join(short)}" if short
        else f"共 {len(cur)} 人共管，任职均超2年")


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
    if drop <= 0:
        return False, (f"近1年排名分位 {rank['1N']:.0%} vs 近3年 {rank['3N']:.0%}，"
                       f"近期并未变弱（{'反而略好' if drop < 0 else '持平'}）")
    return hit, (f"近1年排名分位 {rank['1N']:.0%} vs 近3年 {rank['3N']:.0%}，"
                 f"下滑 {drop:.0%}" + ("　→ 近一年明显掉队" if hit else "（未超 30pt 红线）"))


def check_Y2(exp):
    """资金在撤退：机构占比单季降 > 15pt，或最近 3 期连续净赎回

    口径说明：
    - 机构占比用 holder_structure_history 的 JGBL（单位是百分点，0.78 = 0.78%）。
      只看半年报/年报披露（天然半年一档），所以"单季降 15pt"实际是"相邻披露期降 15 个点"。
    - 净赎回用 cash_flow_and_performance_history 的 NETFLOW（元，季度净申赎额），
      取最近 3 个报告期全为负才算"连续 3 期"。
    """
    fa = exp.get("comprehensive_info", {}).get("fund_profile_archive") or {}
    hs = trend_by_period(fa.get("holder_structure_history") or [], n=8)
    inst = [(r.get("FSRQ"), to_float(r.get("JGBL"))) for r in hs]
    inst = [(d, v) for d, v in inst if v is not None]
    worst, drop_at = 0.0, None
    for (d0, v0), (d1, v1) in zip(inst, inst[1:]):
        if v0 - v1 > worst:
            worst, drop_at = v0 - v1, (d0, v0, d1, v1)

    cf = trend_by_period(fa.get("cash_flow_and_performance_history") or [], n=8)
    flows = [(r.get("FSRQ"), to_float(r.get("NETFLOW"))) for r in cf]
    flows = [(d, v) for d, v in flows if v is not None]
    last3 = flows[-3:]
    redeem3 = len(last3) == 3 and all(v < 0 for _, v in last3)

    parts = []
    if drop_at:
        d0, v0, d1, v1 = drop_at
        rel = f"（相对降 {worst / v0:.0%}）" if v0 > 0 else ""
        parts.append(f"机构占比 {v0:.2f}%（{d0}）→ {v1:.2f}%（{d1}），降 {worst:.2f}pt{rel}")
    if last3:
        parts.append("最近 3 期净申赎：" + "、".join(f"{d} {v/1e8:+.1f} 亿" for d, v in last3))
    if not parts:
        return None, "持有人结构与申赎历史都拿不到"
    hit = worst > 15 or redeem3
    tail = ""
    if worst > 15:
        tail += "　→ 机构在单期大幅撤退"
    if redeem3:
        tail += "　→ 连续 3 期净赎回，规模在被持续抽水"
    return hit, "；".join(parts) + tail


def check_Y3(exp):
    """无效折腾：换手 > 300% 且 近3年排名分位 < 50%

    换手率取 invest_style_snapshot.turnover.current（单位 %，75.89 = 75.89%）。
    规模 < 10 亿时高换手冲击成本可控，但在判据里仍按统一阈值，
    只在结论文案上标注规模，不做例外放行（口径不许临时改）。
    """
    fa = exp.get("comprehensive_info", {}).get("fund_profile_archive") or {}
    sn = fa.get("invest_style_snapshot") or {}
    to = sn.get("turnover") or {}
    cur = to_float(to.get("current"))
    avg1 = to_float(to.get("avg_1y"))
    if cur is None:
        return None, "换手率数据缺失"
    pi = exp.get("comprehensive_info", {}).get("period_increase") or []
    rank3 = None
    for r in pi:
        if r.get("title") == "3N":
            rk, tot = to_float(r.get("rank")), to_float(r.get("sc"))
            if rk and tot:
                rank3 = 1 - rk / tot
    if rank3 is None:
        return None, f"换手 {cur:.0f}%（近1年均值 {avg1:.0f}%）但缺近3年排名，无法判定"
    hit = cur > 300 and rank3 < 0.50
    return hit, (f"换手率 {cur:.0f}%（近1年均值 {avg1:.0f}%），近3年同类分位 {rank3:.0%}"
                 + ("　→ 交易很勤但成绩在中位数以下，成本白花" if hit else ""))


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


# ==================== R6：季报原文 vs 实际动作（机器给证据，人拍板） ====================
# 方向词 → +1 加 / -1 减
DIRECTION_WORDS = {
    "增持": 1, "加仓": 1, "提高": 1, "增加": 1, "增配": 1, "加大": 1, "提升": 1, "看好": 1,
    "减持": -1, "减仓": -1, "降低": -1, "减少": -1, "减配": -1, "回避": -1, "低配": -1, "谨慎": -1,
}
# 主题词 → 主题代码（对齐 stock_theme_history 的 TOPICCODE）
THEME_WORDS = {
    "消费": ("消费", ["消费", "白酒", "食品", "饮料", "家电", "家居", "社服", "零售"]),
    "科技": ("科技", ["科技", "半导体", "芯片", "人工智能", "AI", "电子", "计算机", "通信", "软件", "算力"]),
    "医药": ("医药", ["医药", "医疗", "创新药", "生物", "CRO"]),
    "周期": ("周期", ["周期", "有色", "煤炭", "化工", "钢铁", "资源", "石油", "建材"]),
    "金融": ("金融", ["金融", "银行", "券商", "保险", "地产", "房地产"]),
    "新能源": ("新能源", ["新能源", "光伏", "锂电", "电池", "风电", "储能"]),
    "军工": ("军工", ["军工", "国防"]),
}


def _quarter_end_before(pub_date: str) -> str | None:
    """报告期 = 发布日期之前最近的季末（季度报告披露在季末后 15-30 天）"""
    try:
        y, m, d = int(pub_date[:4]), int(pub_date[5:7]), int(pub_date[8:10])
    except (ValueError, IndexError):
        return None
    q = [(3, 31), (6, 30), (9, 30), (12, 31)]
    for mm, dd in reversed(q):
        if (m, d) > (mm, dd + 5):          # 至少隔 5 天，排除当天披露的巧合
            return f"{y}-{mm:02d}-{dd:02d}"
    return f"{y-1}-12-31"


def _theme_moves(exp, dates):
    """主题占比在各报告期之间的变动：{(date, topic): delta}"""
    hist = dict(_theme_history(exp, n=12))
    out = {}
    ds = [d for d, _ in sorted(hist.items())]
    for i in range(1, len(ds)):
        d0, d1 = ds[i - 1], ds[i]
        for t in set(hist[d0]) | set(hist[d1]):
            out[(d1, t)] = hist[d1].get(t, 0) - hist[d0].get(t, 0)
    return out


def check_R6(code, exp, max_reports=4, threshold=0.15):
    """说的和做的相反：季报原文方向 vs 主题占比实际方向

    ⚠️ 这条**不做全自动判定**。机器只做两件确定性的事：
      ① 从季报原文里抽出「方向词 + 主题词」的句子（可复核的原文证据）
      ② 对齐同一报告期主题占比的实际变动
    输出的 status 是 "review"（待人拍板），不是 True —— 语义判断必须由子皓做，
    机器拍板会把「他说降低波动」误判成「他减持了消费」这种笑话。
    """
    try:
        from modules.m4_report_narratives import run as pull_reports
    except ImportError:
        return None, "M4 报告提取模块不可用"
    try:
        res = pull_reports(code, years=2, max_reports=max_reports)
    except Exception as e:  # noqa: BLE001
        return None, f"定期报告拉取失败：{type(e).__name__}"
    tl = res.get("timeline") or []
    if not tl:
        return None, "没有取到季报原文（" + "；".join(res.get("gaps") or [])[:120] + "）"

    moves = _theme_moves(exp, None)
    evidence, conflicts = [], []
    for rep in tl:
        period = _quarter_end_before(rep["date"])
        text = (rep["sections"] or {}).get("投资策略和运作分析") or ""
        if not text:
            continue
        text = re.sub(r"\s+", " ", text)
        # 先切到「小句」级别：方向词和主题词必须在同一小句里、且中间不隔标点。
        # 反例（实测误报）：「储蓄金额的不断增加，消费意愿下降」——
        # 跨逗号匹配会把「增加」错安到「消费」头上，所以必须先切分句。
        for clause in re.split(r"[，。；、：]", text):
            d_hits = [(w, v, clause.find(w)) for w, v in DIRECTION_WORDS.items() if w in clause]
            if not d_hits:
                continue
            for topic, (_code, words) in THEME_WORDS.items():
                sites = [clause.find(w) for w in words if w in clause]
                if not sites:
                    continue
                pos_t = min(sites)
                # 方向词必须紧邻主题词（前置 ≤8 字或后置 ≤6 字），否则不是修饰关系
                cand = [(w, v, p) for w, v, p in d_hits
                        if (p <= pos_t and pos_t - p <= 8) or (p > pos_t and p - pos_t <= 6)]
                if not cand:
                    continue
                w, dv, _p = min(cand, key=lambda x: abs(x[2] - pos_t))
                delta = moves.get((period, topic))
                ev = {"report": rep["date"], "period": period, "topic": topic,
                      "quote": clause.strip()[:160], "direction": "加" if dv > 0 else "减",
                      "word": w, "theme_delta": delta}
                evidence.append(ev)
                if delta is None:
                    continue
                if (dv > 0 and delta < -threshold) or (dv < 0 and delta > threshold):
                    conflicts.append(ev)
                break

    if not evidence:
        return False, (f"已比对 {len(tl)} 期季报原文，未抽到「方向词+主题词」的可判定句子"
                       "（原文可能只谈宏观不谈仓位，需人读）")
    lines = []
    for ev in conflicts[:6]:
        lines.append(f"{ev['period']} 报告（{ev['report']} 披露）说「{ev['word']}」"
                     f"{ev['topic']}，实际主题占比 {ev['theme_delta']:+.0%}"
                     f"　原文: {ev['quote']}")
    if conflicts:
        return "review", (f"⚠️ 发现 {len(conflicts)} 处「说的方向和做的方向相反」的候选，"
                          f"共抽出 {len(evidence)} 条方向陈述。需人来拍板：\n" + "\n".join(lines))
    sample = [f"{ev['period']} {ev['word']}{ev['topic']}"
              + (f"（实际 {ev['theme_delta']:+.0%}）" if ev['theme_delta'] is not None else "（无同期主题数据）")
              for ev in evidence[:6]]
    return "review", (f"抽出 {len(evidence)} 条「方向词+主题词」陈述，"
                      f"与同期主题变动**没有**超过 {threshold:.0%} 的直接矛盾；"
                      "但语义一致性仍需人读原文（机器只做方向对账）。\n"
                      "抽到的陈述样例：" + "；".join(sample))


def check_O2(code, exp, max_reports=4, threshold=0.15):
    """主题剧烈摆动（无解释）：单季主题变动 > 15pt，但季报原文里没提这个主题

    与 R6 同源（都要季报原文），区别：
      R6 看「说了 A 方向、做了 -A」  → 矛盾
      O2 看「做了大动作、一个字没说」→ 不解释
    只做观察，不参与出局判定。
    """
    try:
        from modules.m4_report_narratives import run as pull_reports
    except ImportError:
        return None, "M4 报告提取模块不可用"
    try:
        res = pull_reports(code, years=2, max_reports=max_reports)
    except Exception as e:  # noqa: BLE001
        return None, f"定期报告拉取失败：{type(e).__name__}"
    tl = res.get("timeline") or []
    if not tl:
        return None, "没有取到季报原文"
    texts = {}
    for rep in tl:
        period = _quarter_end_before(rep["date"])
        t = (rep["sections"] or {}).get("投资策略和运作分析") or ""
        if period and t:
            texts[period] = re.sub(r"\s+", "", t)

    moves = _theme_moves(exp, None)
    silent = []
    for (period, topic), delta in moves.items():
        if abs(delta) <= threshold or period not in texts:
            continue
        words = THEME_WORDS.get(topic, ("", []))[1]
        if any(w in texts[period] for w in words) or topic in texts[period]:
            continue
        silent.append((period, topic, delta))
    if not silent:
        return False, (f"已比对 {len(texts)} 期：超过 {threshold:.0%} 的主题变动都在季报里被提到过，"
                       "没有「大动作不作声」的情况")
    silent.sort(key=lambda x: -abs(x[2]))
    detail = "；".join(f"{d}「{t}」{v:+.0%}，季报未提及" for d, t, v in silent[:4])
    return True, detail + "　→ 动作很大但原文没解释，需要问他为什么"


# ==================== 主流程 ====================
def screen(code, bench_kind="大盘", deep=False, skip_slow=True, narrative=False):
    ident_items, prof, fp = nav_items(code)
    fund = NavSeries.from_items(ident_items)
    if fund.n < 60:
        raise RuntimeError(f"净值序列不足（{fund.n} 条，可能是境外份额/新成立），无法计算回撤与夏普")
    name = prof.get("fund_name") or code
    ki = prof.get("fund_type") or ""

    d, fp_bi = base_infos(code)
    basic, exp = d["basic"], d["expansion"]

    # 淘汰清单只对「主动权益」生效。指数/ETF 联接/货币/纯债 的判据完全不同
    # （主动基金的存在前提是战胜指数；指数基金的存在意义本来就是复制指数）。
    ftype = basic.get("FTYPE") or ki or ""
    # 注意用单字「债」：某类产品的 FTYPE 是「QDII-纯债」「混合型-偏债」，
    # 不含「债券」二字，用「债券」会漏判成主动权益（实测 007360/010742 被误判）。
    passive = any(w in ftype for w in ("指数", "ETF", "货币", "债", "商品", "QDII-FOF"))
    # 主动 QDII（投海外/全球）不能拿沪深300当尺子：市场、货币、交易时段都不同，
    # 硬比会得出「全球资源基金打不过沪深300」这种没意义的结论。
    overseas = (not passive) and "QDII" in ftype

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
    if passive:
        if "债" in ftype or "货币" in ftype:
            guide = "固收/货币类不走主动权益淘汰清单，按「年化≥3%、回撤≤5%」单独评估"
        else:
            guide = "指数/ETF 类不走主动权益淘汰清单，按「跟踪误差/费率/流动性」评估"
        for iid in ("R1", "R7", "R2", "R5", "R4", "R6", "Y4"):
            add(iid, None, f"{ftype}：{guide}")
    else:
        if overseas:
            for iid in ("R1", "R5"):
                add(iid, None, f"主动 QDII（{ftype}）：投海外市场，沪深300 不是它的尺子，"
                               "本地基准缺位 → 不判（要看应拿 MSCI 世界/标普500/行业指数基金比）")
        else:
            add("R1", *check_R1(fund, bench, bench_name))
            add("R5", *check_R5(fund, bench, bench_name))
        add("R7", *check_R7(exp))
        add("R2", *check_R2(fund))
        add("Y4", *check_Y4(exp))
    if skip_slow:
        add("R3", None, "快筛模式跳过（需逐只拉个股成交额，较慢）")
    else:
        add("R3", *check_R3(code, basic, exp, peak_scale))
    add("Y5", *check_Y5(cur_scale))
    if passive:
        add("Y6", None, "指数/固收产品排名口径与主动不同，不套用")
    else:
        add("Y6", *check_Y6(exp))

    # ---- deep 项 ----
    # 身份错位 / 主题突变用持仓+主题历史就能判，不需要额外取数 → 始终查（被动类除外）
    if passive:
        add("R4", None, "被动产品无「身份错位」概念")
        add("O1", None, "指数/固收产品不做主题断层判断（成分变动是调指数，不是经理换风格）")
    else:
        add("R4", *check_R4(name, exp))
        add("O1", *check_O1(exp))
    if deep:
        add("Y1", *check_Y1(exp))
        add("Y2", *check_Y2(exp))
        add("Y3", *check_Y3(exp))
        if passive:
            add("R6", None, "被动产品不适用")
            add("O2", None, "被动产品不适用")
        elif narrative:
            add("R6", *check_R6(code, exp))
            add("O2", *check_O2(code, exp))
        else:
            add("R6", None, "需 --narrative（要下载季报 PDF 抽原文，约 20-40 秒）")
            add("O2", None, "需 --narrative（与 R6 同源）")
    else:
        for iid in ("R6", "Y1", "Y2", "Y3", "O2"):
            add(iid, None, "深度核才查")

    # 换帅归因提示：R1/R2/R5 都用「基金全部历史净值」算，含前任经理的业绩。
    # 现任经理任期不足 3 年时，必须在结论里标明，否则会把前任的坑算到现任头上。
    cur_mgrs = (exp.get("comprehensive_info", {}).get("manager_information") or {}).get(
        "currentManagerInfos") or []
    tenure_days = [to_float((m.get("SINFO") or {}).get("TOTALDAYS")) for m in cur_mgrs]
    tenure_days = [d for d in tenure_days if d]
    short_tenure = min(tenure_days) if tenure_days else None
    if short_tenure is not None and short_tenure < 1095:
        note = f"（⚠️ 含前任历史：现任经理最短任职 {int(short_tenure)} 天，需按任期内重算）"
        for r in results:
            if r["id"] in ("R1", "R2", "R5") and r["status"] is True:
                r["detail"] = str(r["detail"]) + note

    hard = [r for r in results if r["level"] == "出局" and r["status"] is True]
    deduct = [r for r in results if r["level"] == "扣分" and r["status"] is True]
    watch = [r for r in results if r["level"] == "观察" and r["status"] is True]
    review = [r for r in results if r["status"] == "review"]
    checked = [r for r in results if r["status"] in (True, False)]

    if passive:
        verdict, emoji = "不适用", "⚪"
        summary = f"{ftype}：被动/类固收，不走主动基金淘汰清单"
    elif hard and short_tenure is not None and short_tenure < 1095 and \
            all(r["id"] in ("R1", "R2", "R5") for r in hard):
        # 唯一致命的证据都来自「含前任历史」的指标 → 不能直接判死，必须先按任期内重算
        verdict, emoji = "待复核", "🟠"
        summary = (f"触发 {len(hard)} 条硬否决，但全部来自含前任历史的指标"
                   f"（现任经理仅 {int(short_tenure)} 天）→ 先按任期内重算再说")
    elif hard:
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
        summary = f"已查 {len(checked)} 项均未触发否决"

    if review:
        summary += f"；另有 {len(review)} 项需人拍板（{ '、'.join(r['name'] for r in review) }）"

    return {"code": code, "name": name, "type": ftype, "passive": passive, "overseas": overseas,
            "verdict": verdict, "emoji": emoji,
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
            mark = {True: "✗触发", False: "✓通过", "review": "⚠️需人读"}.get(r["status"], "—跳过")
            print(f"    [{mark}] {r['id']} {r['name']}（{r['stage']}）")
            for ln in str(r["detail"]).split("\n"):
                print(f"           {ln}")


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    deep = "--deep" in sys.argv
    narrative = "--narrative" in sys.argv
    print_human(screen(code, deep=deep or narrative, narrative=narrative))
