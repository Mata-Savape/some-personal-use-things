const SVGNS = 'http://www.w3.org/2000/svg';
const svg = document.getElementById('mm');
const stage = document.getElementById('stage');
const panel = document.getElementById('panel');

/* ---------- build tree ---------- */
const CHAPTER_COLORS = ['#002FA7', '#0b6bcb', '#0f766e', '#b45309', '#7c3aed'];

let uid = 0;
function mk(kind, title, page, extra = {}) {
  return Object.assign({
    id: 'n' + (uid++), kind, title, page, sec: 0,
    points: [], placeholder: false, children: [], parent: null,
    open: false, _w: 0, _h: 0, _x: 0, _y: 0, _lines: [],
  }, extra);
}

const root = mk('root', '数字电路与逻辑设计', null, { open: true });
root.sub = '知识点思维导图';

DATA.chapters.forEach((ch, ci) => {
  // start fully collapsed: root shows the 8 chapters, each chapter/lecture is folded until clicked
  const c = mk('chapter', ch.title, null, { open: false, num: ch.num, color: CHAPTER_COLORS[ci % CHAPTER_COLORS.length] });
  c.sub = `CH.${ch.num}`;
  ch.lectures.forEach(l => {
    const lec = mk('lecture', l.title, null, { open: false, tag: l.tag, pdf: l.pdf, duration: l.duration });
    lec.sub = l.tag;
    l.topics.forEach(t => {
      const tn = mk('topic', t.title, t.page, { open: false, num: t.num, placeholder: t.placeholder, points: t.points, pdf: l.pdf, summary: t.summary || '' });
      (t.children || []).forEach(sub => addNode(tn, sub, l.pdf));
      lec.children.push(tn);
    });
    c.children.push(lec);
  });
  root.children.push(c);
});

function addNode(parent, raw, pdf) {
  const n = mk(raw.children && raw.children.length ? 'topic' : 'leaf', raw.title, raw.page || null, {
    placeholder: raw.placeholder, points: raw.points || [], pdf,
  });
  n.num = raw.num;
  (raw.children || []).forEach(sub => addNode(n, sub, pdf));
  parent.children.push(n);
}

(function link(node, parent) {
  node.parent = parent;
  node.children.forEach(c => link(c, node));
})(root, null);

/* ---------- text measuring ---------- */
const FONT_STACK = "'AppFont', 'AppFontSym', 'Noto Sans SC', 'Microsoft YaHei', sans-serif";
const ctx = document.createElement('canvas').getContext('2d');
function charW(ch, font) {
  ctx.font = font;
  return ctx.measureText(ch).width;
}
function wrapText(text, font, maxW) {
  ctx.font = font;
  const lines = [];
  let cur = '', w = 0;
  for (const ch of text) {
    let cw = ctx.measureText(ch).width;
    // avoid line starting with closing punctuation
    if (w + cw > maxW && cur && !/[，。、；：）》」』】,.;:)]/.test(ch)) {
      lines.push(cur); cur = ch; w = cw;
    } else { cur += ch; w += cw; }
  }
  if (cur) lines.push(cur);
  return lines;
}
function measureLines(lines, font) {
  ctx.font = font;
  return Math.max(...lines.map(l => ctx.measureText(l).width), 0);
}

/* math-aware measuring: a hidden HTML box mirrors the foreignObject content */
const mmMeasure = document.createElement('div');
mmMeasure.id = 'mmMeasure';
mmMeasure.setAttribute('aria-hidden', 'true');
document.body.appendChild(mmMeasure);

function hasMath(s) {
  return /[\/^_]|[⁰¹²³⁴⁵⁶⁷⁸⁹ˣⁿ⁺⁻½]/.test(String(s || ''));
}
function measureHtml(title, fontSize, fontWeight, maxW) {
  const html = MathKit.html(title);
  // 1) natural single-line width of the rendered math markup (nowrap pieces cannot break)
  mmMeasure.innerHTML = `<div class="mm-html" style="width:auto;white-space:nowrap;font-size:${fontSize}px;font-weight:${fontWeight}">${html}</div>`;
  const natural = Math.ceil(mmMeasure.firstChild.getBoundingClientRect().width) + 2;
  // 2) box is maxW wide, widened when a formula cannot break, but never beyond 360
  const w = Math.min(360, Math.max(maxW, natural));
  // 3) height measured at exactly the width that gets rendered
  mmMeasure.innerHTML = `<div class="mm-html" style="width:${w}px;font-size:${fontSize}px;font-weight:${fontWeight}">${html}</div>`;
  const el = mmMeasure.firstChild;
  const h = Math.ceil(el.getBoundingClientRect().height) + 2;
  return { w, h: Math.max(18, h) };
}

