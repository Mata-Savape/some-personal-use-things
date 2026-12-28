"""
Build the single-file HTML 考法题型手册 for the "高等数学（上）28 讲" Bilibili course.
Reads outline_lecNN.json + toc_template.html, injects data + renderer JS,
writes D:\\inner class\\高等数学上-考法题型手册.html
"""
import json, io, sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = Path(r"D:\inner class")
HERE = ROOT / "_gaoshu"
OUT = ROOT / "高等数学上-考法题型手册.html"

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
BV = {}
for i, ep in enumerate(COLL["episodes"], 1):
    BV[f"lec{i:02d}"] = ep["bvid"]


def to_sec(t):
    if not t:
        return 0
    parts = [int(x) for x in str(t).split(":")]
    s = 0
    for p in parts:
        s = s * 60 + p
    return s


def build():
    chapters = []
    flat = []
    stats = {"lectures": 0, "topics": 0, "examples": 0, "points": 0}

    def clone(node, num, bvid):
        title = node.get("title", "")
        t = node.get("time", "")
        pts = [str(p) for p in node.get("points", [])]
        ch = [clone(c, f"{num}.{i}", bvid) for i, c in enumerate(node.get("children", []), 1)]
        stats["points"] += len(pts)
        if ch or node.get("_root"):
            pass
        return {
            "num": num,
            "title": title,
            "time": t,
            "sec": to_sec(t),
            "points": pts,
            "children": ch,
        }

    for cid, cnum, ctitle, lecs in CHAPTERS:
        lec_out = []
        for lid in lecs:
            d = json.loads((HERE / "outline" / f"outline_{lid}.json").read_text(encoding="utf-8"))
            bvid = BV[lid]
            num_int = int(lid.replace("lec", ""))
            stats["lectures"] += 1
            topics = []
            raw_topics = sorted(d.get("topics", []), key=lambda x: to_sec(x.get("time", "")))
            for ti, t in enumerate(raw_topics, 1):
                nt = clone(t, f"{num_int}.{ti}", bvid)
                # count examples
                def cnt(nodes):
                    for n in nodes:
                        if n["num"].count(".") >= 2:
                            stats["examples"] += 1
                        cnt(n["children"])
                cnt(nt["children"])
                stats["topics"] += 1
                topics.append(nt)
            lec_out.append({
                "id": lid,
                "num": num_int,
                "tag": f"第 {num_int:02d} 讲",
                "title": d.get("lecture", f"{num_int:02d}") ,
                "bvid": bvid,
                "duration": d.get("duration", ""),
                "topics": topics,
            })
        chapters.append({"id": cid, "num": cnum, "title": ctitle, "lectures": lec_out})

    def index_walk(lec, ch_title, nodes, prefix="n"):
        for n in nodes:
            flat.append({
                "ch": ch_title,
                "lec": lec["num"],
                "lid": lec["id"],
                "lecture": lec["title"],
                "title": n["title"],
                "num": n["num"],
                "time": n["time"],
                "sec": n["sec"],
                "bvid": lec["bvid"],
                "points": n["points"],
                "id": f"{prefix}-{lec['id']}-{n['num'].replace('.', '-')}",
            })
            index_walk(lec, ch_title, n["children"], "n")

    for ch in chapters:
        for lec in ch["lectures"]:
            index_walk(lec, f"第 {ch['num']} 章 {ch['title']}", lec["topics"], "t")

    meta = {
        "title": "高等数学（上）· 考法题型手册",
        "generated": "2026-12-25",
        "chapters": chapters,
        "index": flat,
        "stats": stats,
    }
    return meta


meta = build()
payload = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))

