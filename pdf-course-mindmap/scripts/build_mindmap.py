"""Build the single-file HTML 知识点思维导图（SVG + foreignObject + mathkit）.

可配置（环境变量，与 build_toc.py 相同）：
  COURSE_ROOT 工作目录 (默认 D:\\inner class\\_shuzi)
  COURSE_OUT  输出目录 (默认 D:\\学习资料\\数字电路与逻辑设计)
  COURSE_NAME 课程名   (默认 数字电路与逻辑设计)
"""
import json, io, sys, os
from pathlib import Path
from urllib.parse import quote

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

HERE = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi"))
OUTDIR = Path(os.environ.get("COURSE_OUT", r"D:\学习资料\数字电路与逻辑设计"))
NAME = os.environ.get("COURSE_NAME", "数字电路与逻辑设计")
OUT = OUTDIR / f"{NAME}-思维导图.html"
ASSETS = Path(__file__).resolve().parent.parent / "assets"

CHAPTERS = [
    ("ch1", 1, "数字电路基础", ["ch1"]),
    ("ch2", 2, "逻辑代数基础", ["ch2"]),
    ("ch4", 4, "组合逻辑电路", ["ch4a", "ch4b"]),
    ("ch5", 5, "触发器", ["ch5"]),
    ("ch6", 6, "时序逻辑电路", ["ch6a", "ch6b"]),
]

META = {p.stem.replace(".meta", ""): json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((HERE / "text").glob("*.meta.json"))}


def conv(node, num):
    kids = [conv(c, f"{num}.{i}") for i, c in enumerate(node.get("children", []), 1)]
    return {
        "num": num,
        "title": node.get("title", ""),
        "page": node.get("page", None),
        "points": [str(p) for p in node.get("points", [])],
        "summary": node.get("summary", "") or "",
        "placeholder": bool(node.get("placeholder", False)),
        "children": kids,
    }


chapters = []
stats = {"lectures": 0, "topics": 0, "nodes": 0, "points": 0}
seq = 0
for cid, cnum, ctitle, keys in CHAPTERS:
    lec_out = []
    for key in keys:
        d = json.loads((HERE / "outline" / f"outline_{key}.json").read_text(encoding="utf-8"))
        meta = META.get(key, {})
        seq += 1
        stats["lectures"] += 1
        topics = []
        for ti, t in enumerate(d.get("topics", []), 1):
            nt = conv(t, f"{seq}.{ti}")
            stats["topics"] += 1
            topics.append(nt)
        pdf = "课件/" + quote(meta.get("file", ""))
        lec_out.append({
            "id": key, "num": seq, "tag": f"第 {seq:02d} 讲",
            "title": d.get("lecture", key), "pdf": pdf,
            "duration": f"{meta.get('pages', 0)} 页",
            "summary": d.get("summary", ""),
            "topics": topics,
        })
    chapters.append({"id": cid, "num": cnum, "title": ctitle, "lectures": lec_out})


def count(nodes):
    for n in nodes:
        stats["nodes"] += 1
        stats["points"] += len(n["points"])
        count(n["children"])


for ch in chapters:
    for l in ch["lectures"]:
        count(l["topics"])

data = {"chapters": chapters, "stats": stats}
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
js = (ASSETS / "mindmap.js").read_text(encoding="utf-8")
mathkit = (ASSETS / "mathkit.js").read_text(encoding="utf-8")
script = mathkit + "\nconst DATA = " + payload + ";\n" + js
# 模板/js 里写死的是数字电路（默认课程）；换课程时用 COURSE_NAME 统一替换标题/根节点/导出文件名
script = script.replace("数字电路与逻辑设计", NAME)
FONT_B64 = (HERE / "app_font_subset.b64").read_text(encoding="ascii")
FONT2_B64 = (HERE / "app_font_sym.b64").read_text(encoding="ascii")
html = (ASSETS / "mindmap_template.html").read_text(encoding="utf-8").replace("/*__DATA__*/", script)
html = html.replace("数字电路与逻辑设计", NAME)
html = html.replace("/*__FONT__*/", FONT_B64).replace("/*__FONT2__*/", FONT2_B64)
OUTDIR.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print("written", OUT, len(html), stats)
