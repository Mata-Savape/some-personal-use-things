---
name: pdf-course-mindmap
description: 把课程 PDF 课件批量解析成两个离线单文件 HTML：「知识点手册（章节导航 + 详细知识点卡片 + 要点 + 课件原页插图 + 多关键词搜索）」和「可交互思维导图（SVG 手绘 + 点击展开 + 详情面板 + 搜索高亮 + 导出 SVG）」。包含：用 PyMuPDF 逐页抽文本并清洗、把逐页文本交给子代理写成 outline JSON（两级/三级树：page/summary/points/placeholder）、把课件页渲染成插图并挂到对应主题、字体子集化内嵌（app_font.ttf + seguisym）、离线行内数学排版 mathkit.js（分数/上下标/根号/积分上下限/函数名收紧）、两套模板的构建脚本、无头 Chrome 几何与交互验收脚本、以及中文排版/文件名坑位清单。当用户说「用 HTML 生成每章知识点目录」「把这份课件做成可交互目录/脑图」「用思维导图总结一下」「解析 PDF 做课程知识点图谱」「把课件整理成详细知识点手册」时使用。
---

# PDF 课件 → 知识点手册 / 思维导图（单文件 HTML）

已在一门课的完整任务中验证：7 份数字电路课件 PDF → 知识点手册（40 个主题 / 332 个节点 / 1537 条要点 / 35 张课件原页插图）+ 可交互思维导图（345 节点），两页交互零报错。
**总原则：先把课件文本结构化（JSON），再让模板吃数据；只做单文件 HTML（离线、无外链）；每一步都用无头浏览器验收。**

---

## 一、先看是否适用

| 用户请求 | 用哪套模板 |
|---|---|
| 「每章知识点目录」「详细知识点手册」 | `assets/toc_template.html` + `scripts/build_toc.py` |
| 「思维导图总结一下」「脑图」「知识图谱」 | `assets/mindmap_template.html` + `assets/mindmap.js` + `scripts/build_mindmap.py` |
| 两个都要 | 两套共用同一份 `outline_<key>.json`，先后产出两个 HTML |

不适用：只要纯静态 PDF/图片、只要 Word/PPT（走 office 类技能）、无交互的简表。

---

## 二、固定流水线（照顺序做，别跳）

> 所有脚本都通过环境变量配置，见第四节的「配置表」。默认值就是这次任务的数字电路配置，换课改环境变量 + 改 `CHAPTERS`。

1. **抽取 PDF 逐页文本** — `scripts/extract.py`
   - 用 PyMuPDF `page.get_text("text")`，每页前加 `===== PAGE N =====` 写入 `<COURSE_ROOT>/text/<key>.txt`，并写 `<key>.meta.json`（`{key, file, pages}`）。
   - 默认 7 份数字电路课件；换课用 `COURSE_PDFS="key=file.pdf;key2=file2.pdf"` + `COURSE_PDF_DIR=...`。
2. **清洗文本** — `scripts/clean.py`
   - 去空行、母版占位符、孤立页码/日期，输出 `<key>.clean.txt`，页标记改为 `===== P<N> =====`（N 是 **PDF 物理页序**，1 基；`#page=N` 就用它）。
3. **整理成 outline JSON** — 子代理 / 模型自己写 `outline/outline_<key>.json`，规范见 `references/SPEC.md`。
   - 结构：`{chapter, lecture, source, summary, topics:[{title, page, summary, points[], placeholder, children:[{title, page, points[], children:[...]}]}]}`。
   - 一级 = 课件大节；二级 = 小节/知识点/例题；最多再嵌一层。每个二级节点至少 4 条 points，三级至少 2 条；民细勿略。
   - `points` 里写课件实际讲的定义、公式、规则、真值表、步骤、例题数值、结论、易错；**只用课件真实内容，不许编造**。
   - 公式用纯文本线性记法（`F = A + B`、`Q^(n+1)`、`A'`、`√(x)`、`a/b`），**禁止 LaTeX**；PPT 里被抽成乱码的数学斜体字母（𝐾、𝐴）要换回 ASCII 再写。
   - 只有提纲页、正文没展开的小节 → `placeholder: true`，保留虚线徽标，别假装完整。
   - 写完自己 `python -X utf8 -c "import json;..."` 验证合法 JSON。
