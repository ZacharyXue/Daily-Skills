#!/usr/bin/env bash
# 一次性安装：percollate + /usr/local/bin/toepub
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"

echo "== 1/3 检查 node/npm =="
node -v; npm -v

echo "== 2/3 安装 percollate（跳过 puppeteer 自带 Chromium 下载）=="
export PUPPETEER_SKIP_DOWNLOAD=true PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
npm install -g percollate --registry=https://registry.npmmirror.com
percollate --version

echo "== 3/3 落地 toepub =="
install -m 0755 "$HERE/toepub.sh" /usr/local/bin/toepub
which toepub

echo
echo "== 找 chrome（percollate 自己没下载，得复用系统 chromium）=="
for p in /root/.cache/ms-playwright/chromium-*/chrome-linux64/chrome \
         /root/.trash-slim/ms-playwright/chromium-*/chrome-linux64/chrome; do
  [ -x "$p" ] && echo "  找到: $p" && FOUND=1
done
[ "${FOUND:-0}" = "1" ] || echo "  ⚠️ 没找到 chrome：toepub 运行时会 find 兜底，仍失败就装 playwright chromium"

echo
echo "自检：toepub 需要 python3（zipfile 重打包用）+ unzip（校验用）"
command -v python3 >/dev/null && echo "  python3 ok"
command -v unzip   >/dev/null && echo "  unzip ok" || echo "  ⚠️ 缺 unzip（仅校验脚本需要）"
echo
echo "装完。用法: toepub /tmp/out.epub https://example.com/doc"
