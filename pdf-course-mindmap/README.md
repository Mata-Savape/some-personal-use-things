# pdf-course-mindmap 使用说明

> 一句话：把课程 PDF 课件变成**两个能双击打开的单文件 HTML**——带章节导航、详细知识点卡片、课件原页插图和搜索的知识点手册，以及可折叠的交互式思维导图。
> 说明面向使用者与维护者；执行细则、坑位、验收清单见 `SKILL.md`。

---

## 一、它能做什么

| 输入 | 输出 |
|---|---|
| 一批课件 PDF（同一门课） | `<课程名>-知识点手册.html`：左栏三级目录（章→讲→主题），右栏逐主题的知识点卡片——摘要、要点列表、**课件原页插图**（点图可打开对应的 PDF 页）、可折叠子节点；顶部多关键词搜索（空格分词取交集）、`P 页码 ↗` 直跳 PDF 对应页、展开/收起。 |
| 同一批 PDF | `<课程名>-思维导图.html`：手绘 SVG 导图（课程根 → 章 5 色 → 讲 → 主题 → 知识点），点击节点展开/折叠，右侧详情面板（要点 + 课件页码链接），拖拽平移、滚轮缩放、搜索命中高亮、`N 条` 计数、导出 SVG。 |

两页共用同一份 `outline_<key>.json` 数据源，改数据后各自重建即可。
产物无外链依赖、无需服务器、离线可用；字体以内嵌子集形式写进 HTML；课件页码链接用相对路径 `课件/...pdf#page=N` 指向同目录的 PDF 副本（或把 `课件/` 文件夹放到 HTML 旁边）。

---

## 二、目录结构

```
C:\Users\38406\.dsh\skills\pdf-course-mindmap\
├─ SKILL.md                    ← 执行细则（模型读）
├─ README.md                   ← 本说明
├─ references\
│   └─ SPEC.md                 ← outline_<key>.json 规范（子代理必读）
├─ assets\                     ← 模板与前端脚本（不要直接改生成出的 HTML）
│   ├─ toc_template.html       ← 手册模板（注入点 /*__FONT__*/ /*__FONT2__*/ /*__DATA__*/）
│   ├─ mindmap_template.html   ← 导图模板（同上）
│   ├─ mathkit.js              ← 离线行内数学排版 MathKit.html(text, terms)
│   └─ mindmap.js              ← 导图渲染 + 交互 + 导出
└─ scripts\
    ├─ extract.py              ← PDF → text/<key>.txt + <key>.meta.json
    ├─ clean.py                ← 清洗 → <key>.clean.txt（页标记 ===== P<N> =====）
    ├─ mk_figs.py              ← 选页渲染插图 → figs/ + figures.json
    ├─ map_figs.py             ← 把图映射到一级主题序号（写回 figures.json）
    ├─ make_font.py            ← 字体子集化 + base64（主字体 + seguisym 回退）
    ├─ build_toc.py            ← 手册构建
    ├─ build_mindmap.py        ← 导图构建
    ├─ check_toc.js            ← 手册几何验收
    ├─ check_overflow.js       ← 导图几何验收
    ├─ check_figs.cjs          ← 插图验收
    ├─ check_interact.cjs      ← 两页交互验收
    └─ shot.cjs                ← 通用截图 + 错误计数
```

---

## 三、换一门课怎么用

1. **设配置**（环境变量，默认值=数字电路）：

   ```powershell
   $env:COURSE_ROOT  = 'D:\inner class\_shuzi'          # 工作目录：text/ outline/ figs/ figures.json app_font_*.b64
   $env:COURSE_OUT   = 'D:\学习资料\数字电路与逻辑设计'  # 产物目录
   $env:COURSE_NAME  = '数字电路与逻辑设计'              # 课程名，同时是输出文件名前缀
   $env:COURSE_PDF_DIR = 'D:\学习资料\数字电路与逻辑设计\课件'
   ```

   换一套完全不同的课件时，用 `COURSE_PDFS="key=文件名.pdf;key2=文件名2.pdf"` 指定清单，并在 `scripts\build_toc.py` 与 `scripts\build_mindmap.py` 顶部改 `CHAPTERS = [(章id, 章号, 章标题, [key...])]`（两处保持一致）。教材缺章不重编号。

2. **抽文本**：

   ```powershell
   $py  = 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
   $node= 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
   $sk  = 'C:\Users\38406\.dsh\skills\pdf-course-mindmap\scripts'
   & $py -X utf8 "$sk\extract.py"
   & $py -X utf8 "$sk\clean.py"
   ```

   得到 `text\<key>.clean.txt`（每页 `===== P<N> =====`，N 是 PDF 物理页序）和 `<key>.meta.json`。

3. **写 outline**：为每份课件写 `outline\outline_<key>.json`，规范见 `references\SPEC.md`：
   `{"chapter","lecture","source","summary","topics":[{"title","page","summary","points":[],"placeholder","children":[...]}]}`。
   - `page` 用 PDF 物理页序（`#page=N` 用这个 N）；只有提纲页的小节标 `placeholder: true`。
   - 二级节点至少 4 条 points，三级至少 2 条；写课件真实讲的定义/公式/规则/步骤/例题/结论。
   - 公式用纯文本（`F = A + B`、`Q^(n+1)`、`A'`、`√(x)`、`a/b`），禁用 LaTeX。
   - 写完 `json.load` 校验一遍。

