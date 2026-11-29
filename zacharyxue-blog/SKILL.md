---
name: zacharyxue-blog
description: Use when 维护或写作 ZacharyXue.github.io 博客（Astro 5）。写作工作流与引用规范、构建/线上验证、目录/图标/表格/代码块/Mermaid 等前端坑，都是这一份。
---

# zacharyxue-blog — ZacharyXue.github.io（写作 + 站点维护）

> 2026-11-29 合并：原本地 `zihao-blog`（写作工作流）与本 skill（前端工程）内容重叠严重（同一站点两个 skill 会导致只加载一个就漏步骤），已合并为这一份，唯一 canonical。

## 0. 项目事实与铁律

- 源码 `/root/ZacharyXue.github.io`（Astro 5 静态站）；站点 https://zacharyxue.github.io；部署 push main → GitHub Actions（`npm run build` 已含 pagefind）→ Pages。
- 项目规范在仓库根 `AGENTS.md`（内容约定/样式规范/添加文章流程），动工前先读。
- **铁律：只 commit 不 push**，推送时机由子皓决定；commit 前等他过目。
- **子皓说「push」时的默认范围 = 扫他名下相关仓、一次推干净**（2026-10-01 实测教训）：博客 `/root/ZacharyXue.github.io`、知识库 `/root/wiki`(→ zach-wiki)、技能仓 `/root/zach-skills`(→ `ZacharyXue/Daily-Skills`)、`/root/Markdown-Resume`。逐个 `git status -sb` 看 `ahead N`：
  ```bash
  for r in /root/wiki /root/ZacharyXue.github.io /root/zach-skills /root/Markdown-Resume; do
    cd $r && echo "== $r" && git status -sb | head -2 && git log @{u}..HEAD --oneline | wc -l; done
  ```
  **每个仓都要真的看一眼，不要用「其它仓应该没东西」推断**；推送前 `git show HEAD --stat` 核对内容，公开仓额外 `grep -E "career-data|social-data|\.env|token|secret|key"` 确认无敏感路径。
- **说「push 全部」时（2026-10-10 实测，2026-11-29 修订）**：不是只看这几个仓，`find /root -name .git` 盘全部，按三类处理——子皓名下的有 ahead 就推并报 commit 区间；**第三方克隆仓一律不动**（volcano / chaos-mesh / opencode / OpenStock / pytest / TradingAgents / ai-berkshire / open-code-review）；**私有数据仓**（`zach-skills/career-data`、`zach-skills/social-data`、`Markdown-Resume/dist`，各自独立 git 仓，远端 = zach-wiki 的 `career-data` / `social-data` / `resume` 分支，git-crypt 加密）有 ahead 就推到同名分支，推后**必须验密文**（clone 后 `head -c 16 <file>` 看到 `GITCRYPT`；注意 zach-wiki 根 `README.md` 是唯一明文文件，「148 字节」这类词会误命中 plaintext grep）。
- **`ahead N` 可能因引用陈旧报假警**：先 `git fetch` 再判断，别照着假警推别人的仓。
- **加密仓推送后必须验证远端是密文**：`git clone` 到 /tmp，`head -c 16 <file> | xxd` 看到 `GITCRYPT` 才算数（wiki→zach-wiki 如此验证）。
- 已装能力：@astrojs/sitemap、pagefind、rehype-slug、shiki 双主题（`astro.config.mjs`）。
- **用户明确不做**：RSS 订阅、相关文章推荐——别再建议加回来。
- frontmatter 全量（title/date/tags/description）；文件名 = 日期前缀 + slug；**产物路径 `dist/blog/<slug>/` 不含日期前缀**（如 `2026-09-15-outbound-network-journey.md` → `dist/blog/outbound-network-journey/`），验证/预览用无日期 slug；`hide_from_home` 控制首页隐藏；`pinned` 置顶。

## 1. 写作工作流（先确认，再落盘）

**博客是副产品，教会用户是主目标**。把讨论/教程沉淀成文章前，先确认用户真的想要「写文章」这一步——他常先要答疑和讲解。

### 1.0 成稿先发 md，再落盘（2026-11-26 用户明确，默认链路）

> 原话：「写博客先给我发 md 特别好，因为我上机器预览很麻烦，这个链路可以更新到写博客的 skill 中」。

**默认链路：成文 → 把 .md 用飞书 MEDIA 附件发给用户 → 等他说发/改 → 才落盘 src/content/blog/ + build + commit。**

- 交付用 `MEDIA:/tmp/<slug>.md`（自包含 Markdown、含完整 frontmatter、引用区齐全），**不要把全文贴进聊天**，也不要不打招呼就落盘。
- 机上 `npm run dev/preview` 预览对他很麻烦 → 预览这一步由他读 md 完成；构建只在他确认后跑，构建是给发布用的而不是给审阅用的。
- 发 md 时聊天里只给「结构表（章节→核心论点）+ 引用核实方式 + 待确认项」，不重复正文。
- 他说「发」之后仍按 §2 走 build 验证 + §3 wiki 同步，最后只 commit 不 push。