4. **把课件原页做成插图** — `scripts/mk_figs.py` + `scripts/map_figs.py`
   - `mk_figs.py`：对每份课件挑代表页（`CHOSEN`），PyMuPDF 渲染 `get_pixmap(matrix=Matrix(W/pg.rect.width, ...))`，860px 宽 JPEG quality 70 → `figs/<key>_P<page>.jpg`，`caption` 取该页最深节点标题，写 `figures.json`。
   - `map_figs.py`：把每张图按节点页码映射到所属一级主题序号 `topic`（写回 `figures.json`）。
   - 想换页只改 `CHOSEN` → 先重跑 `mk_figs.py`（它会重置 figures.json，丢掉 topic 字段）→ 再跑 `map_figs.py`。
   - 构建时 `build_toc.py` 把 `figs/*.jpg` 读成 base64 内嵌进手册（`renderFigs` 把图放在 `t.figures` 主题卡片里，点图在新标签打开该页 PDF）。导图不嵌图。
5. **字体子集化内嵌** — `scripts/make_font.py`
   - 主字体 `FONT_SRC`（默认 `D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf`，SDK_SC_Web Heavy）+ 符号回退 `C:\Windows\Fonts\seguisym.ttf`。
   - 扫描 `outline/outline_*.json` + 两模板 + `mindmap.js` + `mathkit.js` + 两个 build 脚本 + ASCII + 数学符号表，收集要用的字。
   - `subset.Options()`：`flavor="woff2"`, `desubroutinize=True`, `layout_features=["*"]`, `name_IDs=["*"]`, `notdef_outline=True`, `recalc_bounds=True`, `drop_tables += ["DSIG"]`。
   - 输出 `app_font_subset.woff2/.b64` 与符号回退 `app_font_sym.woff2/.b64`（缺字由 `seguisym` 补；只嵌主字体会让 `− ⇒ ∀ ∫` 变豆腐块）。
   - **顺序：改了 outline 或模板后先跑 build（或至少跑 make_font），再跑 build 生成最终 HTML**（构建读 `.b64` 文件）。换字体后必须重测根号对齐（见验收）。
6. **构建两页** — `scripts/build_toc.py` / `scripts/build_mindmap.py`
   - 读 `CHAPTERS`（章号、标题、课件 key）→ 读 `collection` 不需要（这是 PDF 课，不是视频课）→ 读 `outline_<key>.json` 与 `text/*.meta.json` → 注入 `/*__DATA__*/` 与 `/*__FONT__*/` / `/*__FONT2__*/` → 写 `<COURSE_OUT>/<COURSE_NAME>-知识点手册.html` 与 `-思维导图.html`。
   - 模板里写死的课程名（「数字电路与逻辑设计」）由脚本用 `COURSE_NAME` 统一 `replace`，用于 `<title>`、品牌名、导图根节点、导出 SVG 文件名。
   - 构建脚本打印 `stats`：`{lectures, topics, nodes, points}`（手册另打 `index` 条数）。
7. **无头验收** — 第四节命令；看图修排版，至少过完第六节清单。
8. **交付** — `present` 两个 HTML，最终回复「结果先行」：文件路径 + 结构/交互一句 + 说明。

---

## 三、两套模板的现状与扩展点

### 3.1 手册（`build_toc.py` + `assets/toc_template.html`）
- 左栏三级目录（章 → 讲 → 主题，可展开） + 右栏：章头 → 讲头（页码/主题数/节点数/摘要 + 主题 chips）→ 主题卡（`topic`）→ 主题摘要 + 引导要点（`pts lead`）→ **课件原页插图**（`figs`）→ 子节点 `details.node`（含要点 + `P 页码 ↗` 链接）。
- 顶部：搜索框（空格分词逐词 AND，对 `title + summary + points + ch + lecture` 匹配，最多 300 条，`<mark>` 高亮）、`展开全部/收起全部`、统计块 `#stats`（份课件/主题/节点/要点）。
- 交互：点侧栏自动展开对应章/讲/主题并 `flash`；`IntersectionObserver` 滚动 spy 高亮侧栏但不强制折开分支；`/` 聚焦搜索、`Esc` 清空。
- 视觉：Swiss 风（`--paper:#fafaf8`、`--ink:#0a0a0a`、`--accent:#002FA7`）；内嵌 `AppFont` 子集。
- 注入点：`toc_template.html` 第 8/9 行 `/*__FONT__*/` `/*__FONT2__*/`，第 348 行 `/*__DATA__*/`。
- 页码链接：`pdfHref(file, page) = encodeURI('课件/' + file) + '#page=' + page`，页面相对同目录的 `课件/` 文件夹；PDF 文件名带空格/括号由 `encodeURI` 转义。
- 文件名均以 `NAME + "-知识点手册.html"`。