/* node geometry */
function measure(n) {
  n._lines = [];
  n._math = '';
  n._fo = null;
  if (n.kind === 'root') {
    n._w = 260; n._h = 62; n._lines = ['数字电路与逻辑设计']; return;
  }
  if (n.kind === 'chapter') {
    n._lines = wrapText(n.title, `700 16px ${FONT_STACK}`, 190);
    n._w = 230; n._h = 34 + n._lines.length * 25; return;
  }
  if (n.kind === 'lecture') {
    n._lines = wrapText(n.title, `600 13.5px ${FONT_STACK}`, 176);
    n._w = 214; n._h = 38 + n._lines.length * 21; return;
  }
  const isTopic = n.kind === 'topic';
  const fontSize = isTopic ? 14 : 13.5;
  const fontWeight = isTopic ? 600 : 500;
  const padL = isTopic ? 48 : 16;
  const padR = isTopic ? 60 : (n.page ? 60 : 12);
  const maxText = isTopic ? 176 : 196;
  if (hasMath(n.title)) {
    n._math = MathKit.html(n.title);
    const m = measureHtml(n.title, fontSize, fontWeight, maxText);
    n._fo = m;
    n._w = Math.ceil(padL + m.w + padR);
    n._h = Math.max(30, m.h + 8);
    return;
  }
  const font = `${isTopic ? '600 14px' : '500 13.5px'} ${FONT_STACK}`;
  n._lines = wrapText(n.title, font, maxText);
  const tw = measureLines(n._lines, font);
  n._w = Math.ceil(padL + tw + padR);
  n._h = Math.max(30, 18 + n._lines.length * 22);
}

/* ---------- layout ---------- */
const HGAP = 46, VGAP = 7;
function measureAll(n) {
  measure(n);
  n.children.forEach(measureAll);
}

let bounds = { minX: 0, minY: 0, maxX: 0, maxY: 0 };

function layout() {
  let cursor = 0;
  const maxDepthX = [];
  function place(n, depth, parentRight) {
    n._depth = depth;
    const x = parentRight == null ? 0 : parentRight + HGAP;
    n._x = x;
    const kids = n.open && n.children.length ? n.children : null;
    if (!kids || kids.length === 0) {
      n._y = cursor;
      cursor += n._h + VGAP;
      return n._y + n._h / 2;
    }
    let firstTop = null, lastCenter = null;
    kids.forEach(c => {
      const cy = place(c, depth + 1, x + n._w);
      if (firstTop == null) firstTop = c._y;
      lastCenter = cy;
    });
    // center node over children
    const top = kids[0]._y;
    const bottom = kids[kids.length - 1]._y + kids[kids.length - 1]._h;
    n._y = (top + bottom) / 2 - n._h / 2;
    return n._y + n._h / 2;
  }
  place(root, 0, null);
  // bounds
  bounds = { minX: 0, minY: 0, maxX: 0, maxY: 0 };
  (function scan(n) {
    bounds.minX = Math.min(bounds.minX, n._x);
    bounds.minY = Math.min(bounds.minY, n._y);
    bounds.maxX = Math.max(bounds.maxX, n._x + n._w);
    bounds.maxY = Math.max(bounds.maxY, n._y + n._h);
    if (n.open) n.children.forEach(scan);
  })(root);
}

/* ---------- render ---------- */
const viewport = document.createElementNS(SVGNS, 'g');
svg.appendChild(viewport);
const edgesG = document.createElementNS(SVGNS, 'g');
const nodesG = document.createElementNS(SVGNS, 'g');
viewport.appendChild(edgesG);
viewport.appendChild(nodesG);

function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }

function visibleNodes() {
  const out = [];
  (function walk(n) { out.push(n); if (n.open) n.children.forEach(walk); })(root);
  return out;
}

