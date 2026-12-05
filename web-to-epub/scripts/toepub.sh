#!/usr/bin/env bash
# toepub — 网页转 EPUB（percollate 封装）
#
# 用法：
#   toepub <输出.epub> <URL> [URL...]
#   toepub --md <输出.md> <URL>                 # 转 Markdown
#   EPUB_TITLE="书名" toepub out.epub URL...    # 指定书名（会自动生成封面）
#   EPUB_LANG=zh-CN toepub out.epub URL         # 强制语言标记（默认 auto 探测）
#
# 处理的三个坑：
#   1) percollate 自带 puppeteer 未下载 Chromium → 复用系统 chrome（PUPPETEER_EXECUTABLE_PATH）
#   2) root 下 Chrome 必须 --no-sandbox
#   3) 语言探测会把中文页标 en-us → 产出后重写 content.opf 的 dc:language
set -u

LANG_CODE="${EPUB_LANG:-auto}"
TITLE="${EPUB_TITLE:-}"
MODE="epub"
if [ "${1:-}" = "--md" ]; then MODE="md"; shift; fi
[ $# -lt 2 ] && { echo "用法: toepub [--md] <输出文件> <URL> [URL...]"; exit 1; }

OUT="$1"; shift
URLS=("$@")

# 1) 找 chromium
CH="${PUPPETEER_EXECUTABLE_PATH:-}"
if [ -z "$CH" ]; then
  CH=$(ls /root/.cache/ms-playwright/chromium-*/chrome-linux64/chrome \
          /root/.trash-slim/ms-playwright/chromium-*/chrome-linux64/chrome 2>/dev/null | head -1)
fi
[ -z "$CH" ] && CH=$(find / -maxdepth 8 -name chrome -type f -perm -u+x 2>/dev/null | head -1)
[ -z "$CH" ] && { echo "找不到 chrome 可执行文件"; exit 1; }
export PUPPETEER_EXECUTABLE_PATH="$CH"

echo "chrome : $CH"
echo "输出   : $OUT  ($MODE, lang=$LANG_CODE)"
echo "页面   : ${#URLS[@]} 个"

ARGS=()
[ -n "$TITLE" ] && [ "$MODE" = "epub" ] && ARGS+=(--cover --title="$TITLE")

percollate "$MODE" --no-sandbox "${ARGS[@]}" -o "$OUT" "${URLS[@]}" || { echo "percollate 失败"; exit 1; }
[ -s "$OUT" ] || { echo "产出为空"; exit 1; }

# 2) EPUB 语言修正（python zipfile 重打包，mimetype 首位不压缩）
if [ "$MODE" = "epub" ]; then
  python3 - "$OUT" "$LANG_CODE" <<'PY'
import re, sys, zipfile, shutil
path, lang = sys.argv[1], sys.argv[2]
tmp = path + ".tmp"
detected = [None]
auto = (lang == "auto")
changed = False
with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
    names = sorted(zin.namelist(), key=lambda n: 0 if n == "mimetype" else 1)
    for name in names:
        data = zin.read(name)
        if auto and name.endswith(".xhtml") and detected[0] is None:
            m = re.search(rb'<html[^>]*?\blang="([^"]+)"', data, re.S)
            if m:
                detected[0] = m.group(1).decode()
        if name.endswith("content.opf"):
            target = lang if not auto else (detected[0] or "en")
            new = re.sub(rb"<dc:language>[^<]*</dc:language>",
                         ("<dc:language>%s</dc:language>" % target).encode(), data)
            changed = new != data
            data = new
        comp = zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
        zout.writestr(name, data, compress_type=comp)
shutil.move(tmp, path)
print("dc:language →", lang if not auto else (detected[0] or "en"),
      "(自动探测)" if auto else "", "(已改写)" if changed else "(本来就是)")
PY
fi

echo
echo "=== 完成 ==="
ls -la "$OUT"
if [ "$MODE" = "epub" ]; then
  echo "章节: $(unzip -l "$OUT" | grep -cE '\.xhtml$')  图片: $(unzip -l "$OUT" | grep -cE '\.(png|jpg|jpeg|gif|svg)$')  语言: $(unzip -p "$OUT" OEBPS/content.opf 2>/dev/null | grep -o '<dc:language>[^<]*' | sed 's/.*>//')"
fi
