// Verifies the radical overline covers its whole radicand (bar at/above every ink box)
// and that the √ glyph's top tip meets the bar.
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');
const { pathToFileURL } = require('url');

const PAGES = [
  'D:/inner class/高等数学上-考法题型手册.html',
  'D:/inner class/高等数学上-考法题型思维导图.html',
];

(async () => {
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true, args: ['--no-sandbox', '--disable-gpu'],
  });
  let bad = 0, total = 0;
  for (const url of PAGES) {
    const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
    await p.goto(pathToFileURL(url).href);
    await p.waitForTimeout(1600);
    if (url.includes('思维导图')) {
      // the map only lays out its branches after 展开全部; radicals live in those nodes
      await p.evaluate(() => document.getElementById('expandBtn').click());
      await p.waitForTimeout(1800);
    }
    const r = await p.evaluate(() => {
      const out = { n: 0, notCovered: [], gap: [], missing: [] };
      const rads = [...document.querySelectorAll('.rad')];
      out.n = rads.length;
      rads.forEach(el => {
        const rd = el.querySelector('.rd'), rb = el.querySelector('.rb');
        if (!rd || !rb) { out.missing.push(el.textContent.slice(0, 20)); return; }
        const rbR = rb.getBoundingClientRect();
        const barY = rbR.top;                    // border-top sits at the box top
        // widest ink: the radicand box itself (inline-block shrink-wraps to content)
        const kids = [...rb.querySelectorAll('*')].filter(k => k.getBoundingClientRect().width > 0);
        let topmost = rbR.top, leftmost = rbR.left, rightmost = rbR.right;
        kids.forEach(k => {
          const kr = k.getBoundingClientRect();
          if (kr.top < topmost) topmost = kr.top;
          if (kr.left < leftmost) leftmost = kr.left;
          if (kr.right > rightmost) rightmost = kr.right;
        });
        if (topmost < barY - 0.5) out.notCovered.push({ t: el.textContent.slice(0, 24), over: +(barY - topmost).toFixed(2) });
        if (leftmost < rbR.left - 0.5 || rightmost > rbR.right + 0.5) out.gap.push({ t: el.textContent.slice(0, 24) });
        // √ glyph tip should reach the bar (its glyph top ~= box top for AppFont)
        const rdR = rd.getBoundingClientRect();
        if (Math.abs(rdR.top - rbR.top) > 1.5) out.gap.push({ t: 'tip ' + el.textContent.slice(0, 24), d: +(rdR.top - rbR.top).toFixed(2) });
      });
      return out;
    });
    total += r.n;
    bad += r.notCovered.length + r.gap.length + r.missing.length;
    console.log(url.split('/').pop(), JSON.stringify({ n: r.n, notCovered: r.notCovered.slice(0, 8), notCoveredN: r.notCovered.length, gap: r.gap.slice(0, 8), gapN: r.gap.length, missing: r.missing.slice(0, 5) }));
    await p.close();
  }
  await b.close();
  console.log('radicals checked:', total, 'problems:', bad);
  process.exit(bad ? 1 : 0);
})();
