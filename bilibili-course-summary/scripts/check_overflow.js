#!/usr/bin/env node
/**
 * Acceptance check for the mindmap page: every node must stay inside its rect,
 * both for SVG <text> nodes and for HTML math inside <foreignObject>.
 * Run after `python build_mindmap.py`:
 *   node check_overflow.js
 */
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');
const { pathToFileURL } = require('url');

(async () => {
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true, args: ['--no-sandbox', '--disable-gpu'],
  });
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const errs = [];
  p.on('pageerror', e => errs.push(String(e).slice(0, 200)));
  await p.goto(pathToFileURL('D:/inner class/高等数学上-考法题型思维导图.html').href);
  await p.waitForTimeout(1200);
  await p.evaluate(() => document.getElementById('expandBtn').click());
  await p.waitForTimeout(1500);

  const r = await p.evaluate(() => {
    const out = { nodes: 0, fo: 0, svgText: 0, foOverflow: [], svgOverflow: [], rectOverflow: [] };
    for (const g of document.querySelectorAll('g.node')) {
      out.nodes++;
      const rect = g.querySelector(':scope > rect');
      if (!rect) continue;
      const rw = +rect.getAttribute('width'), rh = +rect.getAttribute('height');
      for (const fo of g.querySelectorAll(':scope > foreignObject')) {
        out.fo++;
        const w = +fo.getAttribute('width'), h = +fo.getAttribute('height');
        const x = +fo.getAttribute('x'), y = +fo.getAttribute('y');
        const d = fo.firstElementChild;
        // 1) content taller/wider than the foreignObject box -> clipped
        if (d.scrollHeight > h + 1 || d.scrollWidth > w + 1) {
          out.foOverflow.push({ txt: (d.textContent || '').slice(0, 22), sh: d.scrollHeight, h, sw: d.scrollWidth, w });
        }
        // 2) box itself outside the node rect
        if (x < 0 || y < 0 || x + w > rw + 0.5 || y + h > rh + 0.5) {
          out.rectOverflow.push({ txt: (d.textContent || '').slice(0, 22), box: [x, y, w, h], rect: [rw, rh] });
        }
      }
      for (const t of g.querySelectorAll(':scope > text')) {
        if (t.getAttribute('text-anchor') === 'end') continue; // page/badge labels are right-anchored
        out.svgText++;
        const bb = t.getBBox(), x = +t.getAttribute('x');
        if (x + bb.width > rw + 1 || bb.width > rw) {
          out.svgOverflow.push({ txt: t.textContent.slice(0, 22), end: Math.round(x + bb.width), rw });
        }
      }
    }
    return out;
  });

  console.log(JSON.stringify({
    nodes: r.nodes, foreignObjects: r.fo, svgTexts: r.svgText,
    foOverflow: r.foOverflow.length, svgOverflow: r.svgOverflow.length,
    rectOverflow: r.rectOverflow.length, pageErrors: errs,
  }));
  if (r.foOverflow.length) console.log('FO   ', r.foOverflow.slice(0, 6));
  if (r.svgOverflow.length) console.log('TEXT ', r.svgOverflow.slice(0, 6));
  if (r.rectOverflow.length) console.log('RECT ', r.rectOverflow.slice(0, 6));
  await b.close();
  const clean = !r.foOverflow.length && !r.svgOverflow.length && !r.rectOverflow.length && !errs.length;
  process.exit(clean ? 0 : 1);
})();
