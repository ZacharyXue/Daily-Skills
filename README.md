# Zach Skills（重要自建技能库）

薛子皓的重要 Hermes skill 集。**只收录关键、长期可复用的自建 skill**（不是所有创建的 skill 都放这里）。所有 skill 遵循 Hermes skill 规范（YAML frontmatter + Markdown）。

> 记录原则：创建**重要/关键**的 skill 时才放入本目录并登记到下方索引。普通/一次性 skill 直接建在 `~/.hermes/skills/` 下，不在此记录。

## 挂载方式

通过 Hermes 配置 `skills.external_dirs: /root/zach-skills` 挂载（external dir 模式，`skill_manage` 就地读写本仓库文件），不需要软链。若外部仓库不可用，可单独软链某个 skill：

```bash
git clone git@github.com:ZacharyXue/Daily-Skills.git zach-skills
# 本仓已被 Hermes 的 skills.external_dirs 直接扫描，clone 到 /root/zach-skills 即自动加载
# （不要建软链，也不要拷贝副本到 ~/.hermes/skills —— 会造成"改了不生效"的两份实体）
```

## 本目录 Skill 索引

| Skill | 说明 | 触发场景 |
|-------|------|----------|
| [career-coach](career-coach/) | 职业成长教练：复盘工作/学习、判断价值、深挖技术、对齐业界、规划路径、沉淀简历 | 晚间复盘、职业困惑、学习路径规划 |
| [code-study](code-study/) | 问题驱动源码阅读系统：从用户可见行为出发追踪调用链，产出排查笔记推送飞书群 | 每日 cron 源码阅读、搞懂 bug 根因 |
| [concept-digestion](code-study/concept-digestion/) | 概念素材消化（外部 AI 对话/公众号长文）：取素材→认知契约(Step0 预测门，先他出后我整)→纠偏→开放问题收尾，产出三段式(原始输出/整理稿/补了什么) | 「消化这部分内容」、发外部 AI 对话/长文让讲透、引用飞书附件 |
| [code-study-interactive](code-study/code-study-interactive/) | 交互式源码深读：用户提问驱动的代码追踪、图解与深度讲解（区别于 cron 定时阅读） | 问某段源码怎么走、让追调用链、要图解 |
| [algorithm-problem-teaching](code-study/algorithm-problem-teaching/) | 算法题教学工作流：先原理后代码、渐进优化阶梯叙事、真实 benchmark 数据驱动、砍掉未掌握章节，并沉淀成博客 | 讲 LeetCode/面试题/数学题、要求出题解文章 |
| [skill-creation-guide](skill-creation-guide/) | 创建/管理重要自建 skill 的完整流程：规范、目录结构、挂载、README 维护 | 新建重要 skill、维护本仓库 |
| [skill-health-check](skill-health-check/) | Skill 健康度检查：发现重叠去重、按用户画像补盲区维度、检查引用/脚本/索引完整性 | 「看看 skill 有没有重叠」「skill 健康度检查」「按我的画像补 skill」 |
| [ETF 技术温度](industry-monitor-dashboard/references/instances/etf/README.md) | ETF 红利+行业/主题看板：5年估值分位+技术面+实时行情，双视角信号，HTML 落博客 public/exports/，手动触发更新（实例并入母纲，无独立skill） | 「更新ETF看板」「看红利该不该买/加仓」「改看板标的池」 |
| [stock-analysis](stock-analysis/) | 股票基本面深度分析：PDF 财报提取→商业模式→财务三表→利润构成→风险排查→企业道德/治理→同行对比→估值→芒格评估 | 分析个股、看商业模式/财务/同行 |
| [active-fund-evaluation](active-fund-evaluation/) | 主动基金评估：六维（规模收益/季报言行一致/回撤夏普/机构占比/持仓风格/费率）+ 经理任期内近三年「观点→调仓→结果」时间线言行一致性验证；东财 PDF 拉取脚本 | 评估主动基金值不值得买、对比主动基金、分析经理言行是否一致 |
| [investment-mindset](investment-mindset/) | 投资/人生决策思维模型库：芒格(25种心理倾向/多元思维模型/能力圈/逆向·第一视角)、巴菲特(价值投资四基石/护城河/安全边际/致股东信进阶概念)、李录(价值投资三基石/ROIC/文明演进/20年检验·防价值陷阱)、聂夫(低市盈率逆向/总回报公式)、马克斯(周期/第二层思维/情绪钟摆)、鹿鼎公(A股实战派/不亏损系统)、孙宇晨(按需召唤的另类视角) | 从大佬思维多角度分析投资/人生决策、避免单一视角偏颇、风险体检、大师对撞交叉验证 |
| [technical-approach](technical-approach/) | 技术面/操作层：何时买/买多少/何时卖/怎么分散 —— 分层择时(L0指数/L1 ETF/L2周期)、趋势系统(均线/破位+死叉)、三层止损(仓位→趋势→逻辑)、仓位与杠杆纪律（来源：《超级鹿鼎公414》陪读产物） | 问买点/卖点/止损/仓位/分散/择时/技术面/止盈/被套怎么办 |
| [whale-holdings](whale-holdings/) | 大佬持仓跟踪：SEC 13F 机构持仓披露，巴菲特/李录/Burry 等买什么、加仓、清仓 | 说「看下 XX 的持仓」「13F」 |
| [industry-monitor-dashboard](industry-monitor-dashboard/) | **看板综合母纲**：行业+龙头/ETF 监测看板的通用方法论（注释驱动指标元数据、免费源取数、自包含HTML、财报提取）；水泥/ETF 作为**实例**并入 references/instances/，不单独成 skill | 「做XX监测看板」「更新水泥/ETF看板」「看水泥/红利现状」 |
| [dashboard-style](dashboard-style/) | **看板风格模板+数据规范**：自包含HTML骨架(details折叠/多线SVG/表格/徽章)、数据走 data-source-router、看板索引(dashboards-index.md) | 「做新看板」「复用看板模板」「看有哪些看板」 |
| [housing-rent-buy-dashboard](housing-rent-buy-dashboard/) | 北上广深+杭苏「租房vs买房」租售比看板：房价/租金/售租比/分区 + 房天下新房趋势 + LPR，含 fetch/render 脚本与逐月更新命令 | 问租售比、租房还是买房划算、城市/分区房价租金 |
| [reits-dashboard](reits-dashboard/) | 保租房 REITs 看板：全量保租房 REITs 的分派率/P-NAV/出租率/回撤/收缴率「历史区间+当前位置」，数据取自定期报告原文 PDF | 更新保租房REITs看板、季报出来刷新、REITs 有没有性价比 |
| [data-source-router](data-source-router/) | **统一数据源层**：数据源地图 + SQLite缓存 + Tier路由 + 合规红线。其他 skill 及未来 skill 一律通过本层取数，杜绝重复探索/拿错数据/烧token。覆盖 A股/港股/美股行情与K线(腾讯)、A股财报(东财datacenter)、美股财报(SEC)、宏观(统计局)、GitHub 仓库/Issues/PR/Release/搜索/健康度(REST) | 任何需要拉金融或 IT 数据的任务 |
| [opencode-go-model-selection](opencode-go-model-selection/) | **opencode-go 模型选择 + 429 排错**：配额机制($12/5h+$30/周+$60/月)、模型性价比(便宜→请求多)、多模态判定、切换主模型、GoUsageLimitError(周配额用尽)排查 | 对话报「iteration/retry backoff」「429配额用尽」、问「哪个模型省钱/有多模态」、切换主模型 |
| [zacharyxue-blog](zacharyxue-blog/) | ZacharyXue.github.io 博客**唯一** skill（2026-11-29 合并原 zihao-blog）：写作工作流与引用/原创边界规范、排版偏好、构建与线上验证、目录/图标/表格/代码块/Mermaid 等前端坑 | 写博客、发文章、修渲染、改版式 |
| [share-card-design](share-card-design/) | 数据分享图设计（小红书竖版）：封面五层框架、矛盾标题生成规则、配色语义、排版压缩顺序、文案套路 | 做小红书/朋友圈数据图、给单只标的出「一图看懂」 |
| [web-to-epub](web-to-epub/) | 网页/文档站 → EPUB：爬清单（sitemap+BFS+版本目录识别）→ 确认范围 → percollate 合并成书 → 逐章校验（字数/代码块/薄页面/结构合规）；含 toepub 封装（语言自动修正、--no-sandbox、Chromium 复用） | 「这个网页转 EPUB」「官网文档做成一本 EPUB」「转成 epub 给我」、给文档站 URL 想离线读 |
| [ttskill-cli](ttskill-cli/) | 天天基金 ttskill CLI 全流程：安装、33 个业务包、取数口径与坑、扫码登录（含 ECS 凭证 patch + cloudflared 隧道登录，见 `references/headless-deploy.md`） | 天天基金/ttskill、基金持仓净值季报、指数估值、服务器上部署登录 |
| [site-login](site-login/) | 网页数据源登录管理：headless 守护式扫码登录、登录态持久化与复用（适配器：雪球） | 数据源要登录、扫码登录、登录态失效 |
| [social-coach](social-coach/) | 社会分寸教练：该说什么/该做什么，底线三条（不刻薄/不说人坏话/不起争执），三大模式 | 社交场景问答、复盘社交失误、拿捏分寸 |
| [zach-llm-wiki](zach-llm-wiki/) | 个人知识库 LLM Wiki 工作流：博客 vs wiki 分工、ingest 提炼（含反馈闭环）、query 检索、lint 维护、git-crypt 加密恢复 | 沉淀知识进 wiki、查 wiki、维护知识库 |

## 仓库结构

```
zach-skills/
├── README.md            ← 本文件：索引 + 挂载说明
├── docs/
│   └── used-skills.md   ← 使用中的重要外部/开源 skill 记录（天天基金、微信读书等）
└── <skill-name>/        ← 每个重要自建 skill 一个目录（SKILL.md + references/ + scripts/）
```

## 开发规范

- 每个自建 skill 必须有：`name`（小写连字符）、`description`（含触发时机）、`version`
- 本仓库走 external_dirs 挂载，`skill_manage` 就地改仓库文件（不做软链）
- 修改自建 skill 直接改仓库文件，改完 `git add + commit`
- 代码只 commit 不 push，推送由用户自行决定
- 新增/删除/合并本目录 skill 必须同步更新本 README 索引表

## 相关

- Hermes 官方文档：https://hermes-agent.nousresearch.com/docs