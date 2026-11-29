---
name: zach-llm-wiki
description: 子皓个人知识库的 LLM Wiki 工作流 — 博客 vs wiki 分工、ingest 提炼（含反馈闭环）、query 检索、lint 维护、git-crypt 加密恢复。数据本体在 /root/wiki。当子皓说"整理笔记/落库/我的知识库/wiki/queries" 或需要检索个人知识记忆时使用。
version: 2.2.0
tags: [wiki, knowledge-base, knowledge-management, llm-wiki, obsidian, git-crypt]
---

# LLM Wiki — 子皓个人知识库

基于 Karpathy LLM Wiki 模式 + 集成历史 skill（personal-wiki / blog-to-wiki）精华，
按子皓的**博客 vs wiki 分工铁律**定制：博客是对外展示（数据展示 + 知识点的综合），
wiki 是内部认知（本质不变的知识经验）。

## 核心定位（先读）

**Wiki 服务于两个目的：**
1. **助力子皓整理知识**：把散落在博客/读书/研究的认知，缝合成互联的知识点地图
2. **agent 获取知识记忆**：Hermes/任何 LLM agent 回答问题时，wiki 是子皓知识的首选记忆层——先查 wiki 再回答，不用每次重新翻 raw 资料

**源材料定位（避免全盘搜的坑）：**
- 子皓说「我的笔记/知识在 X」时，X 几乎总指**博客文章** `/root/ZacharyXue.github.io/src/content/`，
  不是字面路径（当初「./out」实际就是博客）。先看 `references/blog-source-map.md`，再 clarify 确认。

## 分工铁律（SCHEMA 原文，2026-09-05 用户拍板）

- **进 wiki**：知识经验、判断框架、原理、方法、经验教训、跨文章缝合的认知
- **留博客**：单纯数据收集展示（行情/财报数字/看板）、一次性时点结论、对外综合文章
- **企业对比是知识点的综合展示 → 进博客**（红利ETF四选一、白电双雄等博客原文即归宿），wiki 不建对比页
- **wiki 实体页只存「本质不变」**：生意/护城河/周期属性/治理风险；时点财务数据（净利增速/PE/PB/股息率）一律留博客
- **判据**：去掉日期和数据后依然成立 → 进 wiki；换一天就变 → 留博客
- **单一事实来源**：一个知识点的最新形态只存一处；博客原文通过 `sources:` frontmatter 链接引用，不复制正文（避免双份维护）

## 实体页 vs 概念页

- **实体页**（公司/指数/基金）= 静态本质画像：生意是什么、护城河哪来的、周期属性（价格周期 vs 需求周期）、治理风险、方法论价值。**禁止时点快照数据**（+151%/PE/PB/股息率/单季数字一律留博客）
- **概念页** = 动态判断框架；示例数字写成「演示」口吻，不绑年份/现价
- **不建企业对比页**：对比 = 知识点的综合展示 → 博客原文即归宿

## 页面形态与粒度

- **粒度不预设限制**：按复杂度自然生长（5 行到 200 行均可），用户反馈「这块要展开」就在原页深化，不重开新页
- 每页结构：一句话本质 → 判据/流程 → 关键事实 → 来源链接 → 相关 wikilinks（≥2 出链）
- 概念页给**方法演示**（假设数字），实体页时点数据一行提示「见博客原文」；判据用表格（不是散文）；中文

## Obsidian 兼容（wikilink 铁律）

- Obsidian 按**文件名**（不含 .md）解析 wikilink：`[[cycle-stock-framework|周期股分析框架]]`
- 中文标题做链接 = 死链；统一 kebab-case 文件名 + 管道中文显示
- 每页 ≥2 出链；新建页登记进 `index.md`；动作追加 `log.md`

## 数据位置与加密

```
数据本体: /root/wiki/           ← 独立 git 仓，git-crypt 全量加密
方法论:   /root/zach-skills/zach-llm-wiki/   ← 本 skill（公开仓，只含方法论）
密钥备份: /root/wiki-backup/wiki-gitcrypt-key.age（age+SSH公钥）
恢复密钥: 子皓微信（恢复包 RECOVERY.md 指导）
```

**秘密仓库统一跟踪（2026-10-18 定）：所有敏感仓 → zach-wiki 私有仓的独立分支，共用同一把 git-crypt 密钥**

| 分支 | 本地实体仓 | 内容 |
|---|---|---|
| `main` | `/root/wiki` | 知识库 wiki |
| `career-data` | `/root/zach-skills/career-data` | 职业/知识画像/深挖池 |
| `social-data` | `/root/zach-skills/social-data` | 社交复盘 |
| `resume` | `/root/Markdown-Resume/dist` | 简历（md/pdf/html/分项目） |