- **长篇技术文必须先给提纲**：动手写正文前输出章节级提纲（每节要点 + 代码示例范围），等确认结构、深度、篇幅后再写。
- **先确定定位再成文**：用 clarify 问「博客定位/读者」「要不要专属→通用映射表」「深度偏好」；用户一旦确认就直接写全文，不要再给框架确认。
- 提纲按「纠正误解 → 核心知识 → 对比/选型」递进组织，标注是否需展开。
- **深挖成果 → 博客的成文节奏（2026-10-10 实测）**：一次深挖后分两路沉淀——① 可复用认知 → wiki 概念页；② **素材大纲**（`career-data/notes/<topic>-blog-outline.md`，结构：立意 → 全流程 → 每层要点 → 关键取舍 → 实践踩坑 → 可讲点清单 → **源码位置备忘表**含文件名/行号）。然后把大纲发用户**圈选重点**（主动指出「④⑤⑥ 是这篇能立住的地方，①②③ 是任何介绍文都有的骨架」），不要扫完素材就闷头成文，也不要一次性把全文贴进聊天。
- **成文脱敏**：公开文里不点名内部项目/云厂商（把具体云写成「自家云」），不写内部路径/skill 名（`zach-skills|\\.hermes|references/|/root/`）。
- 落盘到 `src/content/blog/YYYY-MM-DD-slug.md` → `npm run build` 验证。

### 1.1 引用与原创边界（用户强偏好）

- **开篇引用区**：`> **主引用**：[标题](URL)（品牌，日期）` + `> **跨厂佐证**：` 列 2–4 个独立来源（独立综述 / GitHub Blog / 开放标准官网 / 厂商 Engineering 博客）。文末附录 C 放完整来源清单（每条实证数据的具体 URL）。引用必须逐个标注，**数据正确性 > 及时性**。
- **正文级引用标签（盘点/综述类，2026-09-13 实测）**：正文每处事实旁标 `[标签]`——`[微信]`=主引用原文、`[阿里云]`/`[腾讯-X]`/`[GitHub]`=跨厂佐证、`[整理]`=本文推理补充（明确不冒充原文）；文末给每个标签的完整 URL + 标注规则说明，开篇引用区同步带标签。
- **引用自查降级法**：成文后逐条确认标签站得住；原文没覆盖的机制细节降级为 `[整理]`，**别硬贴来源**（实测：LangGraph Supervisor 细节、AutoGen GroupChat 机制原文支撑不足 → 降级后才交付）。
- **消化/读书纪实类同样要开篇引用区（2026-10-02 被用户点回）**：凡内容源自外部原文的文章，开篇就要有引用区，不能只在文末收口。配套三件：
  ① 开篇：主引用 + 跨厂佐证；二手解读必须显式写「非原文直引，链接供读者核对」，**没读原文全文就不要写成读过**；
  ② 正文逐处：直取原文的数字/实现用中文括注——`（**原文数据**）`、`（**原文实现**）`、`（**原文做法**）`；这套括注与 `[标签]` 体系**二选一别混用**，附录声明的标注名要与正文实际一致；
  ③ 文末附录加**原创边界声明**：说清哪几章来自原文、哪些是本文延伸，收尾「如有理解偏差，以原文为准」；纯自己抽象的章节在该章开头挂 `> ⚠️ 本章是本文的延伸抽象，非原文表述（原文未使用 X 这一说法）`。
- **边界声明的双重作用**：既尊重原创，也保护自己——把「作者观点」和「我的抽象」分清，理解偏差不连累原作者。
- **通用化去品牌化**：主张用「跨厂商已收敛的共识 + 开放标准（如 AGENTS.md 由 Linux Foundation 托管、全工具读）」佐证，而非单一厂商口头禅；正文用普遍措辞（plan-first / hook / 上下文文件 / 分层 review），把「某家专属 → 通用等价物」映射表放**附录 A**，不占正文。
- **示例用通用场景**（支付服务/理赔/CI 监控），不复述子皓个人 K8s/Go 场景——他要博文对中文开发者通用。
- **诚实呈现反方证据**（METR/DORA/GitClear/Replit 等实证），避免文章沦为 hype。

### 1.2 排版偏好（用户明确要求）