### 3.2 思维导图（`build_mindmap.py` + `mindmap_template.html` + `mindmap.js`）
- 手写 SVG 渲染：根（课程名）→ 章（5 色 `CHAPTER_COLORS`）→ 讲（两行：`第 NN 讲` + 标题）→ 主题 → 知识点/叶子；节点文本放进 `foreignObject` 用 `MathKit.html` 排版；默认章节点折叠（`open:false`），只见章。
- 交互（全在 `mindmap.js`）：点击节点展开/折叠；右侧详情面板（标题、页码链接 `P6 · 课件原页 ↗` → `课件/...pdf#page=6`、要点列表、下级节点）；空白拖拽平移、滚轮缩放；工具栏 `− / + / 适应 / 到主题 / 全部展开 / 导出 SVG`；搜索：空格分词逐词 AND、`match` 高亮、自动展开祖先、定位首位命中、`#qCount` 显示「N 条」、`/` 聚焦、`Esc` 清空。
- `mindmap.js` 里 `measure()` 的 `padL/padR/maxText` 与 `nodeSVG()` 的 x/y 配对：主题节点 x=48、lecture 两行 y=16/35、叶 y=17 起每行 18px。改前者必须同步后者。
- 节点宽度用离屏 `#mmMeasure`（样式必须与 `.mm-html` 完全一致）测量。
- 导出 SVG 在 clone 里插 `<style>`，**数学 CSS 三处同步**：`toc_template.html`、`mindmap_template.html`、`mindmap.js` 末尾导出样片。
- 根节点副标题用 `DATA.stats` 拼；导出文件名 `<COURSE_NAME>-思维导图.svg`（由 `COURSE_NAME` 替换后固定为 `<NAME>-思维导图.svg`，见 `mindmap.js` 导出处）。
- 注入点：`mindmap_template.html` 第 8/9 行 `/*__FONT__*/` `/*__FONT2__*/`，第 150 行 `/*__DATA__*/`。

### 3.3 `assets/mathkit.js`（离线行内数学排版）
- IIFE，暴露 `MathKit.html(text, terms)`：把纯文本线性公式转成带样式的 HTML（分数、上下标、根号、积分上下限、函数名收紧），并给搜索命中的词加 `<mark>`。
- 支持的记号：`a/b` 真分数、`x^2`/`x_0`/`Q^(n+1)`、`√(x)`/`√3`（只盖数字）、`∫_a^b`、`|...|`、希腊字母、`lim` 等函数名（`FNAME_LIST`）。
- 关键点：中文上下文的 `/` 不转分数（`atomsHaveCJK`）；`√` 后数字只取 `/^\d+(\.\d+)?/`（`√3a` 横线只盖 3）；`convertSup` 必须透传 `rad`；函数名要用 `FNAME_RE` 带前缀捕获防 `arcsin` 被 `sin` 抢；渲染顺序：转义 → `<mark>` → 包 `.fname`。
- 样式要求：`.fname{letter-spacing:0;white-space:nowrap}`；`.fx .fn` 需 `align-self:stretch` 否则分数线短；根号线宽只写整数 px（Chrome `border-width` 按 `round()` 取整：1.8→1、2.5→2），改 px 要同步根号的 `padding-top:calc((var(--k)*.8075 - .8075)*1em - 2px)`。

---

## 四、环境与命令（Windows / DSH 桌面）

```powershell
$py  = 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$node= 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
$sk  = 'C:\Users\38406\.dsh\skills\pdf-course-mindmap\scripts'

# 0) 换课程时先设环境变量（默认值=数字电路）
$env:COURSE_ROOT  = 'D:\inner class\_shuzi'          # 工作目录：text/ outline/ figs/ figures.json app_font_*.b64
$env:COURSE_OUT   = 'D:\学习资料\数字电路与逻辑设计'  # 产物目录（手册里用相对的 课件/ 指向 PDF）
$env:COURSE_NAME  = '数字电路与逻辑设计'              # 课程名，也成就输出文件名前缀
$env:COURSE_PDF_DIR = 'D:\学习资料\数字电路与逻辑设计\课件'   # PDF 位置（extract / mk_figs）

# 1-2) 抽取 + 清洗 PDF 文本
& $py -X utf8 "$sk\extract.py"
& $py -X utf8 "$sk\clean.py"
# 3) 子代理写 outline\<key>.json（见 references/SPEC.md）
# 4) 插图
& $py -X utf8 "$sk\mk_figs.py"
& $py -X utf8 "$sk\map_figs.py"
# 5) 字体子集（改了 outline / 模板后要重跑）
& $py -X utf8 "$sk\make_font.py"
# 6) 构建两页
& $py -X utf8 "$sk\build_toc.py"
& $py -X utf8 "$sk\build_mindmap.py"
# 7) 验收（都要 exit 0）
& $node "$sk\check_toc.js"          # 手册：横向溢出 / 卡片越界 / 裁剪 / pageerror
& $node "$sk\check_overflow.js"     # 导图：展开全部后节点内容溢出 rect
& $node "$sk\check_figs.cjs"        # 手册：插图加载、在卡片内、链接、无错
& $node "$sk\check_interact.cjs"    # 两页交互：搜索/跳转/展开收起/导图搜索/面板链接
```

