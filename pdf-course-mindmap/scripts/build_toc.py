"""
Build the single-file HTML 知识点手册 (章节导航 + 知识点卡 + 要点 + 搜索 + 课件原图).
Reads outline_<key>.json + 本技能 assets/toc_template.html, injects data + renderer JS.

可配置（环境变量）：
  COURSE_ROOT  工作目录，含 outline/ text/ figs/ figures.json app_font_*.b64   (默认 D:\\inner class\\_shuzi)
  COURSE_OUT   输出目录                                                        (默认 D:\\学习资料\\数字电路与逻辑设计)
  COURSE_NAME  课程名，同时作输出文件名前缀                                    (默认 数字电路与逻辑设计)
换课程：改本文件的 CHAPTERS（章 → 课件 key 列表）并设上面三个环境变量。
"""
import json, io, sys, base64, os
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

HERE = Path(os.environ.get("COURSE_ROOT", r"D:\inner class\_shuzi"))
OUTDIR = Path(os.environ.get("COURSE_OUT", r"D:\学习资料\数字电路与逻辑设计"))
NAME = os.environ.get("COURSE_NAME", "数字电路与逻辑设计")
OUT = OUTDIR / f"{NAME}-知识点手册.html"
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
PDF_DIR = "课件"


def load(key):
    return json.loads((HERE / "outline" / f"outline_{key}.json").read_text(encoding="utf-8"))


def load_figs():
    """key -> list of {page, caption, file, topic, src(data-uri)} read from figures.json."""
    p = HERE / "figures.json"
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for key, rows in raw.items():
        out[key] = []
        for r in rows:
            fp = HERE / "figs" / r["file"]
            if not fp.exists():
                continue
            b64 = base64.b64encode(fp.read_bytes()).decode("ascii")
            out[key].append({
                "page": r["page"], "caption": r.get("caption", ""),
                "topic": r.get("topic", 0),
                "src": "data:image/jpeg;base64," + b64,
            })
    return out


FIGS = load_figs()
FIG_STATS = {"count": sum(len(v) for v in FIGS.values())}


def build():
    chapters = []
    flat = []
    stats = {"lectures": 0, "topics": 0, "nodes": 0, "points": 0}
    seq = 0

    def clone(node, num, lid, path, depth=0):
        # depth: 0 = topic (level 3 in the tree), 1 = first child level, 2 = grandchild
        title = node.get("title", "")
        page = node.get("page", None)
        pts = [str(p) for p in node.get("points", [])]
        summary = node.get("summary", "") or ""
        kids = [clone(c, f"{num}.{i}", lid, path, depth + 1) for i, c in enumerate(node.get("children", []), 1)]
        stats["points"] += len(pts)
        stats["nodes"] += 1
        return {
            "num": num,
            "title": title,
            "page": page,
            "summary": summary if depth == 0 else "",
            "placeholder": bool(node.get("placeholder", False)),
            "points": pts,
            "children": kids,
            "depth": depth,
        }

    for cid, cnum, ctitle, keys in CHAPTERS:
        lec_out = []
        for key in keys:
            d = load(key)
            seq += 1
            stats["lectures"] += 1
            meta = META.get(key, {})
            topics = []
            for ti, t in enumerate(d.get("topics", []), 1):
                nt = clone(t, f"{seq}.{ti}", key, [cid, key])
                stats["topics"] += 1
                nt["figures"] = [f for f in FIGS.get(key, []) if f.get("topic") == ti]
                topics.append(nt)
            lec_out.append({
                "id": key,
                "num": seq,
                "tag": f"第 {seq:02d} 讲",
                "title": d.get("lecture", key),
                "file": meta.get("file", ""),
                "pages": meta.get("pages", 0),
                "summary": d.get("summary", ""),
                "topicCount": len(topics),
                "topics": topics,
            })
        chapters.append({
            "id": cid, "num": cnum, "title": ctitle,
            "summary": lec_out[0]["summary"] if len(lec_out) == 1 else "",
            "lectures": lec_out,
        })

    def index_walk(lec, ch_title, nodes, prefix="t"):
        for n in nodes:
            flat.append({
                "ch": ch_title,
                "lec": lec["num"],
                "lid": lec["id"],
                "lecture": lec["title"],
                "title": n["title"],
                "num": n["num"],
                "page": n["page"],
                "file": lec["file"],
                "summary": n.get("summary", ""),
                "points": n["points"],
                "id": f"{prefix}-{lec['id']}-{n['num'].replace('.', '-')}",
            })
            index_walk(lec, ch_title, n["children"], "n")

    for ch in chapters:
        for lec in ch["lectures"]:
            index_walk(lec, f"第 {ch['num']} 章 {ch['title']}", lec["topics"], "t")

    meta = {
        "title": NAME + " · 知识点手册",
        "generated": "2026-12-27",
        "chapters": chapters,
        "index": flat,
        "stats": stats,
    }
    return meta