- **图标多、文字少**：优先用表格 + emoji（✅/⚠️/🔴/🟡/🟢/📉/💰）传递信息，能用表格的不写段落。
- **图解优先（2026-09-15 原话）**：「尽量多一些图表，少用长段的文字——长段文字记忆起来更麻烦、理解也困难」。每个大节至少 1 张 mermaid 图，段落 3–5 行内，长过程拆多张流程/时序图。
- 技术拆解/源码分析类：mermaid 图驱动（flowchart / stateDiagram / sequenceDiagram），每节一段引导文字即可。
- 结论/重点用「**一句话总结**」或粗体短句收尾，不写长篇小结。
- **深度长文模板**：多阶段主题每阶段统一「阶段目标/关键工件/人类守门点/play 细节」，核心阶段可单列 3.x 深挖，正文中部放「一句话记忆版」。
- **复盘/教学类收尾章节以「用户自己的提问」为线索（2026-11-01 原话）**：「关注聊天记录中我的提问，这些可能是我需要巩固的地方」——把他真实问过的问题写成小节或「误判：我原来以为…」，标注哪些判断被实测推翻；**注意信息分层**，标出哪一步信息量最大、哪步只是粗筛，别每条都同等权重。
- 数据密集类（指数/基金/回测）：核心指标单行表 → 历史对比多行表（emoji 标升降）→ 阈值表格 + emoji 分级（❌/🟡/🟢/🔴）→ 起止时间用「→」不带时分 → 标注数据来源与日期，自算口径要注明。
- **投研/数据类文章写之前先给数据来源清单**（接口/网站 + 拉取日期 + 是否自算），确认后再动笔；文末再落一遍。默认 `hide_from_home: true`（构建后 grep 验证首页无此 slug、`dist/blog/index.html` 有）。

### 1.3 渲染与结构铁律（用户实测反馈）

- **表格单元格内禁用 `**加粗**`**：Astro 表格里加粗+emoji 混用渲染不稳（实测「加粗失效」）。表格内强调只靠 emoji 和数值，加粗只用在正文段落和 `> 引用块`。
- **成稿前合并重复信息**：同一数据/结论只出现一次（典型坑：风险清单 vs 大师死法清单高度重叠）。章节数宁少勿多。
- **公开文章禁止内部路径/skill 名**：写完 grep `zach-skills|\.hermes|references/` 无残留。
- **润色**：用户说「润色一下」时按本 skill `references/polish-checklist.md` 扫（错别字/中英混排/引号/语义重复/一致性）；一致性最关键——改代码示例要跟文章立场一致（去品牌化文里别留 `.claude/**`）。

## 2. 交付流程（命令 + 验证）

```bash
npm run dev          # 本地开发
npm run build        # astro build && pagefind --site dist
npm run preview      # 预览 dist（用 background=true 启动，nohup & 会被会话清理）
```

1. 若 preview 在跑先杀（方括号避免 pkill 自杀）：`pgrep -f "[a]stro preview" | xargs -r kill`
   ⚠️ **必须拆成两条命令**：方括号只避免 pattern 自身被匹配，若同一条命令里又写 `npx astro preview`（先杀后起），那串字面量仍会命中自己的 shell——实测 exit -15 两次。**先杀一条、再起一条。**
2. 重建前 `rm -rf dist .astro`（失败构建会残留 SSR 混合产物 chunks/renderers.mjs，dist 看似有东西实为假象）。
3. `npm run build` → 确认 `Indexed N pages` 且 `dist/index.html` 存在。
4. preview 用 `npx astro preview --port 4321 --host 127.0.0.1`（`astro` 不在 PATH；不能用 `&` 后台，terminal 会拒并提示改 `background=true`）+ curl 冒烟（`/ /blog /tags /sitemap-index.xml /pagefind/pagefind.js` 均 200）。**若 preview 起不来（curl 返回 000）不要卡住**：`Indexed N pages` + mermaid 批量验证已构成交付证据，preview 只服务人工目检，可跳过并如实说明。
5. **交付前自查清单**：grep 内部路径泄露；grep 表格内 `**加粗**`；数 mermaid 块数；确认文章页存在、TOC 条目数 >0、标签页生成、首页收录情况。
6. **线上才算完成**：push 后 `curl` 文章 URL 循环等到 200，再**逐项 grep 线上 HTML**（标题 / toc-item / 关键节关键词 / 首页是否收录）——只看 HTTP 200 不算验证通过。
7. 真浏览器交互验证见 `scripts/verify-blog.py`（先起 preview 再跑）；headless chromium 免下载：`uv venv bverify && uv pip install playwright`，EXE = `~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell`，`p.chromium.launch(executable_path=EXE, args=["--no-sandbox"])`。

## 3. 收尾：wiki 知识点同步（2026-11-22 起默认自动，不必等提醒）

**写完一篇博客的最后一步固定是 wiki 同步**。用户要求「自动判断，够格就建，只报告做了什么」，不要反问。

| | 博客 | wiki |
|---|---|---|
| 抽象层 | **线**：多个知识点串起来解决一个项目问题 | **点**：单个知识点的判据卡 |
| 形态 | 数据 + 推导 + 完整叙事，均值 7200 字 | 一句话本质 + 判据表 + 因果链，均值 1950 字 |
| 归宿 | 公开叙事 | 判据调用（自己和 AI 快速定位） |

