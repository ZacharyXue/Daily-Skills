#!/usr/bin/env python3
"""lib/ttfund.py — ttskill invoke 封装 + 原始响应落盘 + 数据指纹

设计铁律（子皓 2026-12：重视数据来源，因为它可能是幻觉）：
1. **每次取数必落盘**，路径 `fund_raw/<code>_<api>_<ts>.json`，返回落盘路径。
2. **计算只读落盘文件**，不许二次调接口、不许凭记忆。
3. 每个落盘文件记录 `sha256 / bytes / fetched_at`，供报告挂指纹、供自检复现。
4. 失败向上抛明确异常（含 ttskill 的 stderr 原文），**绝不返回空 dict 假装成功**。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

TT_CMD = os.path.expanduser("~/.local/bin/ttskill")
RAW_DIR = os.environ.get("FUND_RAW_DIR", "/tmp/fund_raw")


class TTSkillError(RuntimeError):
    pass


def _ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def file_fingerprint(path):
    """文件指纹：给报告挂「数据来源」用"""
    b = open(path, "rb").read()
    return {
        "path": path,
        "bytes": len(b),
        "sha256": hashlib.sha256(b).hexdigest(),
        "fetched_at": datetime.fromtimestamp(os.path.getmtime(path), timezone.utc)
        .astimezone().strftime("%Y-%m-%d %H:%M:%S"),
    }


def invoke(skill_id, action, body, *, timeout=180, raw_dir=None, tries=5):
    """调 ttskill 并落盘原始响应。返回 (payload_dict, fingerprint_dict)

    payload = 解包后的 `data.raw_result.body`（ttskill 的统一信封）

    ⚠️ ttskill 的 Node fetch 在 ECS 上偶发 `fetch failed`（与 `skill update` 同源问题），
    但下一次调用通常就好了 → 内建重试，别把一次丢包当成接口坏或登录失效。
    """
    raw_dir = _ensure_dir(raw_dir or RAW_DIR)
    env = dict(os.environ, PATH=os.path.expanduser("~/.local/bin") + ":" + os.environ.get("PATH", ""))
    last_err, d = None, None
    for attempt in range(tries):
        proc = subprocess.run(
            [TT_CMD, "invoke", skill_id, "--action", action, "--body", json.dumps(body, ensure_ascii=False)],
            capture_output=True, text=True, timeout=timeout, env=env,
        )
        if proc.returncode != 0:
            last_err = f"rc={proc.returncode}: {(proc.stderr or proc.stdout)[:300]}"
            # 版本问题重试无用，直接抛
            if "skill_version_required" in (proc.stdout + proc.stderr):
                raise TTSkillError(f"{skill_id}.{action} 业务包版本落后，先跑 manual_skill_update.py --apply")
            if attempt < tries - 1:
                time.sleep(3 * (attempt + 1))   # 实测第 3 次才恢复，间隔要给足
                continue
            raise TTSkillError(f"{skill_id}.{action} 失败（重试 {tries} 次）: {last_err}")
        try:
            d = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            last_err = f"返回非 JSON: {e}; head={proc.stdout[:200]}"
            if attempt < tries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise TTSkillError(f"{skill_id}.{action} {last_err}")
        break

    # 统一信封：data.raw_result.body → {data, expansion}
    try:
        payload = d["data"]["raw_result"]["body"]
    except (KeyError, TypeError):
        raise TTSkillError(f"{skill_id}.{action} 信封结构异常，顶层 keys={list(d)}")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    code = body.get("fcode") or body.get("fund_id") or body.get("query") or "x"
    path = os.path.join(raw_dir, f"{code}_{skill_id}_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return payload, file_fingerprint(path)


def find_cached(code, api, *, max_age_hours=6, raw_dir=None):
    """复用当天已落盘的原始响应（设计原则③：计算只读落盘文件）

    ttskill 的 fetch 偶发丢包，同一只基金一天内反复调接口没必要也不稳。
    返回 (payload, fingerprint) 或 None。
    """
    raw_dir = raw_dir or RAW_DIR
    if not os.path.isdir(raw_dir):
        return None
    now = time.time()
    best = None
    for fn in os.listdir(raw_dir):
        if not (fn.startswith(f"{code}_{api}_") and fn.endswith(".json")):
            continue
        p = os.path.join(raw_dir, fn)
        age_h = (now - os.path.getmtime(p)) / 3600
        if age_h > max_age_hours:
            continue
        if best is None or os.path.getmtime(p) > os.path.getmtime(best):
            best = p
    if not best:
        return None
    try:
        d = json.loads(open(best, encoding="utf-8").read())
        payload = d["data"]["raw_result"]["body"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    fp = file_fingerprint(best)
    fp["from_cache"] = True
    return payload, fp


def envelope_get(payload):
    """BASE_INFOS 的富档案在 body.data(基本情况) + body.expansion(全档案)

    ⚠️ body['data'] 是 **List** 不是 dict；富档案在 body['expansion']。
    """
    basic = payload.get("data")
    if isinstance(basic, list):
        basic = basic[0] if basic else {}
    return basic or {}, payload.get("expansion") or {}


def verify_identity(code, raw_dir=None):
    """铁律：任何 code 先验身份（6 位码极易错一位）"""
    payload, fp = invoke("TTFUND_SEARCH", "query",
                         {"query": code, "search_type": "fund"}, raw_dir=raw_dir)
    cands = (payload.get("data") or {}).get("candidates") or []
    hit = next((c for c in cands if str(c.get("code")) == str(code)), None)
    if not hit:
        raise TTSkillError(f"代码 {code} 未在搜索结果中确认，候选="
                           f"{[c.get('code') for c in cands[:5]]}")
    return {"code": hit.get("code"), "name": hit.get("name"),
            "category": hit.get("category_name")}, fp


def base_infos(code, nav_range="ln", raw_dir=None, use_cache=True, max_age_hours=6):
    hit = find_cached(code, "TTFUND_BASE_INFOS", max_age_hours=max_age_hours,
                      raw_dir=raw_dir) if use_cache else None
    if hit:
        payload, fp = hit
    else:
        payload, fp = invoke("TTFUND_BASE_INFOS", "query",
                             {"fcode": code, "nav_range": nav_range}, raw_dir=raw_dir)
    basic, exp = envelope_get(payload)
    return {"basic": basic, "expansion": exp}, fp


def nav_items(code, raw_dir=None, use_cache=True, max_age_hours=6):
    """净值序列（成立以来）。返回 (items, fund_profile, fingerprint)"""
    hit = find_cached(code, "TTFUND_NAV_INFO", max_age_hours=max_age_hours,
                      raw_dir=raw_dir) if use_cache else None
    if hit:
        payload, fp = hit
    else:
        payload, fp = invoke("TTFUND_NAV_INFO", "query",
                             {"fund_id": code, "range": "ln"}, raw_dir=raw_dir)
    data = payload.get("data") or {}
    hist = data.get("nav_history") or {}
    items = hist.get("items") or []
    if not items:
        raise TTSkillError(f"{code} 净值序列为空")
    return items, data.get("fund_profile") or {}, fp


def _num(x):
    """接口数值多为字符串，可能含空串/百分号/--"""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(",", "")
    if s in ("", "--", "-", "null", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def to_float(x):
    return _num(x)


def pct(x):
    """接口里的百分比字段（"2.31" 表示 2.31%）→ 小数"""
    v = _num(x)
    return None if v is None else v / 100.0


def trend_by_period(rows, date_key="FSRQ", n=8):
    """历史序列（list）排序不可靠：按日期升序去重后取最近 n 期

    踩过的坑：holder_structure_history/asset_scale_history 等各基金内部
    排序方向不一致，直接 [-8:] 会取到最老的数据。
    """
    seen = {}
    for r in rows or []:
        d = r.get(date_key)
        if d:
            seen[d] = r
    return [seen[d] for d in sorted(seen)][-n:]


if __name__ == "__main__":
    # 连通性自检
    code = sys.argv[1] if len(sys.argv) > 1 else "005827"
    ident, fp0 = verify_identity(code)
    print("身份:", ident)
    items, prof, fp1 = nav_items(code)
    print("净值:", len(items), "条", items[0]["FSRQ"], "~", items[-1]["FSRQ"])
    print("指纹:", fp1["sha256"][:16], fp1["bytes"], "B")