function bezier(x1, y1, x2, y2) {
  const dx = x2 - x1;
  return `M${x1},${y1} C${x1 + dx * 0.5},${y1} ${x2 - dx * 0.5},${y2} ${x2},${y2}`;
}

let matchSet = new Set();

function render() {
  layout();
  const nodes = visibleNodes();
  const edges = [];
  nodes.forEach(n => {
    if (n.open) n.children.forEach(c => edges.push([n, c]));
  });

  let eh = '';
  edges.forEach(([p, c]) => {
    const x1 = p._x + p._w, y1 = p._y + p._h / 2;
    const x2 = c._x, y2 = c._y + c._h / 2;
    const color = c.kind === 'leaf' ? '#d4d4d2' : (c.color || p.color || '#c4c4c0');
    const w = c.kind === 'leaf' ? 1 : 1.6;
    const op = c.kind === 'leaf' ? 0.9 : 0.7;
    eh += `<path d="${bezier(x1, y1, x2, y2)}" fill="none" stroke="${color}" stroke-width="${w}" opacity="${op}"/>`;
  });
  edgesG.innerHTML = eh;

  let nh = '';
  nodes.forEach(n => {
    nh += nodeSVG(n);
  });
  nodesG.innerHTML = nh;

  // match classes
  if (matchSet.size) {
    nodesG.querySelectorAll('[data-id]').forEach(g => {
      if (matchSet.has(g.dataset.id)) g.classList.add('match');
    });
  }
  svg.appendChild(viewport);
}

