#!/usr/bin/env python3
"""scripts/build_pool.py — 维护「我的基金 List」：持仓 + 自选 + 手动补充

子皓 2026-12 原话：
  「我买入的基金很多都不是在天天基金上，所以需要你维护一个 List，
    包含我重点持仓以及最近关注的这三类基金。」

三类来源：
  1. ACCOUNT_HOLDING：天天基金账户里实际持有的（ptype=fund，剔除投顾 tg / 活期宝 hqb）
  2. TTFUND_FAVOR_ZX：天天基金自选（= 最近关注的）
  3. 命令行补进来的代码（场外/其他平台持有、以及评估过的样本基金）

⚠️ 持仓属于隐私：清单只落 /tmp/fund_pool.json 和 /tmp/fund_screen/，
   绝不写进 skill 目录、不进公开仓。

用法：
    python3 scripts/build_pool.py                    # 持仓 + 自选
    python3 scripts/build_pool.py 005827 010624      # 再补代码
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.ttfund import TTSkillError, invoke      # noqa: E402

POOL_PATH = os.environ.get("FUND_POOL", "/tmp/fund_pool.json")


def _retry(fn, tries=4, wait=4):
    """ttskill 在 ECS 上偶发 fetch failed（实测一次就好），必须重试"""
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:                       # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(wait * (i + 1))
    raise TTSkillError(f"重试 {tries} 次仍失败：{last}")


def from_holdings():
    # ACCOUNT_HOLDING 的 action 是 holding_list（不是 query）
    from lib.ttfund import invoke as _inv
    payload, fp = _retry(lambda: _inv("ACCOUNT_HOLDING", "holding_list", {},
                                      raw_dir="/tmp/fund_raw"))
    out = []
    for x in payload.get("holding_list_result") or []:
        if (x.get("ptype") or "").lower() != "fund":
            continue
        out.append({"code": x.get("fundCode"), "name": x.get("fundName"), "source": "持仓"})
    return out


def from_favorites():
    payload, fp = _retry(lambda: invoke("TTFUND_FAVOR_ZX", "query",
                                        {"zx_query": {"requestType": 7}}, raw_dir="/tmp/fund_raw"))
    out = []
    body = payload if isinstance(payload, dict) else {}
    # 返回结构在不同版本间有差异：尽量宽地捞 fund code / name
    stack = [body]
    seen = set()
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            code = cur.get("fcode") or cur.get("FCODE") or cur.get("fundCode")
            name = cur.get("shortname") or cur.get("SHORTNAME") or cur.get("fundName") or cur.get("name")
            if code and str(code).isdigit() and len(str(code)) == 6 and str(code) not in seen:
                seen.add(str(code))
                out.append({"code": str(code), "name": name or "", "source": "自选"})
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return out


def main():
    pool = []
    for fn, label in ((from_holdings, "持仓"), (from_favorites, "自选")):
        try:
            got = fn()
            print(f"✔ {label}：{len(got)} 只")
            pool.extend(got)
        except Exception as e:                        # noqa: BLE001
            print(f"✘ {label} 拉取失败（不静默跳过，清单不完整要能被看到）：{e}")

    for c in sys.argv[1:]:
        pool.append({"code": c.strip(), "name": "", "source": "手动"})

    # 去重（保留第一次出现的 source）
    merged = {}
    for x in pool:
        c = str(x["code"]).strip()
        if not c:
            continue
        if c in merged:
            if x["source"] not in merged[c]["source"]:
                merged[c]["source"] += "/" + x["source"]
            continue
        merged[c] = {"code": c, "name": x.get("name") or "", "source": x["source"]}

    os.makedirs(os.path.dirname(POOL_PATH), exist_ok=True)
    with open(POOL_PATH, "w", encoding="utf-8") as f:
        json.dump(list(merged.values()), f, ensure_ascii=False, indent=1)

    print(f"\n池子共 {len(merged)} 只 → {POOL_PATH}")
    for x in merged.values():
        print(f"  {x['code']}  {x['name'][:28]:<30}{x['source']}")


if __name__ == "__main__":
    main()
