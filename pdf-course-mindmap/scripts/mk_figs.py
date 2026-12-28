import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pymupdf
from PIL import Image

H = os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi")
PE = os.environ.get("COURSE_PDF_DIR", r"D:\学习资料\数字电路与逻辑设计\课件")
FIGDIR = os.path.join(H, "figs")
os.makedirs(FIGDIR, exist_ok=True)

# chosen figure pages per courseware key (representative, diagram-rich slides)
CHOSEN = {
    'ch1': [8, 48, 51, 67],
    'ch2': [9, 49, 54, 72, 157, 207],
    'ch4a': [21, 50],
    'ch4b': [13, 28, 37, 61, 106],
    'ch5': [17, 43, 51, 63, 81, 86],
    'ch6a': [21, 43, 68, 100, 103],
    'ch6b': [7, 16, 19, 36, 50, 55, 83],
}

WIDTH = 860
QUALITY = 70

out = {}
for k, pages in CHOSEN.items():
    meta = json.load(open(H + rf"\text\{k}.meta.json", encoding='utf-8'))
    doc = pymupdf.open(os.path.join(PE, meta['file']))
    d = json.load(open(H + rf"\outline\outline_{k}.json", encoding='utf-8'))

    # collect all nodes with (page, title, topic_idx)
    entries = []
    for ti, t in enumerate(d['topics'], 1):
        def walk(n, depth):
            entries.append({'page': n.get('page'), 'title': n.get('title', ''), 'depth': depth, 'topic': ti})
            for c in n.get('children', []):
                walk(c, depth + 1)
        walk(t, 0)

    out[k] = []
    for p in pages:
        pg = doc[p - 1]
        z = WIDTH / pg.rect.width
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        fn = f"{k}_P{p}.jpg"
        path = os.path.join(FIGDIR, fn)
        im.save(path, "JPEG", quality=QUALITY, optimize=True)
        # caption: deepest node on this page (prefer leaf-ish title)
        cands = [e for e in entries if e['page'] == p]
        cands.sort(key=lambda e: -e['depth'])
        cap = cands[0]['title'] if cands else ''
        # find topic range containing p
        tops = [e for e in entries if e['topic'] and e['depth'] == 0]
        t_ok = any(e['page'] <= p for e in entries if e['depth'] == 0)
        out[k].append({'page': p, 'file': fn, 'caption': cap, 'bytes': os.path.getsize(path),
                       'matched_node': bool(cands)})
        print(k, 'P%-3d' % p, '%-5d' % os.path.getsize(path), 'match' if cands else 'noNode', '|', cap[:40])

json.dump(out, open(os.path.join(H, "figures.json"), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
tot = sum(x['bytes'] for k in out for x in out[k])
print('figures', sum(len(v) for v in out.values()), 'bytes', tot)

