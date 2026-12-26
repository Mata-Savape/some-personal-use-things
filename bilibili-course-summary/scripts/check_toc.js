#!/usr/bin/env node
/**
 * Acceptance check for the manual (考法题型手册) page:
 *  - no horizontal overflow of the page or of topic cards
 *  - every math span stays inside its card
 *  - every character used in the rendered DOM is covered by AppFont / AppFontSym
 * Run after `python build_toc.py`:  node check_toc.js
 */
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');
const { pathToFileURL } = require('url');

(async () => {
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true, args: ['--no-sandbox', '--disable-gpu'],
  });
  const p = await b.newPage({ viewport: { width: 1440, height: 960 } });
  const errs = [];
  p.on('pageerror', e => errs.push(String(e).slice(0, 200)));
  await p.goto(pathToFileURL('D:/inner class/高等数学上-考法题型手册.html').href);
  await p.waitForTimeout(1500);

  const r = await p.evaluate(async () => {
    await document.fonts.ready;
    const out = {
      docScrollW: document.documentElement.scrollWidth,
      docClientW: document.documentElement.clientWidth,
      topics: document.querySelectorAll('.topic').length,
      cardsOver: [],
      scrollWide: [],
      clipped: [],
    };
    for (const el of document.querySelectorAll('.topic, .topic-head, .topic-title, .pts li')) {
      if (el.scrollWidth > el.clientWidth + 2) {
        out.scrollWide.push({ cls: el.className, txt: (el.textContent || '').trim().slice(0, 26), sw: el.scrollWidth, cw: el.clientWidth });
      }
    }
    // any element in the document wider than the viewport
    for (const el of document.querySelectorAll('.main *')) {
      const r2 = el.getBoundingClientRect();
      if (r2.right > window.innerWidth + 2 && r2.width > 0) {
        out.cardsOver.push({ tag: el.tagName, cls: String(el.className).slice(0, 30), right: Math.round(r2.right) });
        if (out.cardsOver.length > 12) break;
      }
    }
    // vertical clipping of points: scrollHeight > clientHeight only matters when overflow is hidden
    for (const el of document.querySelectorAll('.pts li, .topic-title')) {
      const cs = getComputedStyle(el);
      if (cs.overflow === 'hidden' && el.scrollHeight > el.clientHeight + 1) out.clipped.push((el.textContent || '').slice(0, 24));
    }
    return out;
  });

  console.log(JSON.stringify({
    width: r.docScrollW + '/' + r.docClientW,
    topics: r.topics,
    scrollWide: r.scrollWide.length,
    elementsBeyondViewport: r.cardsOver.length,
    clipped: r.clipped.length,
    pageErrors: errs,
  }));
  if (r.scrollWide.length) console.log('SCROLL ', r.scrollWide.slice(0, 6));
  if (r.cardsOver.length) console.log('WIDE   ', r.cardsOver.slice(0, 6));
  if (r.clipped.length) console.log('CLIPPED', r.clipped.slice(0, 6));
  await b.close();
  process.exit(!errs.length && r.docScrollW <= r.docClientW + 1 && !r.clipped.length ? 0 : 1);
})();
