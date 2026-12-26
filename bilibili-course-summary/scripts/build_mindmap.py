"""Build the single-file HTML 考法题型思维导图 for the 高等数学（上）28 讲 course."""
import json, io, sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import os
ROOT = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu")).parent
HERE = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu"))
OUT = Path(os.environ.get("COURSE_OUT", str(ROOT / "高等数学上-考法题型思维导图.html")))

CHAPTERS = [
    ("jixian", 1, "极限", ["lec01", "lec02", "lec03", "lec04", "lec05", "lec06", "lec07", "lec08"]),
    ("daoshu", 2, "导数与微分", ["lec09", "lec10"]),
    ("zhongzhi", 3, "中值定理与泰勒公式", ["lec11", "lec12", "lec13"]),
    ("boding", 4, "不定积分", ["lec14", "lec15", "lec16"]),
    ("dingjifen", 5, "定积分", ["lec17", "lec18", "lec19", "lec20", "lec21"]),
    ("weifen", 6, "微分方程", ["lec22", "lec23", "lec24"]),
    ("fangfa", 7, "学习方法", ["lec25", "lec26"]),
    ("shuati", 8, "刷题", ["lec27", "lec28"]),
]

COLL = json.loads((HERE / "collection.json").read_text(encoding="utf-8"))
BV = {f"lec{i:02d}": ep["bvid"] for i, ep in enumerate(COLL["episodes"], 1)}


def to_sec(t):
    if not t:
        return 0
    s = 0
    for p in str(t).split(":"):
        s = s * 60 + int(p)
    return s


def conv(node, num, bvid):
    t = str(node.get("time", "") or "")
    ch = [conv(c, f"{num}.{i}", bvid) for i, c in enumerate(node.get("children", []), 1)]
    return {
        "num": num,
        "title": node.get("title", ""),
        "time": t,
        "sec": to_sec(t),
        "points": [str(p) for p in node.get("points", [])],
        "placeholder": node.get("placeholder", False),
        "children": ch,
    }


chapters = []
stats = {"lectures": 0, "topics": 0, "examples": 0, "nodes": 0, "points": 0}
for cid, cnum, ctitle, lecs in CHAPTERS:
    lec_out = []
    for lid in lecs:
        d = json.loads((HERE / "outline" / f"outline_{lid}.json").read_text(encoding="utf-8"))
        num_int = int(lid.replace("lec", ""))
        bvid = BV[lid]
        stats["lectures"] += 1
        topics = []
        raw_topics = sorted(d.get("topics", []), key=lambda x: to_sec(x.get("time", "")))
        for ti, t in enumerate(raw_topics, 1):
            nt = conv(t, f"{num_int}.{ti}", bvid)
            stats["topics"] += 1
            topics.append(nt)
        lec_out.append({
            "id": lid, "num": num_int, "tag": f"第 {num_int:02d} 讲",
            "title": d.get("lecture", f"{num_int:02d}"), "bvid": bvid,
            "duration": d.get("duration", ""), "topicCount": len(topics), "topics": topics,
        })
    chapters.append({"id": cid, "num": cnum, "title": ctitle, "lectures": lec_out})


def count(nodes):
    for n in nodes:
        stats["nodes"] += 1
        stats["points"] += len(n["points"])
        if n["num"].count(".") >= 2:
            stats["examples"] += 1
        count(n["children"])


for ch in chapters:
    for l in ch["lectures"]:
        count(l["topics"])

data = {"chapters": chapters, "stats": stats}
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
js = (HERE / "mindmap.js").read_text(encoding="utf-8")
mathkit = (HERE / "mathkit.js").read_text(encoding="utf-8")
script = mathkit + "\nconst DATA = " + payload + ";\n" + js
FONT_B64 = (HERE / "app_font_subset.b64").read_text(encoding="ascii")
FONT2_B64 = (HERE / "app_font_sym.b64").read_text(encoding="ascii")
html = (HERE / "mindmap_template.html").read_text(encoding="utf-8").replace("/*__DATA__*/", script)
html = html.replace("/*__FONT__*/", FONT_B64).replace("/*__FONT2__*/", FONT2_B64)
OUT.write_text(html, encoding="utf-8")
print("written", OUT, len(html), stats)