JS = r"""
const DATA = __DATA__;
const chapters = DATA.chapters, INDEX = DATA.index;

const $ = (s, r=document) => r.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ts = (s, terms) => MathKit.html(s, terms);
const vurl = (bvid, sec) => `https://www.bilibili.com/video/${bvid}?t=${sec || 0}`;
const timeLink = (bvid, t, sec, label) => t ? `<a class="pg" href="${esc(vurl(bvid, sec))}" target="_blank" rel="noopener" title="打开视频并跳到 ${esc(t)}">${label || ('▶ ' + esc(t))}</a>` : '';

document.title = DATA.title;

/* ---------- stats ---------- */
$('#stats').innerHTML = [
  [DATA.stats.lectures, '讲视频'],
  [DATA.stats.topics, '个考法 / 题型'],
  [DATA.stats.examples, '道配套例题'],
  [DATA.stats.points, '条要点摘要'],
].map(([n, l]) => `<div class="stat"><b>${n}</b><span>${l}</span></div>`).join('');

function countNodes(nodes) { return nodes.reduce((a, n) => a + 1 + countNodes(n.children || []), 0); }
function countTopics(nodes) { return nodes.length; }
function countExamples(nodes) { return nodes.reduce((a, n) => a + (n.num.split('.').length >= 3 ? 1 : 0) + countExamples(n.children || []), 0); }

/* ---------- sidebar (3-level tree: chapter -> lecture -> topic) ---------- */
$('#sideList').innerHTML = chapters.map(ch => {
  const n = ch.lectures.reduce((a, l) => a + countNodes(l.topics), 0);
  const meta = `${ch.lectures.length} 讲 · ${n} 条`;
  const lecs = ch.lectures.map(l => `<div class="tree-lec" data-lec="${l.id}">
      <div class="lec-row">
        <a class="lec-link" href="#lec-${l.id}" data-lec="${l.id}"><span class="ll-num">${String(l.num).padStart(2, '0')}</span><span class="ll-title">${esc(l.title)}</span><span class="ll-cnt">${l.topics.length}</span></a>
        <button class="lec-toggle" type="button" aria-expanded="false" aria-label="展开 / 收起本讲题型"></button>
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

/* Expansion is user-driven only: the caret buttons open / close a branch; links navigate AND reveal
   their branch (they never fold it). Scrolling only moves the highlight. */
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

const BVID = {};
chapters.forEach(ch => ch.lectures.forEach(l => BVID[l.id] = l.bvid));

/* ---------- node rendering ---------- */
function renderNode(n, depth, lid) {
  const anchor = `n-${lid}-${n.num.replace(/\./g, '-')}`;
  const pts = renderPoints(n.points);
  const hasKids = n.children && n.children.length;
  const bvid = BVID[lid];
  const title = `<span class="node-title">${ts(n.title)}</span>`;
  const tlink = timeLink(bvid, n.time, n.sec);
  if (!hasKids) {
    return `<div class="node d2" id="${anchor}"><div class="node-head">${title}${tlink}</div>${pts}</div>`;
  }
  const kids = n.children.map(c => renderNode(c, depth + 1, lid)).join('');
  return `<details class="node d2" id="${anchor}" open><summary>${title}${tlink}</summary><div class="node-body">${pts}<div class="children">${kids}</div></div></details>`;
}

function renderTopic(t, lid) {
  const bvid = BVID[lid];
  const hasKids = !!(t.children && t.children.length);
  const toggle = hasKids ? `<button class="topic-ctoggle" type="button" aria-expanded="true" aria-label="展开 / 收起本题型下的例题"></button>` : '';
  return `<article class="topic${hasKids ? ' open' : ''}" id="t-${lid}-${t.num.replace(/\./g, '-')}">
    <div class="topic-head"><span class="topic-num">${t.num}</span><h4 class="topic-title">${ts(t.title)}</h4>${timeLink(bvid, t.time, t.sec)}${toggle}</div>
    ${t.points.length ? `<ul class="pts lead">${t.points.map(p => `<li>${ts(p)}</li>`).join('')}</ul>` : ''}
    ${hasKids ? `<div class="children">${t.children.map(c => renderNode(c, 2, lid)).join('')}</div>` : ''}
  </article>`;
}

function renderLecture(l) {
  return `<div class="lecture" id="lec-${l.id}">
    <div class="lec-head"><span class="lec-tag">${esc(l.tag)}</span><h3 class="lec-title">${esc(l.title)}</h3><a class="pdf-link" href="${esc(vurl(l.bvid, 0))}" target="_blank" rel="noopener">B 站原视频 ↗</a></div>
    <div class="lec-meta">时长 ${esc(l.duration || '—')} · ${l.topics.length} 个题型 · ${countExamples(l.topics)} 道例题</div>
    <div class="lec-index"><span class="lec-index-label">本讲目录</span>${l.topics.map(t => `<a class="chip" href="#t-${l.id}-${t.num.replace(/\./g, '-')}"><b>${t.num}</b>${ts(t.title)}</a>`).join('')}</div>
    ${l.topics.map(t => renderTopic(t, l.id)).join('')}
  </div>`;
}

$('#browse').innerHTML = chapters.map(ch => `
  <section class="chapter" id="ch-${ch.id}">
    <header class="ch-head"><div class="ch-kicker">第 ${ch.num} 章</div><h2>${esc(ch.title)}</h2><div class="ch-sub">${ch.lectures.length} 讲 · ${ch.lectures.reduce((a, l) => a + countNodes(l.topics), 0)} 个题型</div></header>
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
    const hay = (it.title + ' ' + it.points.join(' ') + ' ' + it.ch + ' ' + it.lecture).toLowerCase();
    return terms.every(t => hay.includes(t.toLowerCase()));
  });
  browse.hidden = true; results.hidden = false;
  $('#resTitle').textContent = `“${q}” 的搜索结果`;
  $('#resCount').textContent = `共 ${hits.length} 条`;
  if (!hits.length) {
    $('#resList').innerHTML = `<div class="res-empty"><b>没有找到匹配的题型</b>换个关键词试试，或按 Esc 清空搜索。</div>`;
    return;
  }
  $('#resList').innerHTML = hits.slice(0, 300).map(it => `
    <a class="res" href="#${it.id}" data-jump="${it.id}">
      <div class="res-path">${esc(it.ch)} · ${esc(it.lecture)} · ${it.num}${it.time ? ' · ' + esc(it.time) : ''}</div>
      <div class="res-title">${hlMath(it.title, terms)}${it.time ? `<span class="pg">${esc(it.time)}</span>` : ''}</div>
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
  if (performance.now() - userSideTs < 1500) return; // don't fight a hand-scrolled sidebar
  const r = node.getBoundingClientRect(), sr = sidebarEl.getBoundingClientRect();
  if (r.top < sr.top + 16) sidebarEl.scrollTop -= (sr.top + 16 - r.top);
  else if (r.bottom > sr.bottom - 16) sidebarEl.scrollTop += (r.bottom - sr.bottom + 16);
}
function spyScroll() {
  if (browse.hidden) return;
  const y = 180; // anchor jumps land a target at ~160px; keep the reading line just below that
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
  // first visit without a hash: show the chapter that holds the initial reading position
  const chEl = lastAbove(chSecs, 180) || chSecs[0];
  if (chEl) ensureVisible(chEl.id.slice(3), null);
}
"""

mathkit = (HERE / "mathkit.js").read_text(encoding="utf-8")
script = mathkit + "\n" + JS.replace("__DATA__", payload)
FONT_B64 = (HERE / "app_font_subset.b64").read_text(encoding="ascii")
FONT2_B64 = (HERE / "app_font_sym.b64").read_text(encoding="ascii")
html = (HERE / "toc_template.html").read_text(encoding="utf-8").replace("/*__DATA__*/", script)
html = html.replace("/*__FONT__*/", FONT_B64).replace("/*__FONT2__*/", FONT2_B64)
OUT.write_text(html, encoding="utf-8")
print("written", OUT, len(html), "chars")
print("stats", meta["stats"], "index", len(meta["index"]))