收尾四步：

1. **判断够不够格**：是否产出/更新了「去掉日期和数据后依然成立」的知识点？够格 → 建/更新 wiki 页（规范见 `zach-llm-wiki` skill）；不够格（纯数据展示/时点结论/企业对比）→ 跳过并写清原因。
2. `cd /root/wiki && git add -A && git commit -m "ingest: ..."`（只 commit 不 push）。
3. `cd /root/ZacharyXue.github.io && npm run wiki:sync`（先 `npm run wiki:sync:dry` 出报告更稳），顺带重算 `src/data/wiki-links.json`——博客页会自动长出「本文涉及的知识点」区块。想让知识点挂上本文：在 wiki 页的 `sources` 写 `https://zacharyxue.github.io/blog/<slug>/`。
4. `npm run build` 确认 `/wiki/<domain>/<slug>/` 产出，commit 博客仓。最后给用户一条报告：建了/更新了哪些页、哪些跳过及原因。

**站点 /wiki 链路**

```
/root/wiki/                              ← 唯一事实源（git-crypt 加密仓，默认不公开）
   ↓ scripts/wiki-sync.py（本地跑，持密钥）
   ├─ 页级 visibility：private 阻断 / public 放行
   ├─ 目录白名单 PUBLIC_DIRS（concepts 五域 + entities/investing）→ 放行
   ├─ 两者都没匹到 → 默认私有，不出网
   ├─ 敏感词兜底：career-data/总包/薪资/持仓成本 → 命中即拒发
   ├─ [[wikilink]] → [中文](/wiki/<domain>/<slug>)，死链降级纯文本
   └─ 提取「一句话本质」当卡片摘要
   ↓
src/content/wiki/<domain>/<slug>.md     ← 生成物，手改会被覆盖！禁止手改
```

- **公开性默认值跟仓库性质走**：博客仓是公开项目（`hide_from_home`/`draft` 都不是隐私手段，没有「私有博客」）；wiki 是加密私有仓，默认不出网，只有显式放行才进公开站。别把同步的安全默认改回「默认公开」。
- `src/content/wiki/` 是生成物，必须入库（云端 Actions 要构建），但禁止手改——改 wiki 源再重跑 sync。同步是单向的。
- **`*.raw.md` 已被 sync 排除（2026-11-29 加）**：wiki 页的「原始输出留档」（子皓原话，用于区分认知归属）**只能写同目录 `<page>.raw.md`，不得写进页面正文**——白名单目录的页会自动出网，写在正文的原话会跟着公开。页面正文里也不要提 `.raw.md`（博客仓公开，源码可查）。

## 4. 前端结构与坑（改之前先读）

- Layouts：`BaseLayout` / `BlogLayout` / `ProjectLayout` / `WikiLayout`；样式 `src/styles/global.css`（CSS 变量双主题）+ 各 `.astro` scoped style。
- **新 layout 必须接上 `src/scripts/article-enhance.ts`**（表格/代码块横向滚动包装 + 标题锚点都在里面，BlogLayout 与 WikiLayout 共用）。漏了会出现「手机上一半页面正常、一半溢出 197px」。
- `public/exports/` 下的自包含看板页没有 icon link，只靠根目录 `favicon.ico` 兜底。

### 4.1 目录（2026-11-29 定稿）

两个入口按屏宽互斥，**没有第三份 DOM、没有悬浮按钮**：

| 屏宽 | 形态 | 实现 |
|---|---|---|
| ≥1240px | 正文右**常驻栏** | `.toc-sidebar`（默认 `display:none` → 媒体查询 `display:block; position:fixed`），`right: calc((100vw - var(--max-width)) / 2 - 244px)` + `width: 220px`，与正文恒留 **24px**；透明底 + 左侧 1px 竖线；`max-height: calc(100vh - 120px)` 内部滚动 |
| <1240px | 正文顶部 `<details class="toc-inline">` | 唯一入口；≥3 个 h2/h3 才渲染；点目录项后自动 `open=false` 收起 |

**为什么窄屏不用「悬浮按钮 + 抽屉 + 遮罩」（CDP 实测四家）**：Starlight=顶部 `<details>`；Docusaurus=`tocCollapsible tocMobile`；MDN="In this article" 内联；VitePress=顶部 sticky 条下拉。**四家无一使用边缘悬浮按钮拉抽屉**，且浮按钮压正文首行、34px 触摸目标易误触。旧的 `#toc-toggle`/`#toc-overlay`/`#toc-close`/`.open` 已删除，别恢复。

**桌面断点数据（1280px CDP 实测）**