新增秘密仓照 `references/git-crypt-setup.md` 的「标准四步」办（备份 → 复用同一把 key → 逐提交重建 → 挂 remote 推送），坑位（push.default=simple 拒推 / fetch 拉全分支 / 清明文对象要先断 remote 引用）也记在同一文档。

**安全约定：**
- 本 skill 只含方法论，绝不写入 /root/wiki 内容
- /root/wiki 是独立 git 仓（不是 zach-skills 的子模块），git-crypt 加密后 push 到 GitHub 私有仓 zach-wiki
- git-crypt 无口令概念：密钥随机生成，用户零记忆负担；风险只在「密钥文件丢失」
- 密钥丢失 = 云端密文永久无解 → 必须 ≥2 处备份（本地 + 异地/微信恢复包）
- ⚠️ 不要在 wiki 数据仓内保存任何明文密钥/token；完整加密恢复流程见 `references/git-crypt-setup.md`

## 目录结构

```
wiki/
├── SCHEMA.md       # 领域规则 + 标签 taxonomy + 页面阈值 + 可见性规则（权威配置）
├── index.md        # 内容目录：先读这里定位所有页面
├── log.md          # 行动日志（append-only）
├── concepts/       # 概念/框架页（五大域：investing/cloud-native/llm-eng/algorithms/soft-skills）
│                   # 公开白名单只含前四个域；soft-skills 用户定为不公开
├── entities/
│   ├── investing/  # 公司/基金/指数/个股 → 公开站白名单
│   └── systems/    # 个人系统（简历/看板/技能库/内网代理）→ 默认私有，不出网
└── queries/        # 有价值的查询结论回填
```

**目录即可见性（2026-11-22 用户拍板）**：往已知主题目录里加页 → 自动继承该目录的可见性；开新目录 → 默认私有，要公开得显式加白名单。所以实体页按性质分两个目录，别把个股和个人系统再混在一个 `entities/` 里。

站点 domain id 映射：concepts 五个域同名；`entities/investing` → `stocks`（URL `/wiki/stocks/<slug>`）；`entities/systems` 不出网。

## 公开层：站点 /wiki（2026-11-22 建）

wiki 的公开子集单向同步到博客站，供浏览和检索；**源永远是 /root/wiki，别反向编辑站点目录**。

**公开性铁律（2026-11-22 用户拍板，默认值方向跟仓库性质走）：**

| 仓 | 性质 | 默认值 |
|---|---|---|
| 博客 ZacharyXue.github.io | **公开项目** | 全公开。`hide_from_home` 只是不在首页列出，`draft: true` 只是不构建——**都不是隐私手段，也没有“私有博客”这种东西** |
| wiki /root/wiki | **加密私有仓** | 默认**不公开**。只有显式放行才出网 |

所以：不要因为隐私理由去动博客侧任何东西（博客本来就是公开的，内容要么写就不写）；要担心泄漏只担心 wiki → 公开站这一个方向。

- 同步脚本：`/root/ZacharyXue.github.io/scripts/wiki-sync.py`（`npm run wiki:sync`，`--dry-run` 出报告）
- 产出：`src/content/wiki/<domain>/<slug>.md`（生成物，禁手改）+ `src/data/wiki-index.json`
- 路由：`/wiki`（六大域分区 + 实时搜索）/ `/wiki/<domain>/<slug>`
- **公开判定（默认私有，白名单放行）**，优先级从高到低：
  1. 页级 `visibility: private` → 阻断（白名单内的例外页）
  2. 页级 `visibility: public` → 放行（白名单外的单页）
  3. 目录白名单 `PUBLIC_DIRS`（脚本内配置）→ 放行。当前 = concepts 四个域（investing / cloud-native / llm-eng / algorithms）+ entities/investing（个股/指数/基金）
  4. 其余 → **默认私有，不出网**（包括 `concepts/soft-skills/`、`entities/systems/` 和任何新开的目录）
- 当前状态：51 页发布（concepts 47 + 个股实体 4）/ 5 页私有（soft-skills 1 + entities/systems 4）
- **新增页自动继承目录可见性**：`concepts/investing/新页`、`entities/investing/新个股` → 自动公开；`concepts/soft-skills/新页`、`entities/systems/新系统`、全新目录 → 自动私有。这一条已实测验证（造测试页跑 dry-run）。
- **用户不公开的类别**（2026-11-22）：个人软技能/读书笔记（concepts/soft-skills）、简历与个人系统（entities/systems）。别自作主张把它们加回白名单。
- 敏感词兜底（zach-skills / .hermes / career-data / social-data / 总包 / 薪资 / 成本价 / 持仓），命中即拒发并列报告——若被拦，先在 wiki 源里脱敏再重跑
- `[[wikilink]]` 在同步时转成站内链接 `/wiki/<domain>/<slug>`，死链降级为纯文本（报告里点名）
- 内网/私网 IP、云厂商只警告不拦（网络原理文的示例地址属正常）

