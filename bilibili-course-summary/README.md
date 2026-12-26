# bilibili-course-summary 使用说明

> 一句话：把一个 B 站**课程合集**（ugc_season）批量变成**两个能双击打开的单文件 HTML**——「考法/题型手册」和「可交互思维导图」。
> 本说明面向使用者与维护者；执行细则、坑位、验收清单见 `SKILL.md`。

---

## 一、它能做什么

| 输入 | 输出 |
|---|---|
| 一个 B 站合集 BV 号（如 `BV1TptPeQEsW`，28 集） | `高等数学上-考法题型手册.html`：左栏章导航，右栏按讲分组的题型卡（每个题型 = 识别 + 分步骤 + 易错 + 例题），顶部多关键词搜索，每处带 `▶ 23:30` 跳 B 站时间点。 |
| 同一个合集 | `高等数学上-考法题型思维导图.html`：手写 SVG 导图（根 → 章 5 色 → 讲 → 题型 → 例题），点击展开/折叠，右侧详情面板，拖拽平移、滚轮缩放、搜索高亮、导出 SVG。 |

- 完全离线：字体（woff2 子集）与数学渲染 JS 都内嵌进单个 HTML，不需要服务器与外部链接。
- 数学记号直接写线性文本：`a/b`（真分数）、`x^2`/`x_0`（上下标）、`√(x+1)`、`∫_0^1 f(x)dx`、`[F(x)]_a^b`、`sin/cos/ln/lim`（整体收紧），不写 LaTeX。

---

## 二、目录结构

```
bilibili-course-summary\
├─ SKILL.md                       ← 模型执行规则（流水线、坑位、验收清单）
├─ README.md                      ← 本说明
├─ assets\
│   ├─ SPEC.md                    ← outline JSON 规范（一集一文件）
│   ├─ mathkit.js                 ← 离线数学排版引擎
│   ├─ toc_template.html          ← 手册页模板（注入点 /*__DATA__*/ /*__FONT__*/ /*__FONT2__*/）
│   ├─ mindmap_template.html      ← 导图页模板
│   └─ mindmap.js                 ← 导图布局 + 交互 + 导出 SVG（导出内联样式在此）
├─ references\
│   └─ 数学排版与显示规范.md       ← 数学排版经验规范（字体/记号/CSS/验收/避坑）
└─ scripts\
    ├─ dl_audio.py                ← B 站 DASH 音频下载 → audio\lecNN.m4s
    ├─ dl_model.py                ← faster-whisper large-v3（ModelScope）
    ├─ dl_model_turbo.py          ← faster-whisper large-v3-turbo
    ├─ transcribe.py              ← PyAV 解码 + faster-whisper 转写 → out\lecNN.json/.txt
    ├─ make_font.py               ← 字体子集化 + base64 + 第二回退字体
    ├─ build_toc.py               ← 构建手册 HTML
    ├─ build_mindmap.py           ← 构建导图 HTML
    ├─ check_overflow.js          ← 导图节点/foreignObject 溢出检查
    ├─ check_toc.js               ← 手册宽屏溢出/裁剪检查
    ├─ check_rad.js               ← 根号几何检查
    └─ check_fname.js             ← 函数名字距检查
```

> 同一份内容也装在 `C:\Users\38406\.dsh\skills\bilibili-course-summary\`（本会话自动识别为技能）；`D:\inner class\bilibili-course-summary\` 是可整体复制/打包的副本。

---

## 三、换一门课怎么用（最短路径）

1. **准备目录**：新建工作目录（如 `D:\inner class\_新课\`），把 `scripts\*` 与 `assets\*` 复制进去；改各脚本顶部的 `ROOT/HERE/OUT/DEST` 路径与 `PAGES` 里的产物路径。
2. **拉清单**：API `x/web-interface/view?bvid=<BV>` 取 `ugc_season.sections[].episodes[]` → 写 `collection.json`（`{"season","episodes":[{bvid,aid,cid,title,section,duration}]}`）。
3. **下载 + 转写**：`python dl_audio.py` → `python dl_model.py` → `python transcribe.py 1 N`。
4. **归纳**：按 `assets\SPEC.md` 每集写 `outline\outline_lecNN.json`（可每集派一个子代理，≤8 并发分批）。
5. **改配置**：两个 `build_*.py` 顶部的 `CHAPTERS`（章分组按 collection 的 `section`）；换课程时改页面标题与 `mindmap.js` 里写死的根标题（第 18/107/250/430/553 行）。
6. **字体 + 构建**：`python make_font.py`（先让内容定稿，再扫字符）→ `python build_toc.py`、`python build_mindmap.py`。
7. **验收**：`node check_overflow.js`、`check_toc.js`、`check_rad.js`、`check_fname.js` 全部退出码 0。

---

## 四、字段速查

| 字段 | 位置 | 作用 |
|---|---|---|
| `CHAPTERS` | `build_toc.py` / `build_mindmap.py` 顶部 | `(id, 章号, 章标题, [lecNN...])`，决定页面骨架 |
| `stats` | 构建输出 + 注入 HTML | `lectures/topics/examples/points/nodes`，统计块与根节点副标题用它 |
| `topics[].title/time/points/children` | `outline_lecNN.json` | 题型名 / 视频时间 `MM:SS` / 识别+步骤+易错 / 例题 |
| `Index`（手册） | 构建脚本生成 | 搜索索引：全部题型 + 例题节点，含 chapter/lecture/num/time/points |
| `#expandBtn` | 两页工具栏 | 手册：展开/收起全部 `details`；导图：全部展开（验收脚本先点它） |

---

## 五、常见问题

- **打开页面没数据**：确认打开的是生成的 HTML 而不是模板（模板里的 `/*__DATA__*/` 要构建脚本注入）。
- **改了样式不生效**：数学 CSS 有三处（`toc_template.html`、`mindmap_template.html`、`mindmap.js` 导出样式串），少改一处导图或导出 SVG 会走样；改完重跑构建。
- **中文乱码**：脚本已强制 UTF-8 输出；PowerShell 查看用 `-Encoding UTF8`。
- **转写报 cublas/cudnn 找不到**：`transcribe.py` 里已把 `site-packages\nvidia\*\bin|lib` 加进 DLL 目录；换 Python 环境路径后要重新确认。
- **根号横线断/没盖住**：见 `references\数学排版与显示规范.md` 3.3；换字体后 `--k` 与 `.8075` 锚点要重测。
- **线宽加了没变粗**：Chrome 把 `border-width` 取整到整数 px（1.8→1），写 `2px`/`3px`。
- **子代理报 `active child limit: 8`**：分批派发。