| 站点 | 正文宽 | 目录位置 | 目录宽 | 间距 | 上右栏断点 |
|---|---|---|---|---|---|
| Starlight | 632 | 右侧 | 300 | 24 | 1280 |
| MDN | 623 | 右侧 sticky@98px | 256 | 48 | ≈1025 |
| Docusaurus | 703 | 右侧 sticky@76px | 213 | 32 | 997（fluid，正文 491→703） |
| VitePress | 604 | 右侧 sticky | 224 | 64 | ≈1280 |
| **本站** | **720** | 右侧 fixed@84px | **220** | **24** | **1240** |

结论：行业分两派——**fluid 压缩正文**（Docusaurus/MDN，早开右栏但正文挤到 490–620）与**固定正文宽度**（VitePress）。本站选后者（长文 720px 不缩水），1240 落在两派中间。想覆盖 1152 小笔电必须改 fluid（正文降到 ~620），别再硬塞。

- JS `window.matchMedia('(min-width: 1240px)')` 做「高亮项自动跟随」（长文 30+ 节时把 `.active` 挪进可视区）。**断点数值 CSS 与 JS 必须一起改。**
- 高亮**不要**用 rAF 门控：headless/后台标签页 rAF 会被节流，高亮卡在旧值。每条目录项一次 `getBoundingClientRect` 足够快。
- 展开态目录必须 `max-height: min(60vh,460px); overflow-y:auto`——29 节展开会占满整屏把正文推出首屏。

⚠️ **CDP 验高亮态必踩的坑**：headless shell 里 CSS `transition` 不推进，`getComputedStyle().color/backgroundColor` 读到的是**过渡起始值**，像素截图也看不到蓝色——看起来像「样式没生效」。实测 `.active` 规则确实命中（`fontWeight` 这类无过渡属性立刻变）。**验交互态先注入 `*{transition:none!important}`**，别急着改 CSS。

### 4.2 站点图标（2026-11-29 定为 R2-D2）

```
src/layouts/BaseLayout.astro   head：favicon-32/192 PNG + apple-touch-icon(180) + manifest + theme-color
scripts/make-icons.py          生成全套图标 + site.webmanifest + favicon.ico
scripts/regen-icons.sh         参数固化的一键重生成（换图只替换 assets/icon-source.jpg）
public/apple-touch-icon.png    180×180 不透明（iOS 不支持透明）
public/icon-192 / 512.png      PWA "any"
public/icon-maskable-512.png   主体 72%，稳在 80% 安全圆内
public/favicon-32.png          标签页（用「头+肩」特写）
public/favicon.ico             16/24/32/48，给 /exports/* 自包含页兜底
assets/icon-source.jpg         源图留档（不进 public）
```

| 参数 | 作用 | 本次取值理由 |
|---|---|---|
| `--crop L,T,R,B` | 源图裁切 | 1329×1689 竖图取满宽顶部方形 (8,5,1323,1320)＝头+身+上段腿；实测 32px 下比全身版更认得出 |
| `--key-white` | 四角泛洪去白底 | 卡通主体有粗黑描边包住，泛洪碰黑即停，白色机身不会误删；**照片/无描边图禁用** |
| `--gradient` | 对角渐变底 | 品牌 #3498db→#2c3e50，白机器人对比强，maskable 需满幅底 |
| `--pad` | 常规留白 | 0.07；maskable 固定 0.14 |
| `--shift-y` | 垂直微调 | -0.02（半身裁切构图偏下）；32px 自动跳过位移 |
| `--favicon-crop` | 标签页/ico 专用裁切 | (300,5,1030,735) 头肩特写：全身图在 16px 糊成一块蓝白方块 |

- 源图必须留档在 `assets/`，否则换图后没法用同一套参数重跑。
- **iOS 缓存 apple-touch-icon**：部署后要把桌面旧快捷方式删掉重新添加，否则还是旧图标。
- 铺底色别用「角落像素」（透明/白边取到白色）也别用「出现最多的颜色」（渐变图每像素不同，白边框反而胜出）——用缩到 1×1 的均值。
- manifest `display` 当前 `browser`；要 App 式全屏就重跑加 `--display standalone`。

### 4.3 表格

`global.css` 用 `article *` 定向选择器；表格样式 canonical 块见 `references/table-styles.css`（边框/斑马纹/暗色）。

**2026-10-18 表格结构改造（别回退）**：
- 表格本体是 `display: table` + `width: 100%`，**不要写回 `display:block; overflow-x:auto`**——那会让表格盒按 100% 宽画外框、内层列宽按内容自适应 → 窄表右侧多出空白 + 竖线，看起来像多了一列（实测被误判为「Markdown 多写了一个 `|`」）。
- 滚动与外框由 JS 给每张表包一层 `div.table-scroll` 承担；`.table-scroll` 是 JS 动态创建的元素，**没有 Astro scoped 属性**，样式必须写 `global.css`。
- `article table td:first-child { white-space: nowrap }` 修「`ls -lah` 被折成 `ls -` + `lah`」，别删。
- 无 JS 时表格仍有 `article table` 自身的边框兜底。

