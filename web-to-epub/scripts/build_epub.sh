#!/usr/bin/env bash
# 按 urls.txt（一行一个 URL，顺序即章节顺序）合并成一本 EPUB
#
# 用法: build_epub.sh <urls.txt> <out.epub> "<书名>"
#   超过 10 页建议后台跑：nohup bash build_epub.sh ... &   （70 页 ≈ 3~4 分钟）
set -u
URLS_FILE="${1:?用法: build_epub.sh <urls.txt> <out.epub> \"<书名>\"}"
OUT="${2:?缺输出路径}"
TITLE="${3:-}"
LOG="${OUT%.epub}.log"

CH=$(ls /root/.cache/ms-playwright/chromium-*/chrome-linux64/chrome \
        /root/.trash-slim/ms-playwright/chromium-*/chrome-linux64/chrome 2>/dev/null | head -1)
[ -z "$CH" ] && CH=$(find / -maxdepth 8 -name chrome -type f -perm -u+x 2>/dev/null | head -1)
[ -z "$CH" ] && { echo "找不到 chrome"; exit 1; }
export PUPPETEER_EXECUTABLE_PATH="$CH"

mapfile -t URLS < "$URLS_FILE"
echo "chrome : $CH"
echo "页面数 : ${#URLS[@]}"
echo "输出   : $OUT"
echo "书名   : ${TITLE:-（自动取首篇）}"
echo "日志   : $LOG"

rm -f "$OUT"
ARGS=()
[ -n "$TITLE" ] && ARGS+=(--cover --title="$TITLE")

percollate epub --no-sandbox "${ARGS[@]}" -o "$OUT" "${URLS[@]}" > "$LOG" 2>&1
rc=$?

echo "percollate exit=$rc"
echo "成功页次数: $(grep -c '✓' "$LOG" 2>/dev/null)（每页 2 次：抓取+增强）"
FAILS=$(grep -c '✗' "$LOG" 2>/dev/null || echo 0)
echo "失败页数  : $FAILS"
[ "$FAILS" != "0" ] && grep '✗' "$LOG" | head -10
[ -s "$OUT" ] && ls -la "$OUT" || { echo "NO OUTPUT，看 $LOG"; exit 1; }
echo
echo "下一步: python3 clean_epub_meta.py $OUT --lang auto --strip-suffix \"<站点名>\""
