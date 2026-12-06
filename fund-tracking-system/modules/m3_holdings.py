#!/usr/bin/env python3
"""modules/m3_holdings.py — M3 持仓穿透

回答：钱压在几只股票上？押的是什么行业/风格？跟别的基金买了多少相同的东西？

输出标准模块 JSON（供 render 层消费）：
{
  "module": "M3", "code", "name", "report_date", "fetched_at",
  "metrics": [ {id,label,human,value,verdict,narrative,source,twoway?} ],
  "tables": {top10:[...], industries:[...], themes:[...], theme_history:{}},
  "gaps": ["哪项拿不到，为什么"],
  "fingerprints": [{path,sha256,bytes}]
}

规矩（子皓 2026-12）：
- 人话标签，禁用术语（前十大/集中度这类要用"钱压在几只股票上"解释）
- 纯数字不配反面证据；下判断（verdict）才配 twoway
- 每个数字带 source（接口+字段+报告期）
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.ttfund import base_infos, trend_by_period, to_float  # noqa: E402


def _hn(api, field, report_date, extra=""):
    """数据来源标注（中文人话版）"""
    return {
        "api": api,
        "field": field,
        "report_date": report_date,
        "text": f"{api} · {field} · 报告期 {report_date}" + (f" · {extra}" if extra else ""),
    }


def _verdict_top10(share):
    if share is None:
        return None, "数据缺失"
    if share > 0.70:
        return "🟡", "钱压得太集中（超过 70% 只在十只股票里），单只个股出事就躲不开"
    if share >= 0.30:
        return "🟢", "集中度在主动权益的常见区间"
    return "🟢", "比较分散"


def _verdict_effective_n(n):
    if n is None:
        return None, "数据缺失"
    if n >= 15:
        return "🟢", "相当于押了 15 只以上，够分散"
    if n >= 8:
        return "🟡", "相当于只押了 8-15 只，中等集中"
    return "🔴", "相当于只押了不到 8 只，非常集中"


def _style_text(style_box):
    """风格箱 → 人话。返回 (定位短语, 明细列表)"""
    cur = (style_box or {}).get("current") or {}
    buckets = []
    for size, cn in (("large_cap", "大盘股"), ("mid_cap", "中盘股"), ("small_cap", "小盘股")):
        b = cur.get(size) or {}
        for k, kcn in (("value_score", "便宜型"), ("balance_score", "均衡型"), ("growth_score", "高成长型")):
            v = to_float(b.get(k)) or 0
            if v > 0:
                buckets.append({"size": cn, "style": kcn, "weight": v})
    buckets.sort(key=lambda x: -x["weight"])
    if not buckets:
        return None, []
    main = buckets[0]
    text = f"主要在{main['size']}，偏{main['style']}"
    if len(buckets) > 1 and buckets[1]["weight"] >= 20:
        text += f"，另有一块{buckets[1]['size']}{buckets[1]['style']}"
    return text, buckets


def run(code, *, raw_dir=None):
    d, fp_bi = base_infos(code, raw_dir=raw_dir)
    basic = d["basic"]
    ci = d["expansion"].get("comprehensive_info") or {}
    fh = ci.get("fund_profile_holdings") or {}
    fa = ci.get("fund_profile_archive") or {}

    rpt = fh.get("heavyweight_position_report_date") or fh.get("asset_allocation_latest_report_date")
    metrics, tables, gaps = [], {}, []

    # ---- 1. 钱有多少在股票上 ----
    aa = fh.get("asset_allocation_latest") or {}
    gp, zq, hb, qt = (to_float(aa.get(k)) for k in ("GP", "ZQ", "HB", "QT"))
    if gp is not None:
        metrics.append({
            "id": "stock_position", "label": "股票仓位",
            "human": f"{gp:.1f}% 的钱在股票上",
            "value": gp / 100, "unit": "pct",
            "verdict": None,
            "narrative": (f"现金 {hb:.1f}%" if hb is not None else "") +
                         (f"、债券 {zq:.1f}%" if zq else ""),
            "source": _hn("TTFUND_BASE_INFOS", "fund_profile_holdings.asset_allocation_latest",
                          aa.get("FSRQ") or rpt),
        })

    # ---- 2. 前十大 / 集中度 ----
    stk = (fh.get("heavyweight_position_latest") or {}).get("fundStocks") or []
    if stk:
        rows = []
        for s in stk:
            w = to_float(s.get("JZBL"))
            if w is None:
                continue
            rows.append({
                "code": s.get("GPDM"), "name": s.get("GPJC"),
                "weight": w / 100, "industry": s.get("INDEXNAME"),
                "change": s.get("PCTNVCHGTYPE"), "change_pct_point": to_float(s.get("PCTNVCHG")),
            })
        rows.sort(key=lambda r: -r["weight"])
        total = sum(r["weight"] for r in rows)
        tables["top10"] = rows

        # 有效持仓数：把前十大归一化后算"相当于押了几只"
        norm = [r["weight"] / total for r in rows] if total else []
        hhi = sum(x * x for x in norm)
        eff_n = (1 / hhi) if hhi else None

        v, why = _verdict_top10(total)
        metrics.append({
            "id": "top10_share", "label": "钱压在几只股票上",
            "human": f"前十大占了净值的 {total:.1%}",
            "value": total, "unit": "pct", "verdict": v,
            "narrative": why,
            "source": _hn("TTFUND_BASE_INFOS", "heavyweight_position_latest.fundStocks[].JZBL", rpt,
                          f"{len(rows)} 只合计"),
        })
        v2, why2 = _verdict_effective_n(eff_n)
        unseen = 1 - total
        metrics.append({
            "id": "effective_holdings", "label": "前十名内部有多不平均",
            "human": f"如果只算这十只，相当于 {eff_n:.1f} 只等权的集中度" if eff_n else "—",
            "value": eff_n, "unit": "count", "verdict": v2,
            "narrative": (why2 + f"。**局限：这只是前十大内部的集中度**，"
                          f"剩下 {unseen:.1%} 的仓位看不到明细，真实分散度无法凭前十大判断"),
            "source": _hn("TTFUND_BASE_INFOS", "派生：前十大占比归一化后的平方和取倒数", rpt),
        })
        top1 = rows[0]
        metrics.append({
            "id": "top1_weight", "label": "最重的一只股票",
            "human": f"{top1['name']} 占 {top1['weight']:.2%}",
            "value": top1["weight"], "unit": "pct", "verdict": None,
            "narrative": f"行业：{top1.get('industry') or '—'}；本期{top1.get('change') or '—'}",
            "source": _hn("TTFUND_BASE_INFOS", "heavyweight_position_latest.fundStocks[0]", rpt),
        })
        # 持股变动明细
        tables["top10_changes"] = [
            {"name": r["name"], "weight": r["weight"], "change": r["change"],
             "pp": r["change_pct_point"]}
            for r in rows if r["change"]
        ]
    else:
        gaps.append("前十大持仓为空：可能是 FOF/ETF 联接/债券基金，底层不披露股票明细 → 标记「未穿透」")

    # ---- 3. 行业分布 ----
    sec = fh.get("sector_allocation") or []
    if sec:
        ind = []
        for s in sec:
            name = (s.get("HYMC") or "").strip()
            # ⚠️ 踩过：接口末尾混一条「合计」汇总行，不过滤会把它当行业，
            # 导致"前三大行业合计"算出 110% 这种荒谬数
            if name in ("合计", "总计", "小计", ""):
                continue
            w = to_float(s.get("ZJZBL"))
            if w is None or w <= 0:
                continue
            ind.append({"industry": name, "weight": w / 100, "date": s.get("FSRQ")})
        ind.sort(key=lambda x: -x["weight"])
        tables["industries"] = ind[:12]
        # ⚠️ A股按证监会行业、港股按港交所行业，两套体系混在一张表里，
        # 直接横向比大小会误导（"制造业45%"含的是茅台/汾酒这批A股）
        if ind:
            gaps.append("行业分类混用两套体系：A股按证监会行业（制造业/电力热力/交通运输…）、"
                        "港股按港交所行业（非必需消费品/电信服务/能源…），两列不能直接比大小")
        if ind:
            top_ind = ind[0]
            metrics.append({
                "id": "top_industry", "label": "最大的一块行业",
                "human": f"{top_ind['industry']} 占 {top_ind['weight']:.1%}",
                "value": top_ind["weight"], "unit": "pct", "verdict": None,
                "narrative": f"前三大行业合计 {sum(x['weight'] for x in ind[:3]):.1%}",
                "source": _hn("TTFUND_BASE_INFOS", "fund_profile_holdings.sector_allocation[].ZJZBL",
                              fh.get("sector_allocation_report_date")),
            })

    # ---- 4. 主题分布 ----
    th = fh.get("stock_invest_distribution") or []
    if th:
        themes = [{"theme": t.get("TOPICCODE"), "weight": (to_float(t.get("PCTNV")) or 0) / 100}
                  for t in th]
        themes.sort(key=lambda x: -x["weight"])
        tables["themes"] = themes
        if themes and themes[0]["weight"] > 0:
            metrics.append({
                "id": "main_theme", "label": "主押的主题",
                "human": f"{themes[0]['theme']} {themes[0]['weight']:.1%}",
                "value": themes[0]["weight"], "unit": "pct", "verdict": None,
                "narrative": "、".join(f"{t['theme']}{t['weight']:.0%}" for t in themes[:3]),
                "source": _hn("TTFUND_BASE_INFOS", "fund_profile_holdings.stock_invest_distribution",
                              fh.get("stock_invest_distribution_report_date")),
            })

    # ---- 5. 风格定位 ----
    snap = fa.get("invest_style_snapshot") or {}
    style_text, buckets = _style_text(snap.get("style_box"))
    if style_text:
        metrics.append({
            "id": "style", "label": "买什么类型的股票",
            "human": style_text,
            "value": None, "unit": "text", "verdict": None,
            "narrative": "、".join(f"{b['size']}{b['style']} {b['weight']:.0f}%" for b in buckets[:3]),
            "source": _hn("TTFUND_BASE_INFOS", "fund_profile_archive.invest_style_snapshot.style_box.current",
                          snap.get("report_date")),
        })
        tables["style_buckets"] = buckets
    else:
        gaps.append("风格箱为空 → 该基金可能为债券/QDII，未做风格分层")

    # ---- 6. 主题历史（看方向怎么变的）----
    sth = fa.get("stock_theme_history") or {}
    if isinstance(sth, dict) and sth:
        hist = {}
        for date in sorted(sth)[-5:]:
            rows = sth[date] or []
            hist[date] = {r.get("TOPICCODE"): (to_float(r.get("PCTNV")) or 0) / 100 for r in rows}
        tables["theme_history"] = hist

    # ---- 7. 资产配置历史 ----
    aah = fa.get("asset_allocation_history") or {}
    if isinstance(aah, dict) and aah:
        hist = {}
        for date in sorted(aah)[-6:]:
            rows = aah[date]
            r0 = rows[0] if isinstance(rows, list) and rows else (rows if isinstance(rows, dict) else {})
            hist[date] = {"股票": to_float(r0.get("GP")), "债券": to_float(r0.get("ZQ")),
                          "现金": to_float(r0.get("HB"))}
        tables["position_history"] = hist

    return {
        "module": "M3",
        "code": code,
        "name": basic.get("SHORTNAME") or basic.get("FNAME") or code,
        "report_date": rpt,
        "metrics": metrics,
        "tables": tables,
        "gaps": gaps,
        "fingerprints": [fp_bi],
    }


def print_human(res):
    """人话版控制台输出（报告正文就该长这样）"""
    print(f"【{res['name']}】{res['code']}  持仓报告期 {res['report_date']}")
    for m in res["metrics"]:
        v = f"[{m['verdict']}] " if m.get("verdict") else ""
        print(f"  {v}{m['label']}：{m['human']}")
        if m.get("narrative"):
            print(f"      · {m['narrative']}")
    t = res["tables"]
    if t.get("top10"):
        print("\n  ■ 前十大重仓")
        for r in t["top10"]:
            print(f"     {r['name']:<8} {r['weight']:>6.2%}  {r.get('industry') or '':<8} {r.get('change') or ''}")
    if t.get("industries"):
        print("\n  ■ 行业分布（占净值）")
        print("     " + "  ".join(f"{x['industry']}{x['weight']:.1%}" for x in t["industries"][:8]))
    if t.get("theme_history"):
        print("\n  ■ 主题占比变化（近5期）")
        for d, row in t["theme_history"].items():
            print(f"     {d}: " + " ".join(f"{k}{v:.0%}" for k, v in list(row.items())[:6]))
    if res["gaps"]:
        print("\n  ⚠️ 数据缺口:")
        for g in res["gaps"]:
            print(f"     - {g}")


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    print_human(run(code))
