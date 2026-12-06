#!/usr/bin/env python3
"""ttskill 业务包手动升级（绕过 ttskill skill update 的 fetch failed）

背景：ttskill 内置的 download 走 Node fetch，在 ECS 上稳定报 `fetch failed`；
但同样 URL 用 curl 正常 200。故手动下载 zip → 解压到 <skills>/<ID>/<version>/ → 更新 index.json。

用法：
  python3 manual_skill_update.py            # 只报告落后的包
  python3 manual_skill_update.py --apply    # 实际升级
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = os.path.expanduser("~/.local/share/ttfund-skills")
SKILLS_DIR = os.path.join(BASE, "skills")
INDEX = os.path.join(SKILLS_DIR, "index.json")
LIST_API = ("https://skills.tiantianfunds.com/ai-smart-skill-service/"
            "openapi/skill-package/list?env=prod")


def fetch_json(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def download(url, dest, timeout=60, tries=4, fatal=True):
    """curl 下载；ECS 上 SSL/丢包偶发（exit 35/28），短超时+重试即恢复。"""
    last = None
    for i in range(tries):
        p = subprocess.run(
            ["curl", "-sL", "--max-time", str(timeout), "-o", dest, url],
            capture_output=True, text=True,
        )
        if p.returncode == 0 and os.path.exists(dest) and os.path.getsize(dest) > 0:
            return os.path.getsize(dest)
        last = f"rc={p.returncode} {p.stderr[:120]}"
        time.sleep(1.5 * (i + 1))
    if fatal:
        raise RuntimeError(f"download failed after {tries} tries: {url} ({last})")
    print(f"     ⚠️ 非关键文件下载失败: {os.path.basename(dest)} ({last})")
    return 0


def main():
    apply = "--apply" in sys.argv
    idx = json.load(open(INDEX))
    local = {s["skill_id"]: s for s in idx["skills"]}
    remote = {it["skill_id"]: it for it in fetch_json(LIST_API)["data"]["items"]}

    todo = [(k, local[k]["version"], remote[k]["version"], remote[k])
            for k in local if k in remote and local[k]["version"] != remote[k]["version"]]

    if not todo:
        print("全部已是最新")
        return

    print(f"落后 {len(todo)} 个包:")
    for k, lv, nv, _ in todo:
        print(f"  {k}: {lv} -> {nv}")
    if not apply:
        print("\n(dry-run；加 --apply 执行)")
        return

    for sid, lv, nv, it in todo:
        vdir = os.path.join(SKILLS_DIR, sid, nv)
        if os.path.isdir(vdir):
            shutil.rmtree(vdir)
        os.makedirs(vdir, exist_ok=True)

        zip_path = os.path.join(vdir, "package.zip")
        size = download(it["urls"]["download"], zip_path)
        subprocess.run(["unzip", "-qo", zip_path, "-d", vdir], check=True)
        # 保留包清单，便于校验
        dl_manifest = os.path.join(vdir, "package-manifest.json")
        download(it["urls"]["manifest"], dl_manifest, fatal=False)

        entry = {
            "skill_id": sid,
            "package_name": it["package_name"],
            "version": nv,
            "sha256": it["sha256"],
            "status": "enabled",
            "env": "prod",
            "size_bytes": it["size_bytes"],
            "files": it["files"],
            "install_path": vdir,
            "installed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        }
        idx["skills"] = [s for s in idx["skills"] if s["skill_id"] != sid] + [entry]
        print(f"  ✅ {sid} {lv} -> {nv} ({size}B)")

    json.dump(idx, open(INDEX, "w"), ensure_ascii=False, indent=2)
    print(f"\nindex.json 已更新：{INDEX}")


if __name__ == "__main__":
    main()