function nodeSVG(n) {
  const x = n._x, y = n._y, w = n._w, h = n._h;
  const id = ` data-id="${n.id}"`;
  const match = matchSet.has(n.id);
  const rootMatch = match ? '' : '';
  if (n.kind === 'root') {
    return `<g class="node root"${id} transform="translate(${x},${y})">
      <rect width="${w}" height="${h}" rx="2" fill="#0a0a0a"/>
      <rect x="0" y="0" width="5" height="${h}" fill="#002FA7"/>
      <text x="18" y="30" font-family="${FONT_STACK}" font-size="19" font-weight="800" fill="#fff" letter-spacing=".01em">数字电路与逻辑设计</text>
      <text x="18" y="50" font-family="${FONT_STACK}" font-size="10.5" fill="rgba(255,255,255,.62)" letter-spacing=".06em">MIND MAP · ${DATA.stats.nodes} 节点</text>
    </g>`;
  }
  if (n.kind === 'chapter') {
    const color = n.color;
    let t = `<g class="node chapter"${id} transform="translate(${x},${y})">
      <rect width="${w}" height="${h}" rx="2" fill="#fff" stroke="${color}" stroke-width="${match ? 2.4 : 1.4}"/>
      <rect x="0" y="0" width="6" height="${h}" fill="${color}"/>
      <text x="20" y="21" font-family="${FONT_STACK}" font-size="11" font-weight="700" fill="${color}" letter-spacing=".06em">CHAPTER ${String(n.num).padStart(2, '0')}</text>`;
    n._lines.forEach((ln, i) => {
      t += `<text x="20" y="${43 + i * 25}" font-family="${FONT_STACK}" font-size="16" font-weight="700" fill="#0a0a0a">${esc(ln)}</text>`;
    });
    t += `</g>`;
    return t;
  }
  const collapsed = n.children.length && !n.open;
  const badge = collapsed ? `<g transform="translate(${x + w - 26},${y + h / 2 - 9})"><circle cx="9" cy="9" r="9" fill="#fff" stroke="#c4c4c0" stroke-width="1"/><text x="9" y="12.5" text-anchor="middle" font-family="${FONT_STACK}" font-size="9.5" fill="#525252">${n.children.length}</text></g>` : '';
  if (n.kind === 'lecture') {
    let t = `<g class="node lecture"${id} transform="translate(${x},${y})">
      <rect width="${w}" height="${h}" rx="2" fill="#f0f0ee" stroke="${match ? n.color || '#0a0a0a' : '#d4d4d2'}" stroke-width="${match ? 2.4 : 1}"/>
      <rect x="0" y="0" width="3" height="${h}" fill="${n.color || '#0a0a0a'}" opacity=".7"/>
      <text x="16" y="18" font-family="${FONT_STACK}" font-size="10.5" fill="#737373" letter-spacing=".05em">${esc(n.tag || '')}</text>`;
    if (n._math) {
      const foW = Math.max(20, w - 24);
      const foH = Math.min(h - 26, n._fo.h + 2);
      t += `<foreignObject x="12" y="24" width="${foW}" height="${foH}" style="overflow:hidden">
        <div xmlns="http://www.w3.org/1999/xhtml" class="mm-html" style="width:${foW}px;font-size:13.5px;font-weight:600;color:#0a0a0a">${n._math}</div>
      </foreignObject>`;
    } else {
      n._lines.forEach((ln, i) => {
        t += `<text x="16" y="${40 + i * 21}" font-family="${FONT_STACK}" font-size="13.5" font-weight="600" fill="#0a0a0a">${esc(ln)}</text>`;
      });
    }
    return t + `</g>`;
  }
  const color = nonLeafColor(n);
  if (n.kind === 'leaf') {
    const fill = match ? '#e8edf8' : '#fafaf8';
    let t = `<g class="node leaf"${id} transform="translate(${x},${y})">
      <rect width="${w}" height="${h}" rx="2" fill="${fill}" opacity=".95"/>
      <circle cx="7" cy="${h / 2}" r="2.2" fill="${nonLeafColor(n)}"/>`;
    if (n._math) {
      const tx = 16;
      const foW = Math.max(20, w - tx - (n.page ? 60 : 12));
      const foH = Math.min(h - 2, n._fo.h);
      const foY = Math.max(1, Math.round((h - foH) / 2));
      t += `<foreignObject x="${tx}" y="${foY}" width="${foW}" height="${foH}" style="overflow:hidden">
        <div xmlns="http://www.w3.org/1999/xhtml" class="mm-html" style="width:${foW}px;font-size:13.5px;font-weight:500;color:#525252">${n._math}</div>
      </foreignObject>`;
    } else {
      n._lines.forEach((ln, i) => {
        t += `<text x="16" y="${20 + i * 22}" font-family="${FONT_STACK}" font-size="13.5" font-weight="500" fill="#525252">${esc(ln)}</text>`;
      });
    }
    if (n.page) t += `<text x="${w - 6}" y="${h / 2 + 3.5}" text-anchor="end" font-family="${FONT_STACK}" font-size="10" fill="#a3a3a3">P${esc(n.page)}</text>`;
    return t + `</g>`;
  }
  // topic
  const stroke = n.placeholder ? '#a3a3a3' : (match ? '#002FA7' : '#cfcfcb');
  let t = `<g class="node topic"${id} transform="translate(${x},${y})">
    <rect width="${w}" height="${h}" rx="2" fill="${match ? '#e8edf8' : '#fff'}" stroke="${stroke}" stroke-width="${match ? 2.4 : 1}" ${n.placeholder ? 'stroke-dasharray="4 3"' : ''}/>
    ${n.placeholder ? '' : `<rect x="0" y="0" width="3" height="${h}" fill="${color}" opacity=".85"/>`}
    ${n.num ? `<text x="12" y="${h / 2 + 3.5}" font-family="${FONT_STACK}" font-size="10.5" font-weight="700" fill="${n.placeholder ? '#a3a3a3' : color}">${esc(n.num)}</text>` : ''}`;
  if (n._math) {
    const tx = n.num ? 48 : 16;
    const foW = Math.max(20, w - tx - 60);
    const foH = Math.min(h - 4, n._fo.h + 2);
    const foY = Math.max(2, Math.round((h - foH) / 2));
    t += `<foreignObject x="${tx}" y="${foY}" width="${foW}" height="${foH}" style="overflow:hidden">
      <div xmlns="http://www.w3.org/1999/xhtml" class="mm-html" style="width:${foW}px;font-size:14px;font-weight:600;color:${n.placeholder ? '#737373' : '#0a0a0a'}">${n._math}</div>
    </foreignObject>`;
  } else {
    n._lines.forEach((ln, i) => {
      const ty = n._lines.length === 1 ? h / 2 + 5 : 20 + i * 22;
      t += `<text x="${n.num ? 48 : 16}" y="${ty}" font-family="${FONT_STACK}" font-size="14" font-weight="600" fill="${n.placeholder ? '#737373' : '#0a0a0a'}">${esc(ln)}</text>`;
    });
  }
  if (n.page) t += `<text x="${w - 10}" y="${h / 2 + 3.5}" text-anchor="end" font-family="${FONT_STACK}" font-size="10" fill="#a3a3a3">P${esc(n.page)}</text>`;
  t += badge + `</g>`;
  return t;
}
function nonLeafColor(n) {
  let p = n;
  while (p && !p.color) p = p.parent;
  return p ? p.color : '#002FA7';
}

