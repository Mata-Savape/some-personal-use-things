"""清洗抽取出的逐页文本：合并空行、去掉母版占位符/日期/孤立页码，写 <key>.clean.txt（页标记改为 ===== P<N> =====）。

读 text/ 下所有 <key>.txt（不写死 key 列表）；COURSE_ROOT 默认 D:\\inner class\\_shuzi。
"""
import re, io, sys, os, glob
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

D = os.path.join(os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi"), "text")
for path in sorted(glob.glob(os.path.join(D, "*.txt"))):
    if path.endswith(".clean.txt"):
        continue
    k = os.path.basename(path)[:-4]
    raw = open(path, encoding="utf-8").read()
    pages = re.split(r"\n===== PAGE (\d+) =====\n", raw)
    out = []
    i = 1
    stats = {"drop": 0}
    while i < len(pages) - 1:
        pno = int(pages[i]); body = pages[i + 1]; i += 2
        lines = [l.strip() for l in body.split("\n")]
        keep = []
        for l in lines:
            if not l:
                continue
            if l in ("单击此处编辑母版标题样式", "单击此处编辑母版文本样式", "第二级"):
                stats["drop"] += 1; continue
            if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", l):
                stats["drop"] += 1; continue
            if re.fullmatch(r"\d{1,3}", l):
                stats["drop"] += 1; continue
            keep.append(l)
        out.append("===== P%d =====\n" % pno + "\n".join(keep))
    txt = "\n".join(out)
    open(os.path.join(D, k + ".clean.txt"), "w", encoding="utf-8").write(txt)
    print(k, len(txt), "chars  dropped", stats["drop"])
