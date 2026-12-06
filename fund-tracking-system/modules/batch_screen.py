#!/usr/bin/env python3
"""modules/batch_screen.py — 批量过淘汰清单：先把该出局的砍掉

子皓 2026-12：「30 只的池子先快筛过一遍，只对活下来的做深度核。」

流程：
  1. 读池子（默认 /tmp/fund_pool.json，由 scripts/build_pool.py 生成）
  2. 逐只跑 screen()：快筛默认；--deep 深度核；--narrative 加季报原文对账
  3. 单只失败只记失败原因，不中断整批（失败要能被看见，不能静默少一只）
  4. 结果落 /tmp/fund_screen/<时间戳>/results.json + summary.md，并打印表格

关键设计：
  - 被动/类固收（指数、ETF 联接、货币、纯债）不套主动基金淘汰标准，
    单独归到「不适用」，否则会把「指数基金复制指数」判成大罪。
  - 每只都记 source（持仓/自选/手动），方便报告里区分「我在持有的」和「我在看的」。

用法：
    python3 modules/batch_screen.py                    # 快筛整个池子
    python3 modules/batch_screen.py --deep             # 深度核（含 Y1/Y2/Y3）
    python3 modules/batch_screen.py --codes 005827,010624
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.screener import screen, print_human   # noqa: E402

POOL_PATH = os.environ.get("FUND_POOL", "/tmp/fund_pool.json")
OUT_ROOT = os.environ.get("FUND_SCREEN_DIR", "/tmp/fund_screen")


def load_pool(codes=None):
    if codes:
        return [{"code": c, "name": "", "source": "手动"} for c in codes]
    if not os.path.exists(POOL_PATH):
        raise SystemExit(f"没有池子文件 {POOL_PATH}：先跑 python3 scripts/build_pool.py")
    with open(POOL_PATH, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    deep = "--deep" in argv
    narrative = "--narrative" in argv
    codes = None
    if "--codes" in argv:
        codes = [c.strip() for c in argv[argv.index("--codes") + 1].split(",") if c.strip()]
    pool = load_pool(codes)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join(OUT_ROOT, ts)
    os.makedirs(out_dir, exist_ok=True)

    results, failures = [], []
    for i, x in enumerate(pool, 1):
        code = str(x["code"])
        t0 = time.time()
        print(f"[{i}/{len(pool)}] {code} {x.get('name','')[:20]} …", flush=True)
        try:
            res = screen(code, deep=deep, narrative=narrative)
            res["source"] = x.get("source", "")
            res["elapsed_s"] = round(time.time() - t0, 1)
            results.append(res)
            print(f"    → {res['emoji']} {res['verdict']}（{res['elapsed_s']}s）{res['summary'][:60]}",
                  flush=True)
        except Exception as e:                       # noqa: BLE001
            failures.append({"code": code, "name": x.get("name", ""),
                             "source": x.get("source", ""), "error": f"{type(e).__name__}: {e}"})
            print(f"    → ⚠️ 失败：{type(e).__name__}: {e}", flush=True)

    payload = {"generated_at": datetime.now().isoformat(timespec="seconds"),
               "deep": deep, "narrative": narrative, "pool_size": len(pool),
               "results": results, "failures": failures}
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    lines = _summary_md(payload)
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write(lines)
    print("\n" + lines)
    print(f"\n落盘：{out_dir}/results.json , {out_dir}/summary.md")
    return 0


def _fmt(v, kind="pct"):
    if v is None:
        return "—"
    return f"{v:+.1%}" if kind == "pct" else f"{v:.1f}"


def _summary_md(payload):
    rs = payload["results"]
    order = {"出局": 0, "观察": 1, "通过": 2, "不适用": 3}
    rs = sorted(rs, key=lambda r: (order.get(r["verdict"], 9), r["code"]))
    out = [f"# 淘汰清单批量结果（{payload['generated_at']}）",
           f"\n池子 {payload['pool_size']} 只：出局 {sum(1 for r in rs if r['verdict']=='出局')}、"
           f"观察 {sum(1 for r in rs if r['verdict']=='观察')}、"
           f"通过 {sum(1 for r in rs if r['verdict']=='通过')}、"
           f"不适用 {sum(1 for r in rs if r['verdict']=='不适用')}"
           + (f"、取数失败 {len(payload['failures'])}" if payload["failures"] else ""),
           "\n| 判定 | 代码 | 名称 | 类型 | 来源 | 触发项 | 关键数字 |",
           "|---|---|---|---|---|---|---|"]
    for r in rs:
        hits = [(it["name"] + ("(观察)" if it["level"] == "观察" else ""))
                for it in r["items"] if it["status"] is True]
        key = next((it["detail"] for it in r["items"]
                    if it["status"] is True and it["id"] == "R1"), "")
        if not key:
            key = next((it["detail"] for it in r["items"] if it["status"] is True), "")
        key = str(key).replace("|", "/").split("　→")[0][:70]
        out.append(f"| {r['emoji']} {r['verdict']} | {r['code']} | {r['name']} | {r['type']} | "
                   f"{r.get('source','')} | {'、'.join(hits) or '—'} | {key or '—'} |")
    if payload["failures"]:
        out.append("\n## 取数失败（未判定，不是通过）")
        for f in payload["failures"]:
            out.append(f"- {f['code']} {f['name']}：{f['error']}")
    out.append("\n> ⚠️ 「通过」= 已查项均未触发否决，不等于「没问题」；"
               "快筛模式下 R3/Y1/Y2/Y3/R6 未查，要看深度核结果。")
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