### 4.4 代码块不要自动折行

**Astro 会给每个 `<pre>` 内联 `white-space:pre-wrap; word-wrap:break-word; overflow-x:auto`**（不是我们的 CSS）。后果：代码只软折行 → 折行看起来像新语句、注释被拆断、Python 缩进错乱（手机端最易读错）。

处置：BlogLayout 包 `.code-scroll` 时同时覆盖内联样式（`pre.style.whiteSpace='pre'; pre.style.wordWrap='normal'`，赋值即覆盖，**不需要 `!important`**）；真溢出（`scrollWidth > clientWidth`）时给 `.is-scrollable`，`global.css` 用 `::after` 显示「↔ 左右滑动看完整代码」。mermaid 块不包（会被替换成图形）。

排查：`grep -rl pre-wrap dist/_astro/*.css` 是空的**不代表没有**，要在 HTML 里 `grep -o ".\{120\}pre-wrap.\{60\}"`。

### 4.5 正文交互组件（改前先读）

| 组件 | 实现要点 |
|---|---|
| 表格/代码块滚动 | 见 4.3 / 4.4，逻辑在 `src/scripts/article-enhance.ts` |
| 标题锚点 S6 | JS 给带 id 的 h2/h3/h4 追加 `<a class="heading-anchor">#</a>`；静息 `opacity:0`，hover 显形；点击复制 `origin+pathname#id`，剪贴板失败**回退 `location.hash`** |
| 阅读设置 S8 | 右下 `Aa` → `#rp-panel`（字号 15/16/18、行距 1.6/1.8/2.1）；写 `localStorage['reading-pref']`；字号写 `documentElement.style.fontSize`、行距写 `--reading-line-height`。**BaseLayout 头部内联脚本也要套用一次**，否则刷新先按默认渲染再跳变 |
| 引用块配色 S5 | `article blockquote { color: var(--text-color) }`，**别改回 `--text-muted`**（长引用发灰读起来发淡） |
| 邮件讨论 `.discuss` | 零后端 mailto 卡片；subject=`讨论：《标题》`，body=`原文：<链接>\n\n我的评论：\n`；构建后 `&` 转义成 `&#38;` **是正确的**，别当 bug 修（校验用 `html.unescape` + `parse_qsl`） |

`.rp-panel` 有 `display:flex`，**必须配 `.rp-panel[hidden]{display:none}`**，否则 `hidden` 失效。

**子皓对「正文里的功能组件」的硬偏好**：**图标 + 极少数文字，不要说明句，不要卡片**。原话：「最后简单一点，比如邮件联系这样，不要这么多字，图标甚至都可以，你看看怎么美观」。第一版做的「卡片+标题句+说明句+按钮+邮箱行」被全部砍掉，最终只留一枚轻描边胶囊 `✉ 邮件讨论`（邮箱挪进 `title`、hover 才点亮）。同类要求默认就按极简做，别先做成大块。

改版流程：先给编号候选清单（S1..Sn + 实测证据 + 改动量）让子皓圈选，别闷头改；clarify 超时未回时按推荐默认动手，只 commit 不 push，事后列清「做了什么/留了什么没动/哪条我原本说错了」。

**站点新增组件（改布局时别当垃圾清掉）**：`.table-scroll` / `.code-scroll` / `.toc-inline` / `.toc-sidebar` / `.heading-anchor` / `.reading-pref` / `.discuss` 都是 JS 注入或新增块，样式集中在 `global.css` + BlogLayout scoped style。

### 4.6 Mermaid 图解

博客**前端原生支持**（BlogLayout 从 CDN 加载 mermaid@11，运行时把 `pre[data-language="mermaid"]` 替换成 `.mermaid-wrapper svg`）。写文章直接嵌代码块，**不用 PIL 画 PNG**（除非要发飞书 IM 直图）。

- **已验证图型**：`xychart-beta`（含负数柱）、`timeline`、`flowchart TD`、`sequenceDiagram`（2026-09-15 实测 8 图 errors=0）。
- **静态产物里没有 `.mermaid-wrapper` 是正常的**（运行时才替换）；`grep -c 'class="mermaid"'` = 0 不代表没渲染。
- **验证（构建通过 ≠ 渲染成功）**：
  - **第 0 步语法预检**：`scripts/verify_mermaid_syntax.py <md>`（base64 丢给 mermaid.ink，返回 `<svg` 即 OK）。⚠️ **必须带浏览器 UA**——不带会被 mermaid.ink 返 403，七张图全显示 ERR 403，看着像语法全错；脚本已内置 UA + kroki.io 兜底。只验语法，验不了布局污染。
  - 1) build 后起 preview；2) playwright headless 访问，`networkidle` + 等 6s；3) 断言 `.mermaid-wrapper svg` 数量 == 预期**且每个 svg 的 `aria-roledescription` ≠ `'error'`**（失败会渲染 error 图，只数数量会漏判）；console 无 mermaid 错误；4) 逐图截图 `page.locator('.mermaid-wrapper').nth(i).screenshot(...)`。
  - **一键批量**：build 后 `/usr/bin/python3 scripts/verify_mermaid_all.py`（脚本在本 skill 目录 `scripts/`，不在仓库根）。自动起静态服务器 → 扫描 `dist/blog/*/index.html` → 逐页断言无 error svg。**批量输出里非目标文章的 `ERR_EMPTY_RESPONSE`/`Page.goto Timeout` 是并发假失败**，只看目标文章那行。