/* ---------- viewport transform ---------- */
let tx = 0, ty = 0, scale = 1;
function applyTransform() {
  viewport.setAttribute('transform', `translate(${tx},${ty}) scale(${scale})`);
}

function fit(padding = 40, focusNode = null) {
  layout();
  const W = stage.clientWidth, H = stage.clientHeight;
  let b = bounds;
  if (focusNode) {
    b = { minX: focusNode._x - 120, minY: focusNode._y - 120, maxX: focusNode._x + focusNode._w + 120, maxY: focusNode._y + focusNode._h + 120 };
  }
  const bw = Math.max(b.maxX - b.minX, 1), bh = Math.max(b.maxY - b.minY, 1);
  scale = Math.min((W - padding * 2) / bw, (H - padding * 2) / bh, 1.15);
  scale = Math.max(scale, 0.15);
  tx = (W - bw * scale) / 2 - b.minX * scale;
  ty = (H - bh * scale) / 2 - b.minY * scale;
  if (focusNode) { ty = H / 2 - (focusNode._y + focusNode._h / 2) * scale; }
  applyTransform();
}

function zoomAt(cx, cy, factor) {
  const ns = Math.min(2.5, Math.max(0.15, scale * factor));
  const k = ns / scale;
  tx = cx - (cx - tx) * k;
  ty = cy - (cy - ty) * k;
  scale = ns;
  applyTransform();
}

/* pan / zoom */
let drag = null;
svg.addEventListener('pointerdown', e => {
  if (e.button !== 0) return;
  if (e.target.closest('[data-id]')) return;
  drag = { x: e.clientX, y: e.clientY, tx, ty };
  svg.classList.add('drag');
  svg.setPointerCapture(e.pointerId);
});
svg.addEventListener('pointermove', e => {
  if (!drag) return;
  tx = drag.tx + (e.clientX - drag.x);
  ty = drag.ty + (e.clientY - drag.y);
  applyTransform();
});
svg.addEventListener('pointerup', e => { drag = null; svg.classList.remove('drag'); });
svg.addEventListener('pointercancel', () => { drag = null; svg.classList.remove('drag'); });
svg.addEventListener('wheel', e => {
  e.preventDefault();
  const rect = svg.getBoundingClientRect();
  const factor = Math.exp(-e.deltaY * 0.0015);
  zoomAt(e.clientX - rect.left, e.clientY - rect.top, factor);
}, { passive: false });

/* ---------- node interaction ---------- */
nodesG.addEventListener('click', e => {
  const g = e.target.closest('[data-id]');
  if (!g) return;
  const n = idMap.get(g.dataset.id);
  if (!n) return;
  if (n.children.length) {
    n.open = !n.open;
    render();
    if (n.open) focusNode(n);
  }
  showPanel(n);
});

function focusNode(n) {
  const W = stage.clientWidth, H = stage.clientHeight;
  // if node is off-screen, pan toward it
  const sx = n._x * scale + tx, sy = (n._y + n._h / 2) * scale + ty;
  if (sx < 60 || sx > W - 120 || sy < 60 || sy > H - 60) {
    tx = Math.min(W * 0.3, Math.max(W * 0.35 - n._x * scale, W - (n._x + n._w) * scale - 60));
    ty = H / 2 - (n._y + n._h / 2) * scale;
    applyTransform();
  }
}

