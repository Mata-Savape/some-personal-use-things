"""Subset the user's app_font.ttf down to the characters actually used by the two pages.

The full font is 11 MB; a woff2 subset of the ~1200 characters these pages use is ~160 KB,
small enough to inline as a base64 data URI so the single-file HTML stays offline-capable.

app_font.ttf (SDK_SC_Web Heavy) has no glyphs for a handful of math symbols the content uses
(− ⇒ ⇔ ∀ ∃ ∉ ⊂ ↪ ∛ ∂ ▶ …).  Those are pulled from Segoe UI Symbol into a second, tiny
fallback face (AppFontSym) so nothing renders as a tofu box.
"""
import base64
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from fontTools import subset
from fontTools.ttLib import TTFont

import os
HERE = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_gaoshu"))
SRC = Path(r"D:\chores\SimpleTodo\app\src\main\res\font\app_font.ttf")
SYM_SRC = Path(r"C:\Windows\Fonts\seguisym.ttf")
OUT = HERE / "app_font_subset.woff2"
OUT_SYM = HERE / "app_font_sym.woff2"


def collect_chars():
    chars = set()
    files = []
    files += sorted((HERE / "outline").glob("outline_lec*.json"))
    files += [HERE / "collection.json", HERE / "toc_template.html", HERE / "mindmap_template.html",
              HERE / "mindmap.js", HERE / "mathkit.js",
              # the build scripts embed the UI labels (统计项、按钮、空结果提示…) in JS strings
              HERE / "build_toc.py", HERE / "build_mindmap.py"]
    for f in files:
        if f.exists():
            chars |= set(f.read_text(encoding="utf-8"))
    # glyphs produced at runtime by mathkit / UI labels (arrows, marks, symbols)
    chars |= set("".join(chr(c) for c in range(32, 127)))
    chars |= set("，。；：、（）【】《》〈〉“”‘’—…·×÷±≤≥≠≈→←⎯→∞∑∏∫∂ΔεδφαβγθλμνπστχωψΩ√°′″²³¹▍▶◀■□●○•–⋯")
    chars |= set("∛∜⁗‴▢⇏⇔↔∀∃∉⊂⊆⊃⊇⋃⋂∪∩∈∅※∵∴⊥∥∠△▲▼◆◇★☆①②③④⑤⑥⑦⑧⑨⑩")
    return chars


def subset_font(src, out, cps, keep_all_cmap=False):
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

    # second fallback face for the symbols AppFont lacks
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