- **Pitfalls**：`<br/>` 自适应 HTML；timeline 首行 `timeline` + 次行 `title`；**渲染失败会生成 `aria-roledescription="error"` 的 SVG（"Syntax error in text"）而不是留空**。
- ⚠️ **复制按钮污染（2026-09-13 已修，勿回退）**：复制按钮脚本给每个 `pre.astro-code` appendChild「复制」按钮；mermaid 脚本若用 `pre.textContent` 取码会把按钮文本混进源码 → xychart/flowchart 报 `Lexical error`（timeline 恰好宽容而幸存，极具迷惑性）。**必须用 `pre.querySelector('code').textContent`**。

### 4.7 交互态怎么验（截图验不了 hover/clipboard/localStorage）

用 `scripts/cdp_check.py <url> [--mobile]`：CDP 驱动 headless chrome，真派发鼠标事件 + 读计算样式 + 断言 `scrollWidth/clientWidth`。

- **坑**：别用 `--dump-dom` + 插在 `</body>` 前的 inline 脚本自测——**经典 inline 脚本比 Astro 的 module 脚本先执行**，测到的是「业务 JS 还没跑」的中间态（据此误判过「包装 JS 没生效」）。
- 无剪贴板权限时 `navigator.clipboard.writeText` 会 reject——锚点复制必须写回退路径（`location.hash`），**回退路径也要测到**。

### 4.8 改版后的视觉自查（无浏览器环境）

**移动端体检（优先做）**

```bash
cd dist && python3 -m http.server 4321 &
/root/.hermes/hermes-agent/venv/bin/python scripts/mobile-check.py http://127.0.0.1:4321 / /wiki/ /wiki/<domain>/<slug>/
```

`scripts/mobile-check.py`（依赖 websockets，用 `/root/.hermes/hermes-agent/venv/bin/python` 跑）会点名「谁把页面撑宽」及未包滚动容器的表格/代码块。

| 项 | 判据 |
|---|---|
| 横向溢出 | `documentElement.scrollWidth == clientWidth` |
| 表格 | 全部包 `.table-scroll`，溢出时出「↔ 左右滑动」 |
| 代码块 | 全部包 `.code-scroll` 且 `white-space: pre` |
| 正文字号 | ≥ 16px（15.2px 偏小） |
| 触摸目标 | 可点元素 ≥ 32px（主操作 ≥ 44px） |
| 安全区 | 长页面底部 `calc(x + env(safe-area-inset-bottom))` |
| 整卡可点 | 标题包在 `<a>` 里时用 `a::after { inset:0 }` 拉伸，交互子元素抬 `z-index` |

**桌面截图自查**：chrome-headless-shell 两个路径都试（`.cache/ms-playwright` 与 `.trash-slim/ms-playwright`），`--window-size=1280,1500 --screenshot=...`。
- 预览服务停进程**别用 `pkill -f "astro preview"`**（自己命令行含该串会自杀，实测 exit -15）。
- 分块送 `vision_analyze` 自查（长图会下采样看不清，用 PIL `crop` 切 900–1300px 区块）。
- 截页面最底部：window 开很高（如 9000）再按行统计非背景像素找内容底边（只比单个像素会被 1px 杂点骗）。
- 展开态没法直接截：复制 index.html，把 `<details class="toc-inline"` 替换成 `<details class="toc-inline" open`（构建后标签带 `data-astro-cid-*`，匹配串不能写成带 `>` 的形式），截完删文件。

## 5. 构建踩坑

### frontmatter `tags` 不能含 `/`（构建会挂）

`tags: [K8s, CI/CD, GitLab]` → 生成 `/tags/CI/CD/` 被解析成两级路由 → 报 `/tags/CI/CD/index.html Missing parameter: tag`。改用 `DevOps`、`GitLab CI`。自查 `grep -rn "tags:.*\/" src/content/`。

### 增量构建的 `Duplicate id` 警告多为缓存残留

源目录只有一个同名文件时，`[glob-loader] Duplicate id "<slug>"` 是增量缓存残留。