meta = build()
payload = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
print("stats", meta["stats"], "index", len(meta["index"]))

JS = r"""
const DATA = __DATA__;
const chapters = DATA.chapters, INDEX = DATA.index;

const $ = (s, r=document) => r.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ts = (s, terms) => MathKit.html(s, terms);
/* open the courseware PDF at the page where this content lives (relative to the report) */
const pdfHref = (file, page) => {
  const base = encodeURI('课件/' + String(file || ''));
  return page ? base + '#page=' + page : base;
};
const pageLink = (file, page, label) => (file && page)
  ? `<a class="pg" href="${esc(pdfHref(file, page))}" target="_blank" rel="noopener" title="打开课件第 ${esc(page)} 页">${label || ('P' + esc(page) + ' ↗')}</a>`
  : '';

document.title = DATA.title;

/* ---------- stats ---------- */
$('#stats').innerHTML = [
  [DATA.stats.lectures, '份课件'],
  [DATA.stats.topics, '个主题'],
  [DATA.stats.nodes, '个知识点节点'],
  [DATA.stats.points, '条要点'],
].map(([n, l]) => `<div class="stat"><b>${n}</b><span>${l}</span></div>`).join('');

function countNodes(nodes) { return nodes.reduce((a, n) => a + 1 + countNodes(n.children || []), 0); }

/* ---------- sidebar (3-level tree: chapter -> lecture -> topic) ---------- */
$('#sideList').innerHTML = chapters.map(ch => {
  const n = ch.lectures.reduce((a, l) => a + countNodes(l.topics), 0);
  const meta = `${ch.lectures.length} 讲 · ${n} 条`;
  const lecs = ch.lectures.map(l => `<div class="tree-lec" data-lec="${l.id}">
      <div class="lec-row">
        <a class="lec-link" href="#lec-${l.id}" data-lec="${l.id}"><span class="ll-num">${String(l.num).padStart(2, '0')}</span><span class="ll-title">${esc(l.title)}</span><span class="ll-cnt">${l.topics.length}</span></a>
        <button class="lec-toggle" type="button" aria-expanded="false" aria-label="展开 / 收起本讲知识点"></button>
      </div>
      <div class="tree-topics">${l.topics.map(t => `<a class="topic-link" href="#t-${l.id}-${t.num.replace(/\./g, '-')}"><span class="tl-num">${t.num}</span><span class="tl-title">${ts(t.title)}</span></a>`).join('')}</div>
    </div>`).join('');
  return `<div class="tree-ch" data-ch="${ch.id}">
    <div class="ch-row">
      <a class="chapter-btn" href="#ch-${ch.id}" data-ch="${ch.id}"><span class="cb-num">${String(ch.num).padStart(2, '0')}</span><span class="cb-body"><span class="cb-title">${esc(ch.title)}</span><span class="cb-meta">${meta}</span></span></a>
      <button class="ch-toggle" type="button" aria-expanded="false" aria-label="展开 / 收起本章目录"></button>
    </div>
    <div class="tree-body">${lecs}</div>
  </div>`;
}).join('');

const tree = $('#sideList');
const sidebarEl = $('#sidebar');

function setChOpen(chEl, open) {
  if (!chEl) return;
  chEl.classList.toggle('open', open);
  const b = chEl.querySelector(':scope > .ch-row > .ch-toggle');
  if (b) b.setAttribute('aria-expanded', open ? 'true' : 'false');
  if (!open) chEl.querySelectorAll('.tree-lec.open').forEach(l => setLecOpen(l, false));
}
function setLecOpen(lecEl, open) {
  if (!lecEl) return;
  lecEl.classList.toggle('open', open);
  const b = lecEl.querySelector(':scope > .lec-row > .lec-toggle');
  if (b) b.setAttribute('aria-expanded', open ? 'true' : 'false');
}
function ensureVisible(chId, lecId) {
  const chEl = tree.querySelector(`.tree-ch[data-ch="${chId}"]`);
  if (chEl) setChOpen(chEl, true);
  if (lecId) setLecOpen(tree.querySelector(`.tree-lec[data-lec="${lecId}"]`), true);
}
function revealNode(el) {
  if (!el || !el.closest) return false;
  const lecEl = el.closest('.lecture');
  if (lecEl) { ensureVisible(lecEl.closest('.chapter').id.slice(3), lecEl.id.slice(4)); return true; }
  const chEl = el.closest('.chapter');
  if (chEl) { ensureVisible(chEl.id.slice(3), null); return true; }
  return false;
}
function revealHash(hash) {
  if (!hash || hash.length < 2) return false;
  return revealNode(document.getElementById(hash.slice(1)));
}
tree.addEventListener('click', e => {
  const chT = e.target.closest('.ch-toggle');
  if (chT) { const el = chT.closest('.tree-ch'); setChOpen(el, !el.classList.contains('open')); return; }
  const lecT = e.target.closest('.lec-toggle');
  if (lecT) { const l = lecT.closest('.tree-lec'); setLecOpen(l, !l.classList.contains('open')); return; }
  const chA = e.target.closest('.chapter-btn');
  const lecA = e.target.closest('.lec-link');
  const topA = e.target.closest('.topic-link');
  if (!chA && !lecA && !topA) return;
  if (browse.hidden) { qInput.value = ''; clearBtn.style.display = 'none'; search(''); }
  if (chA) { ensureVisible(chA.dataset.ch, null); return; }
  if (lecA) { const l = lecA.closest('.tree-lec'); ensureVisible(l.closest('.tree-ch').dataset.ch, l.dataset.lec); return; }
  if (topA) {
    const l = topA.closest('.tree-lec');
    ensureVisible(l.closest('.tree-ch').dataset.ch, l.dataset.lec);
    const target = document.getElementById(topA.getAttribute('href').slice(1));
    if (target) { const tp = target.closest('.topic'); if (tp) tp.classList.add('open'); }
  }
});

function renderPoints(points) {
  if (!points || !points.length) return '';
  return `<ul class="pts">${points.map(p => `<li>${ts(p)}</li>`).join('')}</ul>`;
}

const FILES = {};
chapters.forEach(ch => ch.lectures.forEach(l => FILES[l.id] = l.file));

/* ---------- node rendering ---------- */
function renderNode(n, depth, lid) {
  const anchor = `n-${lid}-${n.num.replace(/\./g, '-')}`;
  const pts = renderPoints(n.points);
  const hasKids = n.children && n.children.length;
  const title = `<span class="node-title">${ts(n.title)}</span>`;
  const plink = pageLink(FILES[lid], n.page);
  if (!hasKids) {
    return `<div class="node d${depth}" id="${anchor}"><div class="node-head">${title}${plink}</div>${pts}</div>`;
  }
  const kids = n.children.map(c => renderNode(c, depth + 1, lid)).join('');
  return `<details class="node d${depth}" id="${anchor}" open><summary>${title}${plink}</summary><div class="node-body">${pts}<div class="children">${kids}</div></div></details>`;
}

function renderFigs(figs, lid) {
  if (!figs || !figs.length) return '';
  return `<div class="figs"><div class="figs-head">课件原页</div><div class="figs-grid">${figs.map(f => `<figure class="fig">
    <a class="fig-link" href="${esc(pdfHref(FILES[lid], f.page))}" target="_blank" rel="noopener" title="点击放大（或在课件第 ${esc(f.page)} 页查看）"><img src="${f.src}" alt="${esc(f.caption || ('课件第 ' + f.page + ' 页'))}"></a>
    <figcaption><span class="fig-cap">${ts(f.caption || '')}</span><span class="fig-pg">P${esc(f.page)}</span></figcaption>
  </figure>`).join('')}</div></div>`;
}

function renderTopic(t, lid) {
  const hasKids = !!(t.children && t.children.length);
  const toggle = hasKids ? `<button class="topic-ctoggle" type="button" aria-expanded="true" aria-label="展开 / 收起本主题下的知识点"></button>` : '';
  return `<article class="topic${hasKids ? ' open' : ''}${t.placeholder ? ' placeholder' : ''}" id="t-${lid}-${t.num.replace(/\./g, '-')}">
    <div class="topic-head"><span class="topic-num">${t.num}</span><h4 class="topic-title">${ts(t.title)}</h4>${pageLink(FILES[lid], t.page)}${toggle}</div>
    ${t.summary ? `<p class="topic-summary">${ts(t.summary)}</p>` : ''}
    ${t.points.length ? `<ul class="pts lead">${t.points.map(p => `<li>${ts(p)}</li>`).join('')}</ul>` : ''}
    ${renderFigs(t.figures, lid)}
    ${hasKids ? `<div class="children">${t.children.map(c => renderNode(c, 2, lid)).join('')}</div>` : ''}
  </article>`;
}

function renderLecture(l) {
  return `<div class="lecture" id="lec-${l.id}">
    <div class="lec-head"><span class="lec-tag">${esc(l.tag)}</span><h3 class="lec-title">${esc(l.title)}</h3><a class="pdf-link" href="${esc(pdfHref(l.file))}" target="_blank" rel="noopener">打开课件 PDF ↗</a></div>
    <div class="lec-meta">共 ${l.pages || '—'} 页 · ${l.topics.length} 个主题 · ${countNodes(l.topics)} 个知识点节点</div>
    ${l.summary ? `<p class="lec-summary">${ts(l.summary)}</p>` : ''}
    <div class="lec-index"><span class="lec-index-label">本讲主题</span>${l.topics.map(t => `<a class="chip" href="#t-${l.id}-${t.num.replace(/\./g, '-')}"><b>${t.num}</b>${ts(t.title)}</a>`).join('')}</div>
    ${l.topics.map(t => renderTopic(t, l.id)).join('')}
  </div>`;
}

$('#browse').innerHTML = chapters.map(ch => `
  <section class="chapter" id="ch-${ch.id}">
    <header class="ch-head"><div class="ch-kicker">第 ${ch.num} 章</div><h2>${esc(ch.title)}</h2><div class="ch-sub">${ch.lectures.length} 讲 · ${ch.lectures.reduce((a, l) => a + countNodes(l.topics), 0)} 个知识点节点</div>${ch.summary ? `<p class="ch-summary">${ts(ch.summary)}</p>` : ''}</header>
    ${ch.lectures.map(renderLecture).join('')}
  </section>`).join('');

/* ---------- details expand/collapse ---------- */
const expandBtn = $('#expandBtn');
const topicsWithKids = [...document.querySelectorAll('.topic')].filter(t => t.querySelector(':scope > .children'));
if (!document.querySelector('details.node') && !topicsWithKids.length) expandBtn.style.display = 'none';
let allOpen = topicsWithKids.every(t => t.classList.contains('open'));
expandBtn.textContent = allOpen ? '收起全部' : '展开全部';
expandBtn.addEventListener('click', () => {
  allOpen = !allOpen;
  document.querySelectorAll('details.node').forEach(d => d.open = allOpen);
  topicsWithKids.forEach(t => t.classList.toggle('open', allOpen));
  document.querySelectorAll('.topic-ctoggle').forEach(b => b.setAttribute('aria-expanded', allOpen ? 'true' : 'false'));
  expandBtn.textContent = allOpen ? '收起全部' : '展开全部';
});

document.addEventListener('click', e => {
  const b = e.target.closest('.topic-ctoggle');
  if (!b) return;
  const tp = b.closest('.topic');
  const open = !tp.classList.contains('open');
  tp.classList.toggle('open', open);
  b.setAttribute('aria-expanded', open ? 'true' : 'false');
});

/* ---------- search ---------- */
const qInput = $('#q'), clearBtn = $('#clearQ'), browse = $('#browse'), results = $('#results');

function hlMath(text, terms) {
  return MathKit.html(text, terms);
}

function search(raw) {
  const q = raw.trim();
  if (!q) { results.hidden = true; browse.hidden = false; return; }
  const terms = q.split(/\s+/).filter(Boolean);
  const hits = INDEX.filter(it => {
    const hay = (it.title + ' ' + (it.summary || '') + ' ' + it.points.join(' ') + ' ' + it.ch + ' ' + it.lecture).toLowerCase();
    return terms.every(t => hay.includes(t.toLowerCase()));
  });
  browse.hidden = true; results.hidden = false;
  $('#resTitle').textContent = `“${q}” 的搜索结果`;
  $('#resCount').textContent = `共 ${hits.length} 条`;
  if (!hits.length) {
    $('#resList').innerHTML = `<div class="res-empty"><b>没有找到匹配的知识点</b>换个关键词试试，或按 Esc 清空搜索。</div>`;
    return;
  }
  $('#resList').innerHTML = hits.slice(0, 300).map(it => `
    <a class="res" href="#${it.id}" data-jump="${it.id}">
      <div class="res-path">${esc(it.ch)} · ${esc(it.lecture)} · ${it.num}${it.page ? ' · P' + it.page : ''}</div>
      <div class="res-title">${hlMath(it.title, terms)}</div>
      ${it.points.length ? `<div class="res-pts">${it.points.slice(0, 3).map(p => `<span>${hlMath(p, terms)}</span>`).join('')}</div>` : ''}
    </a>`).join('');
}

$('#resList').addEventListener('click', e => {
  const a = e.target.closest('[data-jump]');
  if (!a) return;
  e.preventDefault();
  const el = document.getElementById(a.dataset.jump);
  results.hidden = true; browse.hidden = false;
  qInput.value = ''; clearBtn.style.display = 'none';
  if (!el) return;
  revealNode(el);
  const tp = el.closest('.topic'); if (tp) tp.classList.add('open');
  const d = el.closest('details'); if (d) d.open = true;
  requestAnimationFrame(() => {
    el.scrollIntoView({behavior: 'smooth', block: 'center'});
    el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
  });
});

qInput.addEventListener('input', () => { clearBtn.style.display = qInput.value ? 'block' : 'none'; search(qInput.value); });
clearBtn.addEventListener('click', () => { qInput.value = ''; clearBtn.style.display = 'none'; search(''); qInput.focus(); });
document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement !== qInput) { e.preventDefault(); qInput.focus(); }
  if (e.key === 'Escape' && document.activeElement === qInput) { qInput.value = ''; clearBtn.style.display = 'none'; search(''); qInput.blur(); }
});

/* ---------- sidebar active highlight on scroll (never opens / folds branches) ---------- */
const chSecs = [...document.querySelectorAll('.chapter')];
const lecSecs = [...document.querySelectorAll('.lecture')];
const topicArts = [...document.querySelectorAll('.topic')];
let curChId = null, curLecId = null, curTopicKey = null;
let userSideTs = 0;
['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(t => sidebarEl.addEventListener(t, () => { userSideTs = performance.now(); }, { passive: true }));

function lastAbove(els, y) {
  let r = null;
  for (const el of els) {
    if (el.getBoundingClientRect().top <= y) r = el; else break;
  }
  return r;
}
function atY(els, y) {
  for (const el of els) {
    const r = el.getBoundingClientRect();
    if (r.top <= y && r.bottom > y) return el;
  }
  return null;
}
function keepVisible(node) {
  if (!node) return;
  if (performance.now() - userSideTs < 1500) return;
  const r = node.getBoundingClientRect(), sr = sidebarEl.getBoundingClientRect();
  if (r.top < sr.top + 16) sidebarEl.scrollTop -= (sr.top + 16 - r.top);
  else if (r.bottom > sr.bottom - 16) sidebarEl.scrollTop += (r.bottom - sr.bottom + 16);
}
function spyScroll() {
  if (browse.hidden) return;
  const y = 180;
  const chEl = lastAbove(chSecs, y), lecEl = atY(lecSecs, y) || lastAbove(lecSecs, y), tpEl = atY(topicArts, y);
  const chId = chEl ? chEl.id.slice(3) : (chSecs[0] ? chSecs[0].id.slice(3) : null);
  const lecId = (lecEl && lecEl.closest('.chapter') === chEl) ? lecEl.id.slice(4) : null;
  const tpKey = (tpEl && tpEl.closest('.lecture') && tpEl.closest('.lecture').id.slice(4) === lecId) ? tpEl.id : null;
  if (chId !== curChId) {
    curChId = chId;
    tree.querySelectorAll('.ch-row').forEach(row => row.classList.toggle('active', row.closest('.tree-ch').dataset.ch === chId));
  }
  if (lecId !== curLecId) {
    curLecId = lecId;
    tree.querySelectorAll('.lec-link').forEach(a => a.classList.toggle('active', a.dataset.lec === lecId));
    const l = lecId ? tree.querySelector(`.lec-link[data-lec="${lecId}"]`) : null;
    if (l) keepVisible(l);
  }
  if (tpKey !== curTopicKey) {
    curTopicKey = tpKey;
    tree.querySelectorAll('.topic-link').forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + tpKey));
    const a = tpKey ? tree.querySelector(`.topic-link[href="#${tpKey}"]`) : null;
    if (a) keepVisible(a);
  }
}
let spyRaf = 0;
window.addEventListener('scroll', () => {
  if (spyRaf) return;
  spyRaf = requestAnimationFrame(() => { spyRaf = 0; spyScroll(); });
}, {passive: true});
window.addEventListener('resize', spyScroll);
window.addEventListener('hashchange', () => { revealHash(location.hash); });
spyScroll();
if (!revealHash(location.hash)) {
  const chEl = lastAbove(chSecs, 180) || chSecs[0];
  if (chEl) ensureVisible(chEl.id.slice(3), null);
}
"""

mathkit = (ASSETS / "mathkit.js").read_text(encoding="utf-8")
script = mathkit + "\n" + JS.replace("__DATA__", payload)
FONT_B64 = (HERE / "app_font_subset.b64").read_text(encoding="ascii")
FONT2_B64 = (HERE / "app_font_sym.b64").read_text(encoding="ascii")
html = (ASSETS / "toc_template.html").read_text(encoding="utf-8").replace("/*__DATA__*/", script)
html = html.replace("/*__FONT__*/", FONT_B64).replace("/*__FONT2__*/", FONT2_B64)
# 模板里写死的是数字电路（默认课程）；换课程时用 COURSE_NAME 统一替换标题/品牌名
html = html.replace("数字电路与逻辑设计", NAME)
OUTDIR.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print("written", OUT, len(html), "chars")
