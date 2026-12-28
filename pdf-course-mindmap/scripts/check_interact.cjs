#!/usr/bin/env node
/** Interaction + content checks for both 数字电路 pages, plus screenshots. */
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');
const { pathToFileURL } = require('url');
const fs = require('fs');
const path = require('path');

const OUTDIR = process.env.COURSE_OUT || 'D:/学习资料/数字电路与逻辑设计';
const NAME = process.env.COURSE_NAME || '数字电路与逻辑设计';
const ROOT = process.env.COURSE_ROOT || 'D:/inner class/_shuzi';
const manual = pathToFileURL(OUTDIR + '/' + NAME + '-知识点手册.html').href;
const mm = pathToFileURL(OUTDIR + '/' + NAME + '-思维导图.html').href;

(async () => {
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true, args: ['--no-sandbox', '--disable-gpu'],
  });
  const errs = [];
  const p = await b.newPage({ viewport: { width: 1440, height: 960 } });
  p.on('pageerror', e => errs.push('M:' + String(e).slice(0, 200)));
  await p.goto(manual);
  await p.waitForTimeout(1200);

  // 1) sidebar tree: chapter -> lecture -> topic
  const tree = await p.evaluate(() => ({
    chs: document.querySelectorAll('.tree-ch').length,
    lecs: document.querySelectorAll('.tree-lec').length,
    tops: document.querySelectorAll('.topic-link').length,
    chapters: document.querySelectorAll('.chapter').length,
    lectures: document.querySelectorAll('.lecture').length,
    topics: document.querySelectorAll('.topic').length,
    sumCh: document.querySelectorAll('.ch-summary').length,
    sumLec: document.querySelectorAll('.lec-summary').length,
    sumTop: document.querySelectorAll('.topic-summary').length,
    hadPdf: [...document.querySelectorAll('a.pdf-link')].map(a => a.getAttribute('href')),
  }));

  // 2) search
  await p.fill('#q', '卡诺图');
  await p.waitForTimeout(300);
  const s1 = await p.evaluate(() => ({
    count: document.querySelector('#resCount').textContent,
    res: document.querySelectorAll('#resList .res').length,
    marks: document.querySelectorAll('#resList mark').length,
  }));
  await p.click('#resList .res');
  await p.waitForTimeout(600);
  const jumped = await p.evaluate(() => ({
    resultsHidden: document.querySelector('#results').hidden,
    browseHidden: document.querySelector('#browse').hidden,
    flash: document.querySelectorAll('.flash').length,
    sidebarChOpen: document.querySelectorAll('.tree-ch.open').length,
    sidebarLecOpen: document.querySelectorAll('.tree-lec.open').length,
  }));

  // 3) expand all / collapse all
  const exp = await p.evaluate(() => {
    const btns = document.querySelector('#expandBtn');
    return btns ? btns.textContent : '';
  });
  await p.click('#expandBtn');
  await p.waitForTimeout(200);
  const afterToggle = await p.evaluate(() => ({
    txt: document.querySelector('#expandBtn').textContent,
    openTopics: document.querySelectorAll('.topic.open').length,
    openDetails: document.querySelectorAll('details.node[open]').length,
  }));

  // 4) pdf links point at existing files
  const missing = [];
  for (const href of tree.hadPdf) {
    const rel = decodeURIComponent(href.split('#')[0]);
    if (!fs.existsSync(path.join(OUTDIR, rel))) missing.push(rel);
  }

  await p.screenshot({ path: ROOT + '/shot-manual-top.png' });
  await p.evaluate(() => { const t = document.querySelectorAll('.topic'); if (t[3]) location.hash = '#' + t[3].id; });
  await p.waitForTimeout(800);
  await p.screenshot({ path: ROOT + '/shot-manual-mid.png' });

  console.log(JSON.stringify({ tree, s1, jumped, exp, afterToggle, missingPdf: missing }));

  // ---- mindmap ----
  const m = await b.newPage({ viewport: { width: 1440, height: 900 } });
  m.on('pageerror', e => errs.push('MM:' + String(e).slice(0, 200)));
  await m.goto(mm);
  await m.waitForTimeout(1400);
  await m.screenshot({ path: ROOT + '/shot-mm-root.png' });
  await m.click('#expandBtn');
  await m.waitForTimeout(1200);
  const mmInfo = await m.evaluate(() => ({
    nodes: document.querySelectorAll('g.node').length,
    root: document.querySelector('g.node.root text').textContent,
    stats: document.querySelector('#pCrumb') ? document.querySelector('#pCrumb').textContent : '',
    doc: document.title,
  }));
  // click a leaf-ish node: pick a topic node
  await m.evaluate(() => {
    const g = [...document.querySelectorAll('g.node')].find(x => x.dataset.id && x.getAttribute('class').includes('leaf'));
    if (g) g.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
  await m.waitForTimeout(400);
  await m.screenshot({ path: ROOT + '/shot-mm-expanded.png' });
  const panel = await m.evaluate(() => ({
    hidden: document.querySelector('#panel').hidden,
    title: document.querySelector('.p-title') ? document.querySelector('.p-title').textContent.slice(0, 40) : '',
    link: document.querySelector('#panel a.p-pg') ? document.querySelector('#panel a.p-pg').getAttribute('href') : '',
    linkLabel: document.querySelector('#panel a.p-pg') ? document.querySelector('#panel a.p-pg').textContent : '',
    pts: document.querySelectorAll('#panel .p-pts li').length,
  }));
  // search in mindmap
  await m.fill('#q', '状态图');
  await m.waitForTimeout(800);
  const mmSearch = await m.evaluate(() => ({ count: document.querySelector('#qCount').textContent, matched: document.querySelectorAll('g.node.match').length }));
  await m.screenshot({ path: ROOT + '/shot-mm-search.png' });

  console.log(JSON.stringify({ mmInfo, panel, mmSearch, errs }));
  await b.close();
})();
