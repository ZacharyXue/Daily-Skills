# Pagefind 接入实录（2026-09 博客改造，Astro 5 + pagefind 1.5）

目标: 静态站全文搜索（此前只搜标题+描述）。现已落地，此文件是给未来的自己看的踩坑地图。

## 安装与构建钩子
```
npm install pagefind @astrojs/sitemap
# package.json scripts.build:
"build": "astro build && pagefind --site dist"
```
pagefind 输出 dist/pagefind/（pagefind.js + wasm + index/*.pf_index + fragment/*.pf_fragment）。

## 三个致命坑（按出现顺序）
1. 普通 `<script src="/pagefind/pagefind.js">` 加载 → 报 "Cannot use 'import.meta' outside a module"
   pagefind.js 是 wasm-bindgen 产物，内部用 import.meta.url 定位 wasm；非 module 执行即崩。
2. `<script type="module">` 动态插入 → 不再报错，但 **window.pagefind 仍是 undefined**——1.x 只 `export {search, ...}`，不写全局。
3. 源码里直接写 `import('/pagefind/pagefind.js')` → Vite 构建期尝试解析 public 相对路径 → "Rollup failed to resolve import ... from src/pages/blog/index.astro" → **整个 build 失败**；且失败残留让 dist 出现 chunks/renderers.mjs（SSR 混合假象）。

## 正确加载（可工作，复制即用）
```js
const dynImport = new Function('url', 'return import(url)');
function loadPagefind() {
  return new Promise(resolve => {
    const w = window;
    if (w.pagefind) return resolve(w.pagefind);
    dynImport('/pagefind/pagefind.js')
      .then(mod => { w.pagefind = mod; resolve(mod); })  // 缓存模块导出
      .catch(() => resolve(null));
  });
}
```
`new Function` 字符串内的 import 不被 Vite 静态分析，运行时动态 import ESM。

## 结果渲染（数据是异步的）
Pagefind 1.x `search(term, {limit})` 返回 `{results:[{id,score,words,...}]}`，**每条要 `await result.data()`**：
```js
const res = await pf.search(kw, { limit: 30 });
for (const r of res.results) {
  const data = await r.data();   // {url, meta:{title,...}, content(带<mark>的截断摘要)}
  // 渲染 data.meta.title / data.url / data.content
}
```
同步访问 `r.data.meta` 是 undefined（踩过：UI title 全变 untitled 的坑）。content 可直接 innerHTML（mark 高亮是官方生成的）。

## 索引范围圈定
无 data-pagefind-body 时构建日志: `Did not find a data-pagefind-body element ... Indexing all <body> elements` → 导航/页脚/hero 全进索引，搜"队列"会出 `#队列`、`你好，我是 Zachary Xue 👋` 等噪声。
修复: 布局里把页面主体包起来，导航/页脚天然排除：
```html
<!-- BaseLayout -->
<div data-pagefind-body><slot /></div>
<!-- 首页 hero 无检索价值 -->
<section class="hero" data-pagefind-ignore>
```
重建后日志变 `Found a data-pagefind-body element`，词数下降（7060→6271），结果干净。

## 中文分词与阈值实测
- "单调队列" 精确命中《滑动窗口最大值》首条；"质数"/"动态规划"/"docker"/"Monotonic" 均正常 → CJK 索引本身没问题
- threshold 参数（0.2~0.5）对 CJK 匹配**无影响**
- 乱码词（zzzz不存在词zzzz / qwertyuiop / xyznonexistent / 纯无意义大写串）仍返回 1~7 条低分结果（含汉字单字或 xyz 变量名命中）→ Pagefind 宽容/模糊匹配，属预期行为，不必为此加"无结果"过度设防
