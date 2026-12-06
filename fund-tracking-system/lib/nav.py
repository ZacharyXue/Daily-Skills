#!/usr/bin/env python3
"""lib/nav.py — 净值序列 → M1 业绩画像 / M2 风险画像 的标准指标

输入：TTFUND_NAV_INFO(range=ln) 的 nav_history.items[]（FSRQ/DWJZ/LJJZ/JZZZL）
输出：纯 dict，可直接进 module JSON，也可喂给 render 层。

铁律：
1. 一律用累计净值 LJJZ 计算收益（DWJZ 遇分红会跳空；JZZZL 复利对分红日也不准）。
2. 年化用 (end/start)^(1/年数)-1，年数 = 实际天数/365.25（不按交易日数近似）。
3. 数据缺失/长度不足 → 返回 None + gap 说明，绝不静默补值。

用法：
    from lib.nav import NavSeries
    s = NavSeries.from_items(items)
    s.summary()
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta


def _pdate(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


class NavSeries:
    def __init__(self, dates, ljjz, dwjz=None):
        pairs = [(d, v) for d, v in zip(dates, ljjz) if v is not None and v > 0]
        pairs.sort(key=lambda p: p[0])
        self.dates = [p[0] for p in pairs]
        self.ljjz = [p[1] for p in pairs]
        self.dwjz = dwjz

    # ---------- 构造 ----------
    @classmethod
    def from_items(cls, items):
        rows = []
        for it in items:
            d = it.get("FSRQ")
            v = _f(it.get("LJJZ")) or _f(it.get("DWJZ"))
            if d and v:
                rows.append((_pdate(d), v))
        rows.sort()
        # 去重（同一天可能有重复行）
        seen = {}
        for d, v in rows:
            seen[d] = v
        ds = sorted(seen)
        return cls(ds, [seen[d] for d in ds])

    # ---------- 基础 ----------
    @property
    def start(self):
        return self.dates[0]

    @property
    def end(self):
        return self.dates[-1]

    @property
    def n(self):
        return len(self.dates)

    def _value_on_or_before(self, target: date):
        """取 <= target 的最后一个净值点；没有则 None"""
        lo, hi, best = 0, self.n - 1, None
        while lo <= hi:
            mid = (lo + hi) // 2
            if self.dates[mid] <= target:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        return best

    def window(self, years: float):
        """截取最近 years 年的子序列"""
        cut = self.end - timedelta(days=int(round(years * 365.25)))
        idx = self._value_on_or_before(cut)
        if idx is None:
            return None
        return NavSeries(self.dates[idx:], self.ljjz[idx:])

    # ---------- M1 ----------
    def cagr(self, years: float | None = None):
        """年化收益。years=None → 成立以来"""
        if years is None:
            sub, span_years = self, (self.end - self.start).days / 365.25
        else:
            sub = self.window(years)
            if sub is None or sub.n < 20:
                return None
            span_years = (sub.end - sub.start).days / 365.25
        if span_years <= 0 or sub.ljjz[0] <= 0:
            return None
        return (sub.ljjz[-1] / sub.ljjz[0]) ** (1 / span_years) - 1

    def yearly_returns(self):
        """按自然年末（最后一个交易日）算年度收益，首年从成立日算起"""
        out = {}
        seen = {}
        for d, v in zip(self.dates, self.ljjz):
            seen[d.year] = (d, v)  # 每年最后一个点
        prev = self.ljjz[0]
        years = sorted(seen)
        for i, y in enumerate(years):
            d, v = seen[y]
            out[y] = v / prev - 1
            prev = v
        return out

    def rolling_returns(self, window_years: float = 1.0):
        """滚动窗口收益率序列（每个交易日为起点的持有 window_years 年收益）"""
        out = []
        for i, d in enumerate(self.dates):
            j = self._value_on_or_before(d + timedelta(days=int(round(window_years * 365.25))))
            if j is None or j <= i:
                continue
            out.append(self.ljjz[j] / self.ljjz[i] - 1)
        return out

    @staticmethod
    def _pct(vals, q):
        if not vals:
            return None
        s = sorted(vals)
        k = (len(s) - 1) * q
        lo, hi = math.floor(k), math.ceil(k)
        if lo == hi:
            return s[int(k)]
        return s[lo] * (hi - k) + s[hi] * (k - lo)

    def rolling_summary(self, window_years: float = 1.0):
        r = self.rolling_returns(window_years)
        if len(r) < 30:
            return None
        return {
            "window_years": window_years,
            "samples": len(r),
            "worst": min(r),
            "p10": self._pct(r, 0.10),
            "median": self._pct(r, 0.50),
            "p90": self._pct(r, 0.90),
            "best": max(r),
            "positive_prob": sum(1 for x in r if x > 0) / len(r),
        }

    # ---------- M2 ----------
    def daily_returns(self):
        out = []
        for i in range(1, self.n):
            p = self.ljjz[i - 1]
            if p > 0:
                out.append((self.dates[i], self.ljjz[i] / p - 1))
        return out

    def volatility(self, years: float | None = None):
        """年化波动（日收益标准差 × √252）"""
        sub = self if years is None else self.window(years)
        if sub is None:
            return None
        dr = [r for _, r in sub.daily_returns()]
        if len(dr) < 20:
            return None
        m = sum(dr) / len(dr)
        var = sum((x - m) ** 2 for x in dr) / (len(dr) - 1)
        return math.sqrt(var) * math.sqrt(252)

    def downside_vol(self, years: float | None = None):
        sub = self if years is None else self.window(years)
        if sub is None:
            return None
        neg = [r for _, r in sub.daily_returns() if r < 0]
        if len(neg) < 10:
            return None
        m = sum(neg) / len(neg)
        var = sum((x - m) ** 2 for x in neg) / (len(neg) - 1)
        return math.sqrt(var) * math.sqrt(252)

    def sharpe(self, years=None, rf: float = 0.02):
        c, v = self.cagr(years), self.volatility(years)
        if c is None or not v:
            return None
        return (c - rf) / v

    def sortino(self, years=None, rf: float = 0.02):
        c, dv = self.cagr(years), self.downside_vol(years)
        if c is None or not dv:
            return None
        return (c - rf) / dv

    def drawdown_series(self):
        """返回 [(date, dd%)]，dd 为相对历史最高点的回撤（<=0）"""
        out, peak = [], -1.0
        for d, v in zip(self.dates, self.ljjz):
            peak = max(peak, v)
            out.append((d, v / peak - 1 if peak > 0 else 0.0))
        return out

    def max_drawdown(self, years: float | None = None):
        sub = self if years is None else self.window(years)
        if sub is None or sub.n < 20:
            return None
        peak_v, peak_d = -1.0, sub.dates[0]
        worst = None  # (depth, peak_date, trough_date)
        trough_v, trough_d = None, None
        for d, v in zip(sub.dates, sub.ljjz):
            if v > peak_v:
                peak_v, peak_d = v, d
            dd = v / peak_v - 1 if peak_v > 0 else 0.0
            if worst is None or dd < worst[0]:
                worst = (dd, peak_d, d)
                trough_v, trough_d = v, d
        if worst is None:
            return None
        depth, pd_, td = worst
        # 修复：谷底之后首次 >= 前高净值
        rec_date, rec_idx = None, None
        for i in range(sub.dates.index(td) + 1, sub.n):
            if sub.ljjz[i] >= peak_v:
                rec_date, rec_idx = sub.dates[i], i
                break
        days_trough = (td - pd_).days
        days_recover = (rec_date - td).days if rec_date else (sub.end - td).days
        return {
            "mdd": depth,
            "peak_date": pd_.isoformat(),
            "trough_date": td.isoformat(),
            "days_peak_to_trough": days_trough,
            "recovered": rec_date is not None,
            "recovery_date": rec_date.isoformat() if rec_date else None,
            "days_trough_to_recover": days_recover,
            "pending_days": None if rec_date else (sub.end - td).days,
        }

    def rolling_mdd(self, window_years: float = 1.0):
        """滚动窗口内的最大回撤**深度分布**（正数 = 跌幅，越大越深）

        回答子皓的问题：「持有一年，回撤大概落在什么范围、极端能有多深」。

        输出分位按**深度**口径（不是负数分位），语义是：
          p50   = 一半的持有一年窗口，回撤不超过这个深度
          p90   = 90% 的窗口不超过（一般情形下的"大概范围上限"）
          p95   = 95% 的窗口不超过（**极端情形**，子皓要的口径）
          worst = 历史最差
        """
        span = int(round(window_years * 365.25))
        depths = []
        for i in range(self.n):
            j = self._value_on_or_before(self.dates[i] + timedelta(days=span))
            if j is None or j <= i:
                continue
            peak, worst = -1.0, 0.0
            for k in range(i, j + 1):
                peak = max(peak, self.ljjz[k])
                worst = min(worst, self.ljjz[k] / peak - 1)
            depths.append(-worst)  # 转成正数深度
        if len(depths) < 30:
            return None
        return {
            "window_years": window_years,
            "samples": len(depths),
            "median": self._pct(depths, 0.50),
            "p90": self._pct(depths, 0.90),
            "p95": self._pct(depths, 0.95),
            "worst": max(depths),
            "mildest": min(depths),
        }

    def mdd_range(self, window_years: float = 1.0):
        """一句话式「回撤范围」（子皓 2026-12：只要范围就够，不用单点值）"""
        d = self.rolling_mdd(window_years)
        if not d:
            return None
        return {
            "typical": f"{d['median']:.0%}",
            "normal_upper": f"{d['p90']:.0%}",
            "extreme": f"{d['p95']:.0%}",
            "worst": f"{d['worst']:.0%}",
            "text": (f"持有{window_years:g}年：典型回撤 {d['median']:.0%}，"
                     f"90% 情况不超 {d['p90']:.0%}，P95 极端 {d['p95']:.0%}，"
                     f"历史最差 {d['worst']:.0%}"),
        }

    def drawdown_cycles(self, threshold: float = 0.10):
        """完整回撤周期：从创新高 → 跌破 threshold → 回到前高（未回则 pending）。

        注意：若一个历史高点长期未被超越（如 2021 顶后连跌 4 年），这里只会
        产生「一个」超长周期，不反映中途多次下跌。要数「经历几次大坑」用
        drawdown_segments；要问「持有一年最坏多深」用 rolling_mdd。
        """
        events, peak_v, peak_d = [], -1.0, None
        in_dd = False
        cur = None
        for d, v in zip(self.dates, self.ljjz):
            if not in_dd and v > peak_v:
                peak_v, peak_d = v, d
            dd = v / peak_v - 1 if peak_v > 0 else 0.0
            if not in_dd:
                if dd <= -threshold:
                    in_dd = True
                    cur = {"peak_date": peak_d.isoformat(), "peak_value": peak_v,
                           "trough_date": d.isoformat(), "mdd": dd}
            else:
                if dd < cur["mdd"]:
                    cur["mdd"] = dd
                    cur["trough_date"] = d.isoformat()
                if dd >= -0.001:
                    cur["recovery_date"] = d.isoformat()
                    cur.update(self._fill_event(cur))
                    events.append(cur)
                    in_dd, cur = False, None
        if in_dd and cur:
            cur["recovery_date"] = None
            cur.update(self._fill_event(cur))
            events.append(cur)
        return sorted(events, key=lambda e: e["peak_date"])

    def drawdown_segments(self, threshold: float = 0.15, rebound: float = 0.5):
        """分段回撤：即使前一个坑没填平，只要从谷底回升超过 rebound(相对跌幅比例)
        就视为「这一段坑结束」，以回升途中的新高为下一段锚点。

        这样长熊市能被切成多次可辨认的下跌，而不是笼统一个 -62%/2114 天。
        """
        segs = []
        anchor_v, anchor_d = self.ljjz[0], self.dates[0]
        cur = None
        for d, v in zip(self.dates, self.ljjz):
            if v > anchor_v:
                anchor_v, anchor_d = v, d
            dd = v / anchor_v - 1 if anchor_v > 0 else 0.0
            if cur is None:
                if dd <= -threshold:
                    cur = {"peak_date": anchor_d.isoformat(), "peak_value": anchor_v,
                           "trough_date": d.isoformat(), "mdd": dd}
            else:
                if dd < cur["mdd"]:
                    cur["mdd"] = dd
                    cur["trough_date"] = d.isoformat()
                # 从谷底回升超过跌幅的 rebound 比例 → 本段收尾
                elif dd >= cur["mdd"] * (1 - rebound) and cur["mdd"] <= -threshold:
                    cur["recovery_date"] = d.isoformat()
                    cur.update(self._fill_event(cur))
                    segs.append(cur)
                    cur = None
                    anchor_v, anchor_d = v, d
        if cur is not None:
            cur["recovery_date"] = None
            cur.update(self._fill_event(cur))
            segs.append(cur)
        return sorted(segs, key=lambda e: e["peak_date"])

    def _fill_event(self, cur):
        td, pd_ = _pdate(cur["trough_date"]), _pdate(cur["peak_date"])
        rd = _pdate(cur["recovery_date"]) if cur.get("recovery_date") else None
        return {
            "days_to_trough": (td - pd_).days,
            "days_to_recover": (rd - td).days if rd else None,
            "pending_days": None if rd else (self.end - td).days,
        }

    def calmar(self, years: float | None = None):
        c, m = self.cagr(years), self.max_drawdown(years)
        if c is None or not m or not m["mdd"]:
            return None
        return c / abs(m["mdd"])

    # ---------- 汇总 ----------
    def summary(self, rfr=0.02):
        full_years = (self.end - self.start).days / 365.25
        return {
            "range": {"start": self.start.isoformat(), "end": self.end.isoformat(),
                      "n_days": self.n, "years": round(full_years, 2)},
            "cagr": {k: self.cagr(v) for k, v in
                     [("1y", 1), ("3y", 3), ("5y", 5), ("all", None)]},
            "yearly": self.yearly_returns(),
            "rolling_1y": self.rolling_summary(1.0),
            "rolling_3y": self.rolling_summary(3.0),
            "mdd": {"all": self.max_drawdown(None), "3y": self.max_drawdown(3)},
            "rolling_1y_mdd": self.rolling_mdd(1.0),
            "rolling_3y_mdd": self.rolling_mdd(3.0),
            "drawdown_cycles_10pct": self.drawdown_cycles(0.10),
            "drawdown_segments_15pct": self.drawdown_segments(0.15, 0.5),
            "vol": {"1y": self.volatility(1), "3y": self.volatility(3), "all": self.volatility(None)},
            "sharpe": {"3y": self.sharpe(3, rfr), "all": self.sharpe(None, rfr)},
            "sortino": {"3y": self.sortino(3, rfr), "all": self.sortino(None, rfr)},
            "calmar": {"3y": self.calmar(3), "all": self.calmar(None)},
        }