4. **插图（可选）**：改 `scripts\mk_figs.py` 顶部 `CHOSEN = {key: [页号...]}`，然后按顺序跑：

   ```powershell
   & $py -X utf8 "$sk\mk_figs.py"
   & $py -X utf8 "$sk\map_figs.py"    # 必须在 mk_figs 之后
   ```

5. **字体子集**（改了 outline/模板后跑一次）：

   ```powershell
   & $py -X utf8 "$sk\make_font.py"   # 读 FONT_SRC（默认 app_font.ttf）；输出 app_font_subset.b64 / app_font_sym.b64
   ```

6. **构建**：

   ```powershell
   & $py -X utf8 "$sk\build_toc.py"
   & $py -X utf8 "$sk\build_mindmap.py"
   ```

7. **验收**（全部 exit 0 才交付）：

   ```powershell
   & $node "$sk\check_toc.js"
   & $node "$sk\check_overflow.js"
   & $node "$sk\check_figs.cjs"
   & $node "$sk\check_interact.cjs"
   ```

8. **交付**：`present` 两个 HTML。

---

## 四、配置速查

### 环境变量

| 变量 | 默认 | 读取方 | 含义 |
|---|---|---|---|
| `COURSE_ROOT` | `D:\inner class\_shuzi` | 全部脚本 | 工作目录 |
| `COURSE_OUT` | `D:\学习资料\数字电路与逻辑设计` | build_* / check_* | 产物目录 |
| `COURSE_NAME` | `数字电路与逻辑设计` | build_* / check_* | 课程名（标题/品牌/根节点/导出名/文件名前缀） |
| `COURSE_PDF_DIR` | `D:\学习资料\数字电路与逻辑设计\课件` | extract.py / mk_figs.py | 课件 PDF 目录 |
| `COURSE_PDFS` | 空 → 内置 7 份数字电路课件 | extract.py | `key=file.pdf;key2=file2.pdf` 显式清单 |
| `FONT_SRC` | `D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf` | make_font.py | 主字体 TTF（符号回退固定 `C:\Windows\Fonts\seguisym.ttf`） |

### 数据字段（outline_<key>.json → 注入 HTML 的 DATA）

| 字段 | 位置 | 作用 |
|---|---|---|
| `chapter` / `lecture` / `source` | 根 | 章名 / 讲义标题 / 原 PDF 文件名 |
| `summary` | 根、topic | 本章/本节讲了什么（根级用于章头或讲头摘要） |
| `title` | 节点 | 节点标题（≤30 字，不带页号） |
| `page` | 节点 | PDF 物理页码（渲染成 `P12 ↗` 链接，`#page=12`） |
| `points` | 节点 | 要点数组，每条一句完整的话 |
| `placeholder` | topic | 提纲项、正文未展开 → 虚线 + 徽标 |
| `children` | 节点 | 层级子节点（最多再嵌一层） |
| `CHAPTERS` | 两个 build 脚本顶部 | 决定章的骨架和顺序；两处保持一致 |
| `CHAPTER_COLORS` | `assets\mindmap.js` 顶部 | 章分支 5 色（不够循环） |
| `DATA.stats` | 注入产物 | `{lectures, topics, nodes, points}`，根节点副标题与统计块用它 |

---

## 五、常见问题

- **打开页面没样式/没数据**：打开的是模板而不是生成物。模板里的 `/*__DATA__*/`、`/*__FONT__*/`、`/*__FONT2__*/` 需要构建脚本注入；`app_font_*.b64` 要先由 `make_font.py` 生成。
- **报找不到 app_font 文件**：先跑 `make_font.py`（它按 `COURSE_ROOT` 读写）。
- **改模板不生效**：改 `assets\` 或 outline 后重跑 `build_toc.py`/`build_mindmap.py`；别手改产物 HTML。
- **点页码/插图打不开 PDF**：PDF 得在 HTML 同目录的 `课件\` 文件夹里；文件名带空格/括号脚本已 `encodeURI` 转义。
- **图和主题对不上**：`mk_figs.py` 会重置 `figures.json`（丢掉 `topic`），必须接着跑 `map_figs.py`。
- **搜不到预期的词**：搜索是「空格分词逐词 AND」，匹配标题 + 摘要 + 要点 + 章讲名；导图搜索用课件里的原词试试（如 `状态图`）。
- **导图一打开太宽/太密**：默认只显示章；点「全部展开」后可点「到主题」收起叶层，点「适应」铺满屏幕。
- **页面还写着「数字电路与逻辑设计」**：模板里写死的课程名由 `COURSE_NAME` 替换，检查该环境变量是否设置；hero/页脚里关于「共 N 份课件」的说明文字在模板里，换课要手改。
- **中文乱码**：脚本已强制 UTF-8 输出；PowerShell 里用 `Get-Content -Encoding UTF8` 看文件。

---

## 六、设计约定（改之前先读）

- 单文件 HTML、零外链、离线可用；交互脚本内联。
- 数据与模板分离：`outline_<key>.json` 是唯一事实源；构建产物可随时重建。
- 视觉沿用 Swiss 风格：`--paper:#fafaf8`、`--ink:#0a0a0a`、强调蓝 `--accent:#002FA7`、等宽数字。
- 字体内嵌子集（`AppFont` + `AppFontSym`）而不是 CDN，保证离线。
- 尊重教材原章号（缺章不重排）；缺内容用 `placeholder` 显式标注，不假装完整。
- 线性数学记号由 `mathkit.js` 排版；不要把 LaTeX 写进数据。
