#!/usr/bin/env python3
"""免 build 的 mermaid 语法预检（mermaid.ink 主 + kroki 兜底）。

用法:  python3 verify_mermaid_syntax.py <markdown-file> [more.md ...]
退出码: 0 = 全部通过, 1 = 有失败块

为什么需要它：npm run build 不会校验 mermaid 语法（渲染在浏览器端），
而「起 preview + playwright」成本较高。这个脚本在构建前就能筛掉语法错。

⚠️ 关键坑（2026-11-01 实测）：mermaid.ink 不带浏览器 User-Agent 会返回
HTTP 403，看起来像「所有图语法错误」，其实只是服务端拒绝——所以必须带 UA。

注意：本脚本只验语法，不验「渲染后是否被 BlogLayout 的复制按钮污染」，
最终验收仍要用 skill 里的 playwright 断言（.mermaid-wrapper svg 无
aria-roledescription="error"）。
"""
import base64
import re
import sys
import urllib.request
import zlib

UA = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def via_ink(src: str) -> bytes:
    enc = base64.urlsafe_b64encode(src.encode()).decode()
    req = urllib.request.Request(f"https://mermaid.ink/svg/{enc}", headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def via_kroki(src: str) -> bytes:
    data = base64.urlsafe_b64encode(zlib.compress(src.encode(), 9)).decode()
    req = urllib.request.Request(f"https://kroki.io/mermaid/svg/{data}", headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def check(path: str):
    txt = open(path, encoding="utf-8").read()
    blocks = re.findall(r"```mermaid\n(.*?)```", txt, re.S)
    print(f"{path}: {len(blocks)} mermaid block(s)")
    bad = []
    for i, b in enumerate(blocks, 1):
        msg = "FAIL (no channel tried)"
        for name, fn in (("ink", via_ink), ("kroki", via_kroki)):
            try:
                svg = fn(b)
                if b"<svg" in svg[:3000]:
                    msg = f"OK via {name} ({len(svg)} bytes)"
                    break
                msg = f"FAIL ({name}: response has no <svg>)"
            except Exception as e:  # noqa: BLE001 - 兜底另一通道
                msg = f"FAIL ({name}: {e})"
        print(f"  [{i}] {msg}")
        if not msg.startswith("OK"):
            bad.append(i)
    return bad


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    failed = {}
    for p in sys.argv[1:]:
        bad = check(p)
        if bad:
            failed[p] = bad
    if failed:
        print(f"FAILED blocks: {failed}")
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
