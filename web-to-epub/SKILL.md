---
name: web-to-epub
description: 把一个网站（或某目录下的全部文档页）转成单本 EPUB 给子皓离线阅读 — 爬清单→确认范围→percollate 合并→逐章校验。触发时机：用户说"这个网页转 EPUB""官网文档做成一本 EPUB""转成 epub 给到我"、给出文档站 URL 并想离线读。
version: 1.0.0
tags: [epub, percollate, 文档, 离线阅读, 爬取]
---

# 网页 / 文档站 → EPUB

把单页或整站文档转成一本 EPUB 交付给子皓（飞书 `MEDIA:` 直发）。本 skill 是**工具型**流程，不产出观点。

## 认知契约

- 交付前**不替子皓决定范围**：站点有多个版本目录时，先列清单 + 页数 + 建议方案，等他回 A/B/C 再转（2026-12 实测：volcano 站当前版 70 页 vs 历史版 429 页，他只想要当前版）。
- 抓不到的页面**如实报**：写出是哪几页、原因（IP 墙/登录/源站本身内容少），不用占位内容填充。
- 章节「内容偏少」要区分两种：① 源站本来就这么少（如索引页）② 抓取被截断。判定用「该页正文 < 400 字且源站同页也短」，报告里分开写。

## 改稿边界

- 自动改的只有机械项：`dc:language`、TOC 标题后缀（如 `简介 | Volcano`）、`mimetype` 顺序。改完必须在报告里列出改了什么。
- 正文内容一律不动（不删广告块、不改标题措辞）——需要定制排版就另出 CSS，不重写内容。

## 输出协议

- 交付时给一张核验表：书名 / 体积 / 章节数(实际/应有) / 目录条数 / 图片数 / 代码块数 / 正文字数 / zip 完整性 / mimetype 首项未压缩 / 语言标记。
- **章节数必须与实际页数逐一对上**，不报「大概齐」。薄页面单独点名。
- 交付下一步选项（分组目录 / 自定义封面 / 同时出 Markdown），不擅自做。

## 触发边界

- 说"抓一下这个网页内容/总结这篇" → 只做内容提取，不走本流程（用 `chinese-web-content`）。
- 说"导出 PDF" → 不适用（本 skill 是 EPUB；`percollate pdf` 同理但不做多页合书校验）。
- 需要登录态的站点（雪球/知识星球/内部系统） → 先说明需带 cookie，本流程默认不带。

## 环境依赖（一次性安装）

```bash
bash scripts/install.sh          # 装 percollate + 落地 /usr/local/bin/toepub
```

安装三个坑（已在 `install.sh` / `toepub` 里处理）：

| 坑 | 现象 | 处置 |
|---|---|---|
| puppeteer 自带 Chromium 没下载 | 运行时 `Could not find expected browser` | 装的时候 `PUPPETEER_SKIP_DOWNLOAD=true`，运行时用系统已有 chrome（`PUPPETEER_EXECUTABLE_PATH`） |
| root 跑 Chrome 必须 `--no-sandbox` | `Running as root without --no-sandbox is not supported` | 所有 percollate 调用加 `--no-sandbox` |
| 中文页 `dc:language` 被标成 `en-us` | Kindle 上中文字体/断词不对 | 产出后重写 `content.opf` 的 `dc:language`（`clean_epub_meta.py --lang auto` 从页面 `<html lang>` 取） |

> 本机没有 `zip` 命令（2026-12 实测）→ 重打包一律用 Python `zipfile`，且 `mimetype` 必须第一个条目且 `ZIP_STORED`（不压缩），否则阅读器可能不认。

## 标准流程（五步）

### 1. 摸站点结构，列清单

```bash
python3 scripts/crawl_docs_site.py https://volcano.sh /zh-Hans/docs/ --max 500
```

- 先试 `sitemap.xml`（含子 sitemap），再用 BFS 从入口页顺着 `href` 爬，合并去重
- 自动识别**版本目录**（`v1.16.0/` 这类）并与「当前文档」分开统计
- 输出：按板块分组的清单（路径 + 页面标题）+ `/tmp/docs_urls.tsv`（tab: kind / section / url / title）

把清单贴给子皓，给 A/B/C 方案（当前版 / 含历史全部 / 当前版+指定版本），**等确认**。