/* ---------- panel ---------- */
function pathOf(n) {
  const out = [];
  let p = n.parent;
  while (p && p.kind !== 'root') { out.unshift(p.title); p = p.parent; }
  return out;
}
function showPanel(n) {
  if (!n) { panel.hidden = true; return; }
  panel.hidden = false;
  const ts = s => MathKit.html(s);
  const crumb = pathOf(n).join(' › ');
  document.getElementById('pCrumb').innerHTML = crumb ? ts(crumb) : '数字电路与逻辑设计 · 思维导图';
  const color = nonLeafColor(n);
  let html = `<div class="p-title">${ts(n.title)}</div><div class="p-meta">`;
  if (n.num) html += `<span class="p-num">${esc(n.num)}</span>`;
  if (n.kind === 'chapter') html += `<span class="p-num" style="color:${color}">CHAPTER ${String(n.num).padStart(2, '0')}</span>`;
  if (n.page && n.pdf) html += `<a class="p-pg" href="${esc(n.pdf)}#page=${n.page}" target="_blank" rel="noopener">P${esc(n.page)} · 课件原页 ↗</a>`;
  else if (n.pdf) html += `<a class="p-pg" href="${esc(n.pdf)}" target="_blank" rel="noopener">打开课件 PDF ↗</a>`;
  if (n.placeholder) html += `<span class="p-badge">提纲项 · 本讲未展开</span>`;
  html += `</div>`;
  if (n.summary) html += `<div class="p-sum">${ts(n.summary)}</div>`;
  if (n.points && n.points.length) {
    html += `<ul class="p-pts">${n.points.map(p => `<li>${ts(p)}</li>`).join('')}</ul>`;
  } else if (n.kind === 'root') {
    html += `<ul class="p-pts">${DATA.chapters.map(ch => `<li>第 ${ch.num} 章 ${ch.title}</li>`).join('')}</ul>`;
  } else if (n.kind === 'lecture' || n.kind === 'chapter') {
    html += `<ul class="p-pts"><li>包含 ${countAll(n.children)} 个下级节点，点击图中的节点展开或折叠。</li></ul>`;
  }
  if (n.children.length) {
    html += `<div class="p-kids"><div class="p-kids-label">下级节点</div>${n.children.map(c => `<a href="#" data-jump="${c.id}">${c.num ? esc(c.num) + ' ' : ''}${ts(c.title)}</a>`).join('')}</div>`;
  }
  document.getElementById('pBody').innerHTML = html;
}
function countAll(arr) {
  let n = 0;
  arr.forEach(c => { n += 1; if (c.children && c.children.length) n += countAll(c.children); });
  return n;
}
document.getElementById('pClose').addEventListener('click', () => { panel.hidden = true; });
panel.addEventListener('click', e => {
  const a = e.target.closest('[data-jump]');
  if (!a) return;
  e.preventDefault();
  const n = idMap.get(a.dataset.jump);
  if (!n) return;
  // expand ancestors
  let p = n.parent;
  while (p) { p.open = true; p = p.parent; }
  if (n.children.length) n.open = true;
  render();
  focusNode(n);
  showPanel(n);
});

/* ---------- map + toolbar ---------- */
const idMap = new Map();
(function fill(n) { idMap.set(n.id, n); n.children.forEach(fill); })(root);

function allNodes() { return [...idMap.values()]; }

function expandTo(level) {
  // level: 'chapter' | 'lecture' | 'topic' (open nodes with kind in level list)
  allNodes().forEach(n => {
    if (!n.children.length) return;
    if (level === 'topics') n.open = n.kind === 'root' || n.kind === 'chapter' || n.kind === 'lecture';
    else n.open = true;
  });
  render(); fit();
}

document.getElementById('zoomIn').addEventListener('click', () => zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 1.25));
document.getElementById('zoomOut').addEventListener('click', () => zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 0.8));
document.getElementById('fitBtn').addEventListener('click', () => fit());
document.getElementById('topicsBtn').addEventListener('click', () => { clearMatches(); expandTo('topics'); });
document.getElementById('expandBtn').addEventListener('click', () => { clearMatches(); expandTo('all'); });

/* ---------- search ---------- */
const qInput = document.getElementById('q');
const qCount = document.getElementById('qCount');
const qClear = document.getElementById('qClear');

function clearMatches() {
  matchSet = new Set();
  qCount.textContent = '';
  qClear.style.display = 'none';
}

