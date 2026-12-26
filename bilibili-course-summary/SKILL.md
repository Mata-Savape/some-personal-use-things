---
name: bilibili-course-summary
description: 把 B 站课程合集（ugc_season）批量转写成「考法/题型手册 + 可交互思维导图」（两个离线单文件 HTML）。覆盖：B 站 API 拉合集清单与被验证码拦截的绕行、下载 DASH 音频、faster-whisper 本地转写（PyAV 解码 + 领域提示词）、把转写归纳成 outline JSON、字体子集化内嵌、离线行内数学排版（mathkit.js：分数/上下标/根号/积分上下限）、无头 Chrome 几何验收脚本、以及一批已踩过的坑。当用户说「把 B 站这套课做成考法题型手册」「视频转成知识点思维导图」「总结这个 UP 主的合集」「把网课做成可搜索的 HTML 手册」「B 站视频转文字再归纳成脑图」时使用。
---

# B 站课程合集 → 考法/题型手册 + 思维导图（双单文件 HTML）

> 已在「高等数学（上）28 讲」（BV1TptPeQEsW，UP 一高数）完整跑通一次：28 集 → 28 份 outline JSON（201 题型 / 262 例题 / 1882 要点）→ 两个离线单文件 HTML（手册 ~0.96MB、导图 ~0.61MB）。
> 参考产物：`D:\inner class\高等数学上-考法题型手册.html`、`D:\inner class\高等数学上-考法题型思维导图.html`；工作目录 `D:\inner class\_gaoshu\`；详细经验规范见本技能 `references\数学排版与显示规范.md`。
> **总原则：先可验证地拿到数据（API→音频→转写），再把转写结构化（outline JSON），最后让模板吃数据；每一步都用脚本验收，不要靠肉眼看图。**

---

## 一、先看是否适用

| 用户请求 | 用哪套 |
|---|---|
| 「总结这套 B 站网课 / 做成考法题型手册」 | `assets\toc_template.html` + `scripts\build_toc.py`（手册页：章节导航 + 可按讲折叠的题型卡 + 要点列表 + 搜索 + 跳 B 站时间点） |
| 「做成思维导图 / 脑图」 | `assets\mindmap_template.html` + `assets\mindmap.js` + `scripts\build_mindmap.py` |
| 两个都要 | 两套共用同一份 `outline_lecNN.json`，先后构建两个 HTML |
| 只要转写文字（不要手册） | 只做第 2–4 步，产物是 `out\lecNN.txt` / `.json` |

不适用：没有固定合集的散视频（可仍用 API 取单个视频，但「第几讲」排序需手动）；PDF 课件（用 `pdf-course-mindmap`）；只要 Word/PPT（office 技能）。

---

## 二、固定流水线（照顺序做，别跳）

### 1. 拿到合集清单（B 站 web 页会被验证码拦，别硬抓 HTML）

```powershell
$h = @{ "User-Agent" = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"; "Referer" = "https://www.bilibili.com/" }
$r = Invoke-RestMethod -Uri "https://api.bilibili.com/x/web-interface/view?bvid=<BV号>" -Headers $h
$r.code; $r.data.title; $r.data.owner.name; $r.data.videos; $r.data.ugc_season.title; $r.data.ugc_season.ep_count
```

- 合集（`ugc_season`）里 `sections[]` → `episodes[]`，每集有 `bvid`、`aid`、`cid`、`title`、`section`（分节名）、`duration`。
- 写成 `_gaoshu\collection.json`：`{"season": "...", "episodes": [{"bvid","aid","cid","title","section","duration"}]}`；后续所有脚本按 `episodes` 顺序编号 `lec01..lecNN`。
- `web_fetch`/抓 `www.bilibili.com/video/...` 页面常被验证码挡，**直接用 API**；`api.bilibili.com` 无需 cookie（本次 28 集全部 code=0）。

### 2. 下载音频（DASH）

- 接口：`https://api.bilibili.com/x/player/playurl?avid=<aid>&cid=<cid>&qn=16&fnval=16&fourk=1` → `data.dash.audio[]`，取 `bandwidth` 最大的那个的 `baseUrl` 直接下（需同款 UA + Referer）。
- 脚本：`scripts\dl_audio.py`（读 collection.json、已存在且 >100KB 跳过、每集 sleep 1.5s）；输出 `audio\lecNN.m4s`（约 50MB/集，28 集约 1.5GB）。
- 也可先试官方字幕接口（`x/player/v2` 的 `subtitle.subtitles`），本次没有可用字幕，走本地转写。

### 3. 本地转写（faster-whisper large-v3，GPU）

- 模型：`scripts\dl_model.py`（ModelScope 仓库 `pengzhendong/faster-whisper-large-v3`）与 `scripts\dl_model_turbo.py`（`...-turbo`）。模型放 `_gaoshu\models\`。
- 转写：`scripts\transcribe.py [起始集] [结束集]`，关键点（都已写在脚本里）：
  - **PyAV 自己解码** 16k 单声道 float32（`decode_audio_16k`），绕开 faster-whisper 自带的 `metadata_errors` 兼容问题；必须把 `site-packages\nvidia\*\bin|lib` 加进 `os.add_dll_directory` 和 `PATH`，否则 ctranslate2 找不到 cublas/cudnn DLL。
  - `WhisperModel(MODEL_DIR, device="cuda", compute_type="int8_float16")`；`transcribe(..., language="zh", beam_size=5, vad_filter=True, condition_on_previous_text=False, initial_prompt=领域提示词, vad_parameters=dict(min_silence_duration_ms=500))`。
  - **领域提示词**（把课程名、章节术语塞进 `initial_prompt`）对数学术语准确度提升明显，换课程时先改它。
  - 输出：`out\lecNN.json`（`segments[{t0,t1,text}]`）与 `out\lecNN.txt`（按分钟分段的 `[MM:00]` 行文本，给后续归纳用）。
  - 每集约 5–20 分钟（视 GPU）；可分段跑（`transcribe.py 1 10`），已有输出会跳过。
- GPU 环境检查：`nvidia-smi`；本次是 RTX 5060 Laptop 8GB。

### 4. 归纳成 outline JSON（最花时间的一步，可并行）

规范见 `assets\SPEC.md`（本次任务的原始规范，直接复用，改课程时改字段说明即可）。每集一个 `outline\outline_lecNN.json`：

```json
{"chapter":"极限","lecture":"03 数列极限万能模板","bvid":"...","duration":"29:30",
 "topics":[{"title":"用 ε-N 定义证明数列极限（万能模板）","time":"23:30",
   "points":["识别：……","第一步：……","第二步：……","易错：……"],
   "children":[{"title":"例：证明 lim (n+(−1)^n)/n = 1","time":"17:30","points":["……"],"children":[]}]}]}
```

- **每个 topic = 一种考法/题型**（不是知识点罗列）；一讲通常 3–8 个 topic；只有概念讲解的讲次也归纳成「方法/误区」。
- `points` 必须含「识别：」+ 分步骤（第一步/第二步…）+ 可选「易错：」；每节点 1–6 条，别写空话。
- `children` = 视频里真实讲到的例题（`title` 以 `例：`/`例1：` 开头，2–5 条解答要点）；转写谐音/错字可按数学常识修正，**不要编造视频没讲的例题**。
- `time` 用 `MM:SS`，按 `[MM:00]` 标记或 `lecNN.json` 的 `t0` 取；不要为空（手册页会渲染成 `▶ 23:30` 跳 B 站 `?t=秒`）。
- 行内数学记号直接写线性文本：`a/b`、`x^2`、`x_0`、`√(x+1)`、`∫_0^1 f(x) dx`、`[F(x)]_a^b`；**不要写 LaTeX `$...$` / `\frac`**（`mathkit.js` 解析，见第七节）。
- 人工校验：写完用 python `json.load` 一遍，统计 topics/例题数；字段缺失或 time 为空要修。

**并行分发**：每集一个子代理，提示词只给「读 `_gaoshu\SPEC.md`，读你的 `out\lecNN.txt`（+ `out\lecNN.json` 核对时间），产出 `outline\outline_lecNN.json`，json.load 校验并报 topics/例题数」。同时活跃子代理上限 8（超了会报 `subagent limit reached (active child limit: 8)`），所以分批派发（如 28 集分 4 批，每批 7 个），别一次全发。子代理只写自己的 JSON 文件，互不冲突。

### 5. 改构建配置 + 字体子集化

- `build_toc.py` 与 `build_mindmap.py` 顶部的 `CHAPTERS`：`(id, 章号, 章标题, [lecNN...])`；章号分组按 collection.json 的 `section`（本次 8 章：极限/导数与微分/中值定理与泰勒公式/不定积分/定积分/微分方程/学习方法/刷题）。**章号沿用数据里的顺序，缺章不重编。**
- 页面标题、根节点字（`mindmap.js` 第 18/107/250/430/553 行写死了「高等数学（上）」）换课程时要改。
- 字体（可选但推荐，保证单文件离线）：`make_font.py` 把 `app_font.ttf` 子集化成 woff2 + base64；**先跑一次构建再跑 `make_font.py`**——它扫描 `outline\outline_lec*.json`、`collection.json`、两个模板、`mindmap.js`、`mathkit.js`、两个 `build_*.py` 里出现过的所有字符，再补 ASCII + 数学符号表；缺字形用 `C:\Windows\Fonts\seguisym.ttf` 切出第二回退字体 `AppFontSym`。
- 构建：`python build_toc.py` → `D:\inner class\<课名>-考法题型手册.html`；`python build_mindmap.py` → `...-思维导图.html`。脚本打印 `stats`（lectures/topics/examples/points/nodes）与 `index` 条数。

### 6. 无头验收（每次改 CSS 后必跑）

见第六节。

### 7. 交付

`present` 两个 HTML；最终回复「结果先行」：文件路径 + 结构/交互一句 + 统计数字（取自构建输出 stats）+ 说明。改动 CSS/排版时同时说明改了哪几处、验收数字。

---

## 三、两套模板现状与扩展点

### 3.1 手册页（`build_toc.py` + `toc_template.html`）

- 左侧章导航（`#sideList`，滚动 spy 高亮）+ `#browse`（章 → 讲 → 题型卡 `.topic` → 要点 `.pts li`；例题在 `details.node` 里可折叠）；`#stats` 统计块；顶部 `#q` 搜索（空格分词 AND，遍历 `INDEX`=全部题型+例题节点，结果最多 300 条，点结果跳转并 `flash`）；`/` 聚焦、`Esc` 清空；`#expandBtn` 展开/收起全部 `details`。
- 每题标题、要点都过 `MathKit.html(text, terms)`；时间链接 `timeLink()` 生成 `https://www.bilibili.com/video/<bvid>?t=<秒>`。
- 模板注入点：`/*__DATA__*/`（mathkit + JS）、`/*__FONT__*/`、`/*__FONT2__*/`。
- 视觉：Swiss 风（`--paper:#fafaf8`、`--ink:#0a0a0a`、强调蓝 `--accent:#002FA7`）。正文 `body 15.5px / line-height 1.95 / letter-spacing .055em`，`.pts li` 2.05/`.06em`；标题 19.5px/.035em。改行距字距见「数学排版与显示规范.md」3.4。
- `build_toc.py` 的 `clone()`：`stats.examples` 统计 `num` 有三段的节点（`lec.topic.child`）。

### 3.2 思维导图（`build_mindmap.py` + `mindmap_template.html` + `mindmap.js`）

- 手写 SVG：根 → 章（5 色）→ 讲 → 题型 → 例题；节点用隐藏 `#mmMeasure` 实测文字尺寸后写 `<foreignObject>`，HTML 由 `MathKit.html` 生成。
- **默认全折叠**：`mk('chapter', ..., {open:false})`，打开只看到 8 章；点节点展开；`#expandBtn` 全部展开（验收脚本跳根号前要先点它）。
- 交互：点击展开/折叠 + 右侧详情面板（要点、`▶ 时间` 跳 B 站、下级跳转）；拖拽平移、滚轮缩放；工具栏 `− / + / 适应 / 到主题 / 全部展开 / 导出 SVG`；搜索多关键词、`<mark>` 高亮、自动展开祖先、`N 条`、`/` 聚焦、`Esc` 关闭。
- 重要：`#mmMeasure` 的 `font-family/line-height/letter-spacing` 必须与 `.mm-html` 完全一致（否则节点尺寸算错→溢出）；`measure()` 的 `padL/padR/maxText` 与 `nodeSVG()` 文本 x/y 配对，改一个要同步改另一个。
- 导出 SVG：`mindmap.js` 在 clone 里插 `<style>`（数学 CSS 字符串，约 547 行）；**新增/修改任何数学 CSS 时三处同步**：`toc_template.html`、`mindmap_template.html`、`mindmap.js` 导出样式串。导出文件写死 `高等数学上-考法题型思维导图.svg`，换课程要改。
- 根标题/副标题写死位置见第 5 步。

---

## 四、环境与命令（Windows / DSH 桌面）

```powershell
$py   = 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$node = 'C:\Users\38406\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
cd 'D:\inner class\_gaoshu'

& $py dl_audio.py              # 音频 → audio\lecNN.m4s
& $py dl_model.py              # 或 dl_model_turbo.py：模型 → models\
& $py transcribe.py 1 28       # 转写 → out\lecNN.json/.txt（可分段）
& $py make_font.py             # 字体子集 → app_font_subset.b64 / app_font_sym.b64
& $py build_toc.py             # 手册
& $py build_mindmap.py         # 导图
& $node check_overflow.js      # 导图节点/foreignObject 溢出 + pageErrors
& $node check_toc.js           # 手册 1440 宽下的溢出/裁剪 + pageErrors
& $node check_rad.js           # 根号几何
& $node check_fname.js         # 函数名收紧
```

- 依赖：`playwright-core` 在 `C:/Users/38406/.dsh/profiles/desktop/node_modules`；Chrome 在 `C:/Program Files/Google/Chrome/Application/chrome.exe`；验收脚本用 `pathToFileURL` 打开中文文件名。
- 字体源：`D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf`（SDK_SC_Web Heavy，11MB）；回退 `C:\Windows\Fonts\seguisym.ttf`。
- Python 脚本开头统一 `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')`，否则 PowerShell 下中文乱码。
- 用时提示：下载 28 集约 10 分钟；转写 28 集约 2–4 小时（GPU）；归纳靠子代理并行。
- 修改前先看本技能 `references\数学排版与显示规范.md`（8 节：文件地图/字体/行内记号/CSS/mathkit 代码/导图特殊处理/验收脚本/避坑清单）。

---

## 五、数据与模板分离

- `outline\outline_lecNN.json` + `collection.json` 是唯一事实源；HTML 内嵌的 `const DATA = {...}` 由构建脚本注入，**不要手改生成物**，改 JSON/模板后重建。
- 构建脚本自动统计（本次基线）：手册 `{'lectures': 28, 'topics': 201, 'examples': 262, 'points': 1882}`、index 463；导图 `nodes 463`。回复里报数字前看构建输出。
- 中间产物（`_sess_*.jsonl`、`audio/`、`models/` 之外）可清理，但 `outline/`、`collection.json`、`out/lecNN.txt`、脚本、模板、字体 b64 是工作链，别删。

---

## 六、验收清单（交付前逐项打勾）

- [ ] 构建输出 `stats` 与实际一致（讲数 = collection episodes 数；topics/examples/points 合理）
- [ ] `check_overflow.js`：`foOverflow 0 / svgOverflow 0 / rectOverflow 0 / pageErrors []`（基线 nodes 500 / fo 270）
- [ ] `check_toc.js`：`scrollWide 0 / clipped 0 / pageErrors []`，`docScrollW == docClientW`（基线 topics 201）
- [ ] `check_rad.js`：根号 `problems 0`（基线上 283 个根号：手册+导图）
- [ ] `check_fname.js`：`problems 0`（基线 1775+207 个 `.fname`）
- [ ] 搜索：手册输入关键词命中数正确、点结果能跳并展开；导图搜索高亮、自动展开祖先
- [ ] 导图「全部展开 / 到主题」来回切节点数回到初始；导出 SVG 能打开且分数/根号样式在
- [ ] 页内写死的标题/统计/说明文字与数据一致（换课程时尤其检查根标题、导出文件名）
- [ ] 抽查 3 个 `?t=` 链接能打开对应 B 站时间点
- [ ] 1280/1440 宽截图目视正常（`read_image`；modlens 不可用就用几何脚本）

---

## 七、坑位速查（踩过一次就别踩第二次）

| 现象 | 原因 | 处理 |
|---|---|---|
| 抓 B 站页面 412/验证码 | web 页需要 cookie/风控 | 用 `api.bilibili.com/x/web-interface/view` 等 API，带 UA + Referer |
| 转写 DLL 缺失 / ctranslate2 报 cublas | pip 装的 nvidia 库不在 DLL 搜索路径 | `transcribe.py` 里 `os.add_dll_directory` + 改 PATH；PyAV 手动解码 16k 单声道 |
| 识别错字多（数学术语） | 无领域提示 | `initial_prompt` 写课程术语；谐音错字可按数学常识修正 |
| 子代理报 `active child limit: 8` | 同时活跃上限 8 | 分批派发（≤8 并发），完成后发下一批 |
| 中文乱码 | PowerShell/Python 默认编码 | 脚本开头 `TextIOWrapper(..., encoding='utf-8')`，读写显式 `utf-8` |
| 模板改了没生效 | 改的是生成物 HTML / 忘了重建 | 改 `outline`/模板后重跑 `build_*.py`；生成物可随时重建 |
| 字体豆腐块 | 主字体缺 `− ⇒ ∀ ∫` 等 | 必须建第二回退 `AppFontSym`（`make_font.py` 已做）；字符集要扫模板/脚本/JS 里的 UI 文案 |
| 分数/根号线太细或变回 1px | Chrome `border-width` 按 `round()` 取整（1.8px→1px） | 写整数 `2px`/`3px`；根号 `padding-top` 的 px 扣减同步改（见规范文档） |
| 根号横线没盖住被开方数 / √ 尖端接不上 | 根号 CSS / `--k` 档位 | 看规范 3.3；根号分档由 `renderHTML` 递归 `depth` 决定（含分数→taller，含上下标→tall） |
| `√3a` 横线盖到 a | 数字分支吞了后续因子 | 数字只取 `^\d+(\.\d+)?`（`mathkit.js` 已处理） |
| 中文里的 `/` 被转成分数 | 把说明文字当算式 | `atomsHaveCJK` 否决：分子/分母含 CJK 不转；写内容时避免纯中文进分子分母 |
| `|a/b|` 被 `|` 截断 | 绝对值未成组 | `|...|` 先配对成 group 再解析内部（`mathkit.js` 已做） |
| `f'/Δx` 分母只剩 `Δ` | 希腊字母被当边界 | `isGreek` 把 0x0370–0x03FF 与 `∂` 当标识符字母（已做） |
| 函数名 `s i n` 被字距拉开 | 页面 letter-spacing 大 | `.fname{letter-spacing:0;white-space:nowrap}`；渲染顺序：转义→`<mark>`→包 `.fname`（已做） |
| 根号里的上标被吃 | `convertSup` 不透传 `rad` | 已修，见规范 4.2 |
| 导图节点溢出/重叠 | `#mmMeasure` 与 `.mm-html` 样式不同步；或 `measure()`/`nodeSVG()` 坐标没配对 | 两处样式完全一致；改测量同步改坐标；跑 `check_overflow.js` |
| 搜索只命中连续短语 | 题目里是分词 | 空格分词逐词 AND，索引拼 `num`、`points` |
| 根号检查在导图上漏检 | 导图默认全折叠 | 脚本先点 `#expandBtn` 再量 |

---

## 八、本技能文件位置（`C:\Users\38406\.dsh\skills\bilibili-course-summary\`）

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 本文件（执行规则、坑位、验收清单） |
| `README.md` | 给使用者/维护者的说明（做什么、目录、换课程怎么用、字段速查、FAQ） |
| `assets\SPEC.md` | outline JSON 规范（一集一文件、字段、归纳要求） |
| `assets\mathkit.js` | 离线数学排版引擎（线性记号 → 分数/上下标/根号/积分上下限/函数名收紧） |
| `assets\toc_template.html` / `assets\mindmap_template.html` | 手册页 / 导图页模板（注入点 `/*__DATA__*/`、`/*__FONT__*/`、`/*__FONT2__*/`） |
| `assets\mindmap.js` | 导图布局 + 交互 + 导出 SVG（导出内联样式在这个文件里，与模板 CSS 三处同步） |
| `scripts\dl_audio.py` | B 站合集音频下载（DASH，取最大带宽） |
| `scripts\dl_model.py` / `scripts\dl_model_turbo.py` | 从 ModelScope 下载 faster-whisper large-v3 / turbo |
| `scripts\transcribe.py` | PyAV 解码 + faster-whisper 转写（GPU，领域提示词，分分钟输出） |
| `scripts\make_font.py` | 字体子集化 + base64 + 第二回退字体 |
| `scripts\build_toc.py` / `scripts\build_mindmap.py` | 构建两个单文件 HTML（顶部 `CHAPTERS` 是唯一要改的配置） |
| `scripts\check_overflow.js` / `check_toc.js` / `check_rad.js` / `check_fname.js` | 无头验收（溢出 / 宽屏裁剪 / 根号几何 / 函数名） |
| `references\数学排版与显示规范.md` | 数学排版经验规范（8 节：字体、行内记号、CSS、mathkit 代码、导图特殊处理、验收脚本、避坑清单） |
| `scripts\check_*.js` 里的路径 | 默认指向 `D:/inner class/` 的产物；换项目时改 `PAGES` / 文件路径 |

原始工作副本（不随技能复制，若还在）：`D:\inner class\_gaoshu\`（`outline\`、`out\`、`collection.json`、`dl_*.py`、`transcribe.py`、`make_font.py`、`build_*.py`、`check_*.js`、`mathkit.js`、`mindmap.js`、模板）；经验规范 `D:\inner class\数学排版与显示规范.md`。
