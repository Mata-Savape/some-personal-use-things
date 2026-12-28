"""从课件 PDF 抽取逐页文本，写 text/<key>.txt 与 text/<key>.meta.json（供 clean.py 与 build_*.py 用）。

默认是数字电路那 7 份课件（放在 ~/Downloads）。换课程改下面两行环境变量：
  COURSE_PDF_DIR  课件 PDF 所在目录（默认 ~/Downloads）
  COURSE_ROOT     工作目录（默认 D:\\inner class\\_shuzi）
  COURSE_PDFS     "key=文件名.pdf;key2=文件名2.pdf" 显式指定（优先于 FILES/KEYS）
"""
import sys, io, os, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

src = os.environ.get("COURSE_PDF_DIR") or os.path.join(os.path.expanduser("~"), "Downloads")
out = os.path.join(os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi"), "text")
os.makedirs(out, exist_ok=True)

spec = os.environ.get("COURSE_PDFS")
if spec:
    pairs = [p.split("=", 1) for p in spec.split(";") if p.strip()]
    keys = [k.strip() for k, _ in pairs]
    files = [f.strip() for _, f in pairs]
else:
    # 默认：数字电路与逻辑设计的 7 份课件
    keys = ["ch1", "ch2", "ch4a", "ch4b", "ch5", "ch6a", "ch6b"]
    files = [
        "第1章  数字电路基础 (1).pdf", "第2章  逻辑代数基础 (1).pdf",
        "第4章 组合逻辑电路1 (1).pdf", "第4章 组合逻辑电路2 (1).pdf",
        "第5章  触发器 (1).pdf", "第6章 时序逻辑电路1.pdf",
        "第6章 时序逻辑电路2.pdf",
    ]

import pymupdf
for k, f in zip(keys, files):
    p = os.path.join(src, f)
    doc = pymupdf.open(p)
    buf = []
    meta = {"key": k, "file": f, "pages": len(doc)}
    for i, pg in enumerate(doc, 1):
        t = pg.get_text("text")
        buf.append("\n===== PAGE %d =====\n" % i + t)
    open(os.path.join(out, k + ".txt"), "w", encoding="utf-8").write("".join(buf))
    json.dump(meta, open(os.path.join(out, k + ".meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(k, len(doc), "pages", os.path.getsize(os.path.join(out, k + ".txt")))