function runSearch(raw) {
  const q = raw.trim();
  if (!q) { clearMatches(); render(); return; }
  const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
  const hits = allNodes().filter(n => {
    if (n.kind === 'root') return false;
    const hay = (n.title + ' ' + (n.num || '') + ' ' + (n.points || []).join(' ')).toLowerCase();
    return terms.every(t => hay.includes(t));
  });
  matchSet = new Set(hits.map(h => h.id));
  qCount.textContent = `${hits.length} 条`;
  qClear.style.display = hits.length ? 'block' : 'none';
  // expand ancestors of hits
  hits.forEach(h => {
    let p = h.parent;
    while (p) { p.open = true; p = p.parent; }
  });
  render();
  if (hits.length) { fit(60, hits[0]); }
}

qInput.addEventListener('input', () => runSearch(qInput.value));
qClear.addEventListener('click', () => { qInput.value = ''; runSearch(''); qInput.focus(); });
document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement !== qInput) { e.preventDefault(); qInput.focus(); }
  if (e.key === 'Escape') {
    if (document.activeElement === qInput) { qInput.value = ''; runSearch(''); qInput.blur(); }
    else panel.hidden = true;
  }
});

/* ---------- export ---------- */
document.getElementById('exportBtn').addEventListener('click', () => {
  const clone = svg.cloneNode(true);
  const W = Math.ceil(bounds.maxX - bounds.minX + 80), H = Math.ceil(bounds.maxY - bounds.minY + 80);
  clone.setAttribute('viewBox', `${bounds.minX - 40} ${bounds.minY - 40} ${W} ${H}`);
  clone.setAttribute('width', W); clone.setAttribute('height', H);
  clone.style.background = '#fafaf8';
  const vp = clone.querySelector('g');
  vp.setAttribute('transform', 'translate(0,0)');
  // inline the fraction CSS so the exported SVG keeps stacked math outside this page
  const style = document.createElementNS(SVGNS, 'style');
  style.textContent = `.fname{letter-spacing:0;white-space:nowrap}.fx{display:inline-flex;flex-direction:column;align-items:center;vertical-align:middle;line-height:1.16;margin:0 .14em;font-size:.95em;position:relative;top:-.03em}.fx .fn{align-self:stretch;text-align:center;padding:0 .18em .08em;border-bottom:2px solid currentColor;white-space:nowrap}.fx .fd{text-align:center;padding:.06em .18em .04em;white-space:nowrap}.fx .fx{font-size:.92em}sup,sub{font-size:.72em;line-height:0;position:relative;vertical-align:baseline}sup{top:-.55em}sub{top:.26em}.ilim{display:inline-flex;align-items:center;vertical-align:middle;margin:0 .1em 0 .04em;line-height:1;position:relative}.ilim .ig{font-size:1.34em;line-height:1}.ilim .ls{display:inline-flex;flex-direction:column;justify-content:space-between;align-self:stretch;margin-left:-.08em;padding:.06em 0 .02em;font-size:.64em;line-height:1.15;text-align:left}.ilim .lu,.ilim .ll{display:block;white-space:nowrap}.ilim .ls .fx{font-size:.92em}.ilim .ls sup,.ilim .ls sub{font-size:.8em}.rad{--k:1.24;display:inline-flex;align-items:flex-start;vertical-align:baseline;margin:0 .06em 0 .02em;white-space:nowrap}.rad.tall{--k:1.54}.rad.taller{--k:1.9}.rad .rd{font-size:calc(var(--k)*1em);line-height:1;flex:none}.rad .rb{display:inline-block;line-height:1;border-top:2px solid currentColor;padding-top:calc((var(--k)*.8075 - .8075)*1em - 2px);white-space:nowrap}.rad .rb>.fx{font-size:.95em;vertical-align:middle}.rad .rb>.ilim{vertical-align:middle}.mm-html{display:block;line-height:1.68;letter-spacing:.055em;white-space:normal;overflow-wrap:break-word;font-family:${FONT_STACK}}`;
  clone.insertBefore(style, clone.firstChild);
  const xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
  const blob = new Blob([xml], { type: 'image/svg+xml' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = '数字电路与逻辑设计-思维导图.svg';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
});

/* ---------- init ---------- */
// Measure only after the embedded fonts are ready; otherwise measuring falls back to
// a different font and every math node gets the wrong width/height (content clipped).
let booted = false;
function boot() {
  if (booted) return;
  booted = true;
  measureAll(root);
  render();
  fit();
  showPanel(root);
}
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(boot);
  setTimeout(boot, 1500); // safety net: never leave the page blank
} else {
  boot();
}
window.addEventListener('resize', () => fit());