**写博客时自动 ingest**：收尾动作已固化进 `zacharyxue-blog` skill（自动判断够格→建页→commit→sync→build→报告），用户不必再提醒「顺便落库」。

### 点↔线互跳（2026-11-22 建，P0 闭环）

sync 额外产出 `src/data/wiki-links.json`，三张关系表：

| 表 | 含义 | 渲染位置 |
|---|---|---|
| `blogToWiki` | 博客 slug → 它拆出的知识点 | 博客页底部「本文涉及的知识点」 |
| `wikiToBlog` | 知识点 → 它的长文出处 | wiki 页「出处」（来源：`sources` 里的本站博客 URL） |
| `wikiBacklinks` | 知识点 → 谁引用了它（wikilink 入链） | wiki 页「被这些知识点引用」 |

**重要推论：`sources` 里写本站博客 URL 是有效动作**——自动生成双向入口，不需要额外维护。写法必须是全站绝对地址：

```yaml
sources:
  - https://zacharyxue.github.io/blog/<slug>/     # slug 支持中文
  - https://外部文档...                            # 外部参考单独列为外链
```

首轮数据：24 篇博客挂知识点 / 30 个知识点挂长文 / 48 个知识点被引用（158 条入链）。

### 两个已踩过的坑（别重蹈）

- **代码块里的 `[[...]]` 不是 wikilink**：BuildKit 配置有 `[[worker.oci.gcpolicy]]` 这类 TOML 数组表语法，转换和出链统计都必须先跳过围栏代码块（`scripts/wiki-sync.py` 的 `iter_prose()`）。否则会被当成死链降级成纯文本，把配置示例改坏。
- **中文 slug 博客要能反查**：`/blog/关键对话-读书笔记/` 这类中文 URL，正则必须用 `[\w\-]+`（Python3 的 `\w` 默认 Unicode），写成 `[A-Za-z0-9\-_]` 会漏掉全部中文命名的文章。

**写博客时自动 ingest**：收尾动作已固化进 `zacharyxue-blog` skill（自动判断够格→建页→commit→sync→build→报告），用户不必再提醒「顺便落库」。

## 三大操作

### 1. Ingest（落库/整理笔记）

触发：子皓说「整理笔记」「落库」「把这些内容收进 wiki」。

**输入源：**
- 博客文章：`/root/ZacharyXue.github.io/src/content/blog/*.md`（+ projects/）
- 微信读书笔记（weread-skills）、知识星球（zsxq）、对话中的知识点

**流程（一篇源 → 多个页面更新）：**
1. **通读原文全部正文**（read_file，不要只看大纲）再动手
2. **认知契约（先你出、后我整，2026-10 升级三段式）**：
   - 每篇提炼前，先引导子皓用自己的话说出该文的「本质认知/判断框架」（一句话本质 + 记住点）——**AI 只许追问，不许代答**
   - 确认吸收后才写进 wiki 页；没吸收的点宁可不建页
   - **产出物三段式**（面向子皓自己回看，不是对外文稿，所以"文风纯正"不是目标、"可回顾"才是）：
     1. `一、我的原始输出` — 子皓的原话/散写，**原样保留，一字不改**（含口述、跳跃片段、半成品问句）
     2. `二、整理稿` — AI 只做结构化 + 可读性：补衔接、分节、统一术语、生成索引
     3. `三、本次补了什么` — AI 列出自己加了哪些衔接句/小标题，便于日后分辨认知归属
   - 硬边界：**不生成子皓没说过、没想过的观点句**（AI 可重写他已说出的东西，不可生成他还没说的东西 —— 同 karpathy ramble session 机制）
   - 原文留档位置：**一律用同目录 `<page>.raw.md`，绝不写进页面正文**。两份都要进 git
   - ⚠️ **为什么不能用页脚段（2026-11-29 实锤）**：博客仓 `scripts/wiki-sync.py` 会把白名单目录
     （`concepts/{investing,cloud-native,llm-eng,algorithms,soft-skills}`、`entities/investing`）下的页面
     **自动同步并发布**到公开博客站 `/wiki/`。写在页脚 `## 原始输出留档` 的子皓原话会跟着页面一起出网。
     博客仓 sync 脚本已加 `*.raw.md` 排除，但**源页正文里不能再出现原话**。
