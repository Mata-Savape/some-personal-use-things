import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
H = os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi")
figs = json.load(open(H + r"\figures.json", encoding='utf-8'))
out = {}
for k, lst in figs.items():
    d = json.load(open(H + rf"\outline\outline_{k}.json", encoding='utf-8'))
    topics = d['topics']
    page2topic = {}
    ranges = []
    for ti, t in enumerate(topics, 1):
        ps = []
        def walk(ns):
            for n in ns:
                if n.get('page'):
                    ps.append(n['page'])
                    page2topic[n['page']] = ti
                walk(n.get('children', []))
        walk([t])
        ranges.append((ti, min(ps), max(ps)))
    rows = []
    for f in lst:
        p = f['page']
        ti = page2topic.get(p)
        if not ti:
            for (tix, lo, hi) in ranges:
                if lo <= p <= hi:
                    ti = tix; break
        if not ti:
            ti = min(ranges, key=lambda r: min(abs(p - r[1]), abs(p - r[2])))[0]
        rows.append({'page': p, 'caption': f['caption'], 'file': f['file'], 'topic': ti})
    out[k] = rows
json.dump(out, open(H + r"\figures.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: [(r['page'], 'T%d' % r['topic']) for r in v] for k, v in out.items()}, ensure_ascii=False))