**只删 `dist` 不够**（2026-11-29 实测：改完两篇文章后每次 build 都报 Duplicate id，`rm -rf dist` 无效）：content layer 的缓存住在 **`.astro/`** 里。

```bash
rm -rf .astro dist && npm run build   # 警告消失即确认是缓存
```

### Shiki 代码高亮

- 双主题：`markdown.shikiConfig.themes = { light: 'github-light', dark: 'github-dark' }`；产物输出 `--shiki-light/--shiki-dark` CSS 变量，`global.css` 需配套 `.astro-code,.astro-code span{color:var(--shiki-light,...)}` 及 `[data-theme="dark"]` 版。
- 语言标签：`article pre.astro-code::before{content:attr(data-language)}`（pre 需 `position:relative`）；复制按钮 `right` 要给它让位（如 `3.2rem`）。
- 不认识的语言标识（如 `gitignore`）会 fallback 到 plaintext 并告警：改用空白 fence，或映射到 `bash`/`yaml`/`text`。纯装饰性，不挂构建。

### Astro 表达式会 HTML 转义

`{tags.join('</span><span class="tag">')}` 会渲染成字面文本。正确做法是 `.map()` 返回 Astro 元素（完整复现见 `references/astro-join-escaping-bug.md`）。

## 6. Pagefind 全文搜索（完整踩坑见 references/pagefind-search.md）

- `pagefind.js`(1.x) 是纯 ESM：export API，**不挂 `window.pagefind`**；含 `import.meta`，普通 script 加载即报 "Cannot use 'import.meta' outside a module"。
- 正确加载：`new Function('url','return import(url)')('/pagefind/pagefind.js')`——绕开 Vite 静态分析；源码直接写 `import('/pagefind/…')` 会让 build 失败（Rollup failed to resolve import）。
- 结果异步：`const data = await result.data()` 才拿 meta.title/url/content。
- 索引圈定：主体包 `<div data-pagefind-body>`，导航/页脚自动排除；hero 等无检索价值区块加 `data-pagefind-ignore`。
- 中文分词 OK（「单调队列」可命中）；`threshold` 对 CJK 无效；乱码词返回低分结果（宽容匹配，属预期）。

## 7. Content collection schemas

Blog frontmatter：`title / date / tags[] / description / draft`（`draft: true` 不进列表不构建；`hide_from_home`、`pinned` 为本站扩展）。
Project frontmatter：`title / url / tags[] / status: active|archived`。

**Custom project pages**：要覆盖某个项目的通用 `[slug].astro`，建 `src/pages/projects/<slug>.astro`——必须 `import { getCollection }` 读 frontmatter、复用同一个 `ProjectLayout`、避免 duplicate-id 警告。删除该文件即回到动态路由。

**嵌入外部内容的隐私**：把简历等外部 HTML 嵌进公开页面前先问用户（可能含电话/邮箱/职历）；能不嵌就链到源仓。样式隔离见 `references/resume-privacy-architecture.md`。

## 8. 安全与工程细节

- 公开仓严禁提交密钥：`.zsxq-cli/`（keychain 目录）已进 .gitignore；commit 前 `git status --short` 检查杂散 untracked。
- OG 分享图 `public/og-image.png`（PIL 手绘 1200×630）。
- preview 端口被旧进程占：先杀再起（见 §2 的 SIGTERM 坑）。
- 样式集中在 `global.css`（双主题 CSS 变量）+ 各 `.astro` scoped style；改文件用 patch/write_file。

## 参考

- `references/polish-checklist.md` — 润色校对清单（错别字/中英混排/引号/重复/一致性）
- `references/table-styles.css` — canonical 表格样式（边框/斑马纹/暗色）
- `references/pagefind-search.md` — Pagefind 完整踩坑
- `references/astro-join-escaping-bug.md` — `{}` 表达式 HTML 转义 bug 复现与修复
- `references/wechat-to-blog-workflow.md` — 微信文章 → 博客发布全流程（图片下载/Mermaid/构建验证）
- `references/reading-notes-to-article.md` — 微信读书笔记 → 文章（叙述化改写）
- `references/weread-api.md` — 微信读书数据提取 API 全参考
- `references/resume-privacy-architecture.md` — 嵌入外部 HTML 的隐私与 `@scope` 样式隔离
- `scripts/cdp_check.py`（本 skill）— 交互态 CDP 验证
- `scripts/mobile-check.py`（**博客仓 `scripts/`**，不在本 skill 目录）— 移动端溢出体检
- `scripts/verify_mermaid_syntax.py` — mermaid 语法预检；`scripts/verify_mermaid_all.py` — 全站 mermaid 批量验证
- `scripts/verify-blog.py` — 真浏览器页面验证
- `scripts/make-icons.py` + `scripts/regen-icons.sh` — 站点图标生成（在博客仓内）