### 2. 生成阅读顺序

站点侧边栏顺序 ≠ 字母序。字母序读到「CLI / Contribution / Ecosystem」开头是反人类的。做法：

- 在清单里手工指定板块顺序（典型：入门 → 特性 → 概念 → 核心组件 → 用户指南 → 生态 → CLI → 贡献）
- 板块内按功能聚类而不是纯字母序（如插件类按 predicates→priority→gang 的使用频率）
- 生成 `urls.txt`，**并断言"清单页数 == 站点页数"**（多一页少一页都要报）

```python
# 参考：volcano 案例的断言式生成（见 references/volcano-case.md）
missing = [p for p in site_pages if p not in order]   # 必须为空
extra   = [p for p in order if p not in site_pages]   # 必须为空
```

### 3. 合并成书（后台跑）

```bash
nohup bash scripts/build_epub.sh /tmp/urls.txt /tmp/book.epub "Volcano 中文文档（v1.16.0 · 全 70 篇）" &
```

- 用时量级：**70 页 ≈ 3~4 分钟**（每页 2~3 秒：抓取 + 增强），超过 10 页就用 background + notify
- `--cover` 自动按书名生成封面；`-t/--title` 定书名
- 脚本会统计成功/失败页数，失败页数非 0 必须回报

### 4. 后处理（语言 + 目录清理）

```bash
python3 scripts/clean_epub_meta.py /tmp/book.epub --lang auto --strip-suffix "Volcano"
```

- `--lang auto`：从首个 xhtml 的 `<html lang>` 取，取不到保底 `en`
- `--strip-suffix`：清 TOC 里的站点名（percollate 会把 `<title>` 的 `简介 | Volcano` 整条塞进目录）
- 重打包保持 `mimetype` 首项 + 不压缩

### 5. 逐章校验后再交付

```bash
python3 scripts/verify_epub.py /tmp/book.epub
```

输出每章：标题 / 正文字数 / 代码块数，并标 `< 400 字` 的薄章节；另给合计字数、章节数、图片数、TOC 条数、zip 完整性、mimetype 检查。**核验表填得出来才发飞书。**

## 单页转换（不走全流程）

```bash
toepub /tmp/one.epub "https://go.dev/doc/effective_go"
toepub --md /tmp/one.md "https://..."        # 顺便支持 Markdown
```

单页也要看两个数：**代码块数**和**正文字数**（`verify_epub.py` 同样适用），否则长文被 Readability 截断你不会发现。
实测参考：Effective Go = 153 个 `<pre>` / 7.97 万字；少于这个量级就要怀疑截断。

## 数据保存

- 中间产物全部放 `/tmp`（`docs_urls.tsv` / `urls.txt` / `*.epub` / 构建日志），**不入库、不写 skill 目录**
- 无私有数据、无长期状态；本 skill 只有脚本与流程

## 已知边界

| 场景 | 结果 |
|---|---|
| 微信公众号 `mp.weixin.qq.com` | 本机 IP 被挂验证墙（`环境异常` 页），**percollate 也过不去**；走镜像站或让用户发截图 OCR |
| 需要登录的站点 | 默认不带 cookie，抓不到即报 |
| 单页超长（10 万+ 字） | Readability 可能截断，用 `verify_epub.py` 的字数对源站目测比对 |
| 历史版本文档 | 内容与当前版高度重复，默认不含；要就单独出书 |

## 参考

- `scripts/install.sh` — 装 percollate + 落地 `toepub` 到 PATH
- `scripts/toepub.sh` — 单页/多页封装（自动找 chromium、`--no-sandbox`、语言自动修正）
- `scripts/crawl_docs_site.py` — 站点清单爬取（sitemap + BFS + 版本目录识别）
- `scripts/build_epub.sh` — 按 urls.txt 合并成书（含成功/失败统计）
- `scripts/clean_epub_meta.py` — 语言标记 + TOC 后缀清理（zipfile 重打包）
- `scripts/verify_epub.py` — 逐章校验（字数/代码块/薄章节/结构合规）
- `references/volcano-case.md` — 2026-12 首例：volcano.sh 全站 70 页 → 3.84MB，含实测数字与踩坑