3. **按分工铁律分流**：能提炼的→wiki；纯数据→告知子皓留在博客即可
4. **查 index.md + search_files**：已有页面？命中就更新，没有且够格（2+ 来源或核心）才建页
5. **写/更新页面**：
   - frontmatter 完整（title/created/updated/type/tags/sources/confidence）
   - wikilink 格式 `[[文件名|中文显示]]`；每页至少 2 个出链；「一句话本质」开头
6. **更新 index.md**（登记/改摘要/总页数）+ **log.md**（追加动作）
7. **commit**（git-crypt 自动加密）——只 commit 不 push，推送由子皓决定

**主题线分批**（先做 1-2 条线样例给子皓审，满意再铺开）：
投资（已完 9 篇）→ 云原生（volcano/containerd/linux-ops 3 篇）→ LLM工程（loop/judge/codex/上下文压缩）→ 算法（DP/单调队列/数论）→ 软技能（关键对话/控制论）

**批量 ingest 模式（2026-09-07 全部 5 线落库验证）**：
- 15 篇博客 → 3 个 delegate_task 并行子代理通读提炼（按主题线分组），子代理只读不写，输出 JSON（page_name/essence/points/remember/merge_with）
- 主代理拿到提炼后按规范写 wiki 页、更新 index/log/SCHEMA taxonomy、跑 lint（wikilink 断链 + index 完整性脚本）、commit 一次 + push 远端
- 子代理 context 必须写明：全部博客路径、wiki 分工铁律（去日期成立才进）、输出结构；schema 的 required 必须放顶层（properties 内部会报错）
- 例子：算法 6 篇→6 概念页、云原生 4 篇→4 页、LLM 5 篇→5 页、项目 3 篇→3 实体页、随笔（hello-world）判定不建页直接留博客

### 2. Query（回答子皓问题 / agent 检索知识记忆）

触发：子皓问知识性问题（如「我对水泥的判断框架是啥」），或 agent 需要子皓的背景知识时。

**流程：**
1. 读 index.md 定位相关页面
2. 命中则 read_file 相关页，综合回答（引用 wiki 页）
3. **有价值的答案回填**：如果是深度对比/综合分析，新建 queries/ 页面，别让结论消失进聊天
4. 更新 log.md

**关键：question 优先用 wiki 而不是重新去翻博客原文**——wiki 是编译过的知识，这是它存在的意义。

### 3. Lint（维护）

触发：周期性检查或刚做完大 ingest。

- 孤儿页（无入链）、断链（wikilink 指向不存在文件）→ 用脚本扫描
- index 完整性：每个页面都在 index.md
- frontmatter 完整 + tags 在 taxonomy 内
- 页面 >200 行提示拆分
- `confidence: low` / `contested` 页面清单给子皓复核

## Pitfalls（历史踩坑，必读）

- **实体页塞时点数据 = 白干**（用户明确纠正过）：+151% / PE / PB 这类下次看就过期
- **对比页进 wiki = 重复劳动**：博客原文已是归宿
- **wikilink 用中文 = Obsidian 死链**：必须 `[[文件名|中文显示]]`
- **git-crypt 密钥丢失 = 云端密文永久无解**：密钥必须 ≥2 处备份（本地 + 异地/微信恢复包）
- **用户报的目录名常不存在**：先对照 blog-source-map.md，再 clarify 确认，省一次全盘 find
- **用 AI 整理稿覆盖子皓原话 = 认知归属混乱**（2026-10 新增）：他会回头分不清"这句是我当时想的，还是 AI 补的"。凡沉淀他思考的产物，一律三段式（原始输出 / 整理稿 / 补了什么），原始输出永远一个字不改
- **对外文章 ≠ 自用笔记**（2026-10 修正）：本 wiki 与博客都以**子皓自己回看**为主，所以不套用"AI 文风会掉粉"那套严标准；只有当某篇明确用于对外换影响力时，才单独按严标准（观点句与行文逻辑由本人写）
- **写进 `concepts/cloud-native` 等白名单目录 = 自动出网**（2026-11-29）：博客仓有单向 wiki 发布机制，
  白名单目录下所有页自动同步到公开站 `/wiki/`。与个人隐私/项目细节相关的内容，要么不进白名单目录，
  要么页级 `visibility: private`；自用的原始输出留档一律走 `<page>.raw.md`

## 相关

- 博客仓库：/root/ZacharyXue.github.io（数据源 + 对外展示）
- Hermes 内置 `llm-wiki`（research）：通用 Karpathy 基建（SCHEMA 模板/lint 细节），本 skill 是其「子皓定制变体」
- zach-skills 其他：data-source-router（取数）、stock-analysis、investment-mindset
- 本 skill 的私有数据策略：同 career-data/social-data（独立 git 仓 + gitignore 保护不随公开仓泄露）