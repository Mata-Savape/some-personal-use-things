"""Subset app_font.ttf down to the characters used by the 数字电路 pages (5 章手册 + 思维导图)."""
import base64
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from fontTools import subset
from fontTools.ttLib import TTFont

import os
HERE = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi"))
ASSETS = Path(__file__).resolve().parent.parent / "assets"
SRC = Path(os.environ.get("FONT_SRC", r"D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf"))
SYM_SRC = Path(r"C:\Windows\Fonts\seguisym.ttf")
OUT = HERE / "app_font_subset.woff2"
OUT_SYM = HERE / "app_font_sym.woff2"


def collect_chars():
    chars = set()
    files = []
    files += sorted((HERE / "outline").glob("outline_*.json"))
    files += [ASSETS / "toc_template.html", ASSETS / "mindmap_template.html",
              ASSETS / "mindmap.js", ASSETS / "mathkit.js",
              Path(__file__).parent / "build_toc.py", Path(__file__).parent / "build_mindmap.py"]
    for f in files:
        if f.exists():
            chars |= set(f.read_text(encoding="utf-8"))
    chars |= set("".join(chr(c) for c in range(32, 127)))
    chars |= set("，。；：、（）【】《》〈〉“”‘’—…·×÷±≤≥≠≈→←⎯→∞∑∏∫∂ΔεδφαβγθλμνπστχωψΩ√°′″²³¹▍▶◀■□●○•–⋯")
    chars |= set("∛∜⁗‴▢⇏⇔↔∀∃∉⊂⊆⊃⊇⋃⋂∪∩∈∅※∵∴⊥∥∠△▲▼◆◇★☆①②③④⑤⑥⑦⑧⑨⑩⊕⊙")
    return chars


def subset_font(src, out, cps):
    font = TTFont(str(src))
    cmap = font.getBestCmap()
    keep = sorted(c for c in cps if c in cmap)
    opt = subset.Options()
    opt.flavor = "woff2"
    opt.desubroutinize = True
    opt.layout_features = ["*"]
    opt.name_IDs = ["*"]
    opt.notdef_outline = True
    opt.recalc_bounds = True
    opt.drop_tables += ["DSIG"]
    sub = subset.Subsetter(options=opt)
    sub.populate(unicodes=keep)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(str(out))
    return keep


def main():
    chars = collect_chars()
    font = TTFont(str(SRC))
    cmap = font.getBestCmap()
    in_main = sorted(ord(c) for c in chars if ord(c) in cmap)
    missing = sorted(ord(c) for c in chars if ord(c) >= 32 and ord(c) not in cmap)

    subset_font(SRC, OUT, in_main)
    data = OUT.read_bytes()
    (HERE / "app_font_subset.b64").write_text(base64.b64encode(data).decode("ascii"), encoding="ascii")
    print("main subset glyphs", len(in_main), "bytes", len(data))

    sym_keep = subset_font(SYM_SRC, OUT_SYM, missing)
    sym_data = OUT_SYM.read_bytes()
    (HERE / "app_font_sym.b64").write_text(base64.b64encode(sym_data).decode("ascii"), encoding="ascii")
    sym_map = TTFont(str(SYM_SRC)).getBestCmap()
    still = [c for c in missing if c not in sym_map]
    print("sym subset glyphs", len(sym_keep), "bytes", len(sym_data),
          "codepoints", "".join(chr(c) for c in sym_keep))
    print("still missing everywhere:", "".join(chr(c) for c in still))


if __name__ == "__main__":
    main()