- 依赖：Python 有 `pymupdf`、`Pillow`、`fontTools`；Node 侧用系统 Chrome（`C:/Program Files/Google/Chrome/Application/chrome.exe`）+ `C:/Users/38406/.dsh/profiles/desktop/node_modules/playwright-core`；所有脚本顶部写死了这些路径，环境不同就改。
- `shot.cjs`：任意页面截图 + console/pageerror + 计数（`node shot.cjs <fileUrl> out.png 1280 viewport`）。
- 截图查看用 `read_image`；中文路径 `file://` 用 `pathToFileURL`（自动编码）。
- **构建脚本必须 `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')`**，否则 PowerShell 里中文乱码；读文件显式 `encoding='utf-8'`。
- pwsh 里 `python -c` 传多行带引号脚本易被吃引号报 SyntaxError → 写临时 `.py` 文件再跑。

### 配置表（环境变量）

| 变量 | 默认 | 被谁读 | 含义 |
|---|---|---|---|
| `COURSE_ROOT` | `D:\inner class\_shuzi` | 全部脚本 | 工作目录（text/ outline/ figs/ figures.json app_font_*.b64） |
| `COURSE_OUT` | `D:\学习资料\数字电路与逻辑设计` | build_*、check_* | 产物输出目录 |
| `COURSE_NAME` | `数字电路与逻辑设计` | build_*、check_* | 课程名 / 输出文件名前缀 / 模板替换 |
| `COURSE_PDF_DIR` | `D:\学习资料\数字电路与逻辑设计\课件` | extract.py、mk_figs.py | PDF 所在目录 |
| `COURSE_PDFS` | 空（用内置 7 份数字电路清单） | extract.py | `"key=文件名.pdf;key2=文件名2.pdf"` |
| `FONT_SRC` | `D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf` | make_font.py | 主字体 TTF（符号回退固定 `seguisym.ttf`） |
| `WHISPER_MODEL_DIR` | 仅另一技能（视频转写）用 | — | 本技能不用 |

### `CHAPTERS` 配置（两个 build 脚本顶部，必须一致）
- 每项 `(chapter_id, chapter_num, chapter_title, [课件 key 列表])`。章号**沿用教材原章号**，缺章（如无第 3 章）不重编号。
- 讲义 h3 显示 `第 NN 讲`（按顺序编）、标题取 outline 里的 `lecture`（缺省回退 key）。

---

## 五、数据与模板分离（必须坚持）

- `outline_<key>.json` 是唯一事实源；HTML 里内嵌的 `const DATA = {...}` 由构建脚本注入，**不要手改生成物**，改 JSON/模板后重建。
- 同一份 outline 同时喂手册和导图；改字段名要同步两个 build 脚本与 `mindmap.js`。
- 构建脚本统计：讲数、主题数、节点数、要点数；回复里报这些数字前先看 build 输出的 `stats`。
- `figures.json` 会被 `mk_figs.py` 覆盖（不含 `topic`），必须 `mk_figs → map_figs` 连着跑。
- 页面顶部/页脚/hero 的说明文案（章数、份数、「仅整理已提供的……」）和具体课程名是模板里写死的默认值，换课后检查 `build_toc.py`/模板文案，别照抄数字电路的 5 章/7 讲。

---

## 六、验收清单（交付前逐项打勾）

- [ ] `build_toc.py` / `build_mindmap.py` 输出 `stats` 与课件实际数量一致（讲/主题/节点/要点）
- [ ] `check_toc.js`：`scrollWide 0`、`clipped 0`、`elementsBeyondViewport 0`、`pageErrors []`
- [ ] `check_overflow.js`：`foOverflow 0`、`svgOverflow 0`、`rectOverflow 0`、`pageErrors []`
- [ ] `check_figs.cjs`：`broken 0`、`outside []`、`errs 0`；页数和链接数 > 0（没插图时 figs 0 也可）
- [ ] `check_interact.cjs`：手册搜索命中数正确、点结果能跳并展开、按钮「展开全部/收起全部」来回切换恢复、`missingPdf []`；导图搜索 `N 条` 与 `match` 数一致、面板链接是 `课件/...pdf#page=N`、`errs []`
- [ ] 抽 3 个 `#page=N` 链接能在浏览器打开对应 PDF 页
- [ ] 至少截图目视 1280/1440 宽一次
- [ ] 页面顶部/侧栏/页脚写死的章数、份数、说明与数据一致；文件名里没有残留旧课程名
- [ ] 改动字体/根号后复跑 `check_toc.js` 看根号对齐（`.rad`）

---

## 七、坑位速查（踩过一次就别踩第二次）

| 现象 | 原因 | 处理 |
|---|---|---|
| 文字被截断/重叠 | 节点宽高按 13px/18px 行高算，但 `padL` 或文本起始 x 没同步 | 同步 `measure()` 与 `nodeSVG()` 的 x/y；主题节点左侧留 48px 给编号 |
| 顶层标题与 `讲 1` 标签重叠 | lecture 节点高度不足 | 高度按 `32 + 行数*18`，两行文本 y 用 16/35 |
| 导图搜索 0 条 | 关键词是连续短语/用词不对 | 空格分词逐词 AND；索引里拼入 `num`、`points`；换课件原词（例：`状态图` 能搜到，`状态机` 搜不到） |
| 搜索词写得太多太宽 | 未限制条数 | 结果截断 300 条 + 显示总数；导图只高亮不改结构 |
| 中文乱码 | PowerShell + Python 默认编码 | 脚本开头 `io.TextIOWrapper(..., encoding='utf-8')`，读写显式 `utf-8` |
| 模板改了没生效 | 改的是生成物 HTML | 改模板/JSON 后重跑构建脚本 |
| 页码对不上 | 用了 PDF 母版页码 | 统一物理页序；看文本页标记，按 `#page=N` 能打开为准 |
| `file://` 中文 URL 打不开 | 空格/中文未编码 | 用 `pathToFileURL` / `encodeURI`；PDF 相对路径用 `encodeURI('课件/'+file)` |
| 换课后页面还写着「数字电路与逻辑设计」 | 模板里写死了课程名 | `COURSE_NAME` 环境变量；建时已统一替换（模板/`mindmap.js` 根节点/导出名） |
| 图和主题对不上 / `topic` 丢失 | 只跑了 `mk_figs.py` | `mk_figs.py` 后必须再跑 `map_figs.py` |
| 根号/符号豆腐块 | 只嵌了主字体 | 跑 `make_font.py` 生成主字体 + `seguisym` 两段 `@font-face` |
| 关键区别：这份 skill 用本地内嵌字体、无 CDN、无外链；不要退回 CDN 方案 |

---

## 八、本技能的文件清单

```
C:\Users\38406\.dsh\skills\pdf-course-mindmap\
├─ SKILL.md                    ← 本文件（执行细则）
├─ README.md                   ← 面向使用者的说明
├─ references\
│   └─ SPEC.md                 ← outline_<key>.json 规范（子代理必读）
├─ assets\
│   ├─ toc_template.html       ← 手册模板（/*__FONT__*/ /*__FONT2__*/ /*__DATA__*/）
│   ├─ mindmap_template.html   ← 导图模板
│   ├─ mathkit.js              ← 离线行内数学排版（MathKit.html）
│   └─ mindmap.js              ← 导图渲染/交互/导出
└─ scripts\
    ├─ extract.py              ← PDF → text/<key>.txt + meta
    ├─ clean.py                ← 清洗 → <key>.clean.txt（===== P<N> =====）
    ├─ mk_figs.py              ← 选页渲染插图 → figs/ + figures.json
    ├─ map_figs.py             ← 图 → 主题序号映射（写回 figures.json）
    ├─ make_font.py            ← 字体子集化 + base64（主字体 + seguisym 回退）
    ├─ build_toc.py            ← 手册构建
    ├─ build_mindmap.py        ← 导图构建
    ├─ check_toc.js            ← 手册几何验收
    ├─ check_overflow.js       ← 导图几何验收
    ├─ check_figs.cjs          ← 插图验收
    ├─ check_interact.cjs      ← 两页交互验收
    └─ shot.cjs                ← 通用截图 + 错误计数
```

- 本次任务的原始工作区：`D:\inner class\_shuzi\`（outline/ text/ figs/ figures.json、`mathkit.js` 等）；产物：`D:\学习资料\数字电路与逻辑设计\数字电路与逻辑设计-知识点手册.html`、`…-思维导图.html`。
- 数学排版细节另见 `D:\inner class\数学排版与显示规范.md`（8 节，含 mathkit 源码级说明与避坑清单）。
- 相关技能：`bilibili-course-summary`（把 B 站视频课转成考法/题型手册 + 导图，用的是另一套模板，别混用）。
