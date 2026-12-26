// 校验：函数名已包进 .fname 且内部字距为 0；未被误包（如 arcsin 里的 sin、英文单词）。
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
  let bad = 0;
  for (const url of PAGES) {
    const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
    await p.goto(pathToFileURL(url).href);
    await p.waitForTimeout(1600);
    if (url.includes('思维导图')) {
      await p.evaluate(() => document.getElementById('expandBtn').click());
      await p.waitForTimeout(1800);
    }
    const r = await p.evaluate(() => {
      const names = ['arcsin', 'arccos', 'arctan', 'arccot', 'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'ln', 'log', 'exp', 'lim', 'max', 'min', 'sgn'];
      const fnames = [...document.querySelectorAll('.fname')];
      const bad = [];
      fnames.forEach(el => {
        const t = el.textContent;
        if (!names.includes(t)) bad.push('unexpected:' + t);
        const ls = getComputedStyle(el).letterSpacing;
        // 'normal' and '0px' both mean zero tracking; the page sets .06em on body, so
        // 'normal' here is the browser's zero (not inherited) — accept either.
        if (ls !== '0px' && ls !== 'normal') bad.push('ls:' + t + '=' + ls);
      });
      // any function name still floating outside .fname in visible text?
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const leaked = {};
      const leakCtx = [];
      let node;
      while ((node = walker.nextNode())) {
        const el = node.parentElement;
        if (!el || el.closest('script,style,noscript,.fname')) continue;
        const t = node.nodeValue || '';
        // only text that actually carries non-zero tracking can "spread" a function name;
        // SVG <text> (no tracking) and .fname (0) are already tight.
        const ls = getComputedStyle(el).letterSpacing;
        if (ls === '0px' || ls === 'normal') continue;
        names.forEach(n => {
          const re = new RegExp('(?<![A-Za-z\\u0370-\\u03ff])' + n + '(?![A-Za-z\\u0370-\\u03ff])', 'g');
          const m = t.match(re);
          if (m) {
            leaked[n] = (leaked[n] || 0) + m.length;
            if (leakCtx.length < 12) leakCtx.push(n + ' | ' + t.trim().slice(0, 70) + ' | ' + el.tagName + '.' + (typeof el.className === 'string' ? el.className : ''));
          }
        });
      }
      return { total: fnames.length, bad: bad.slice(0, 10), badN: bad.length, leaked, leakCtx, sample: fnames.slice(0, 6).map(e => e.textContent) };
    });
    console.log(url.split('/').pop(), JSON.stringify({ total: r.total, badN: r.badN, bad: r.bad, leaked: r.leaked, sample: r.sample }));
    if (r.leakCtx) r.leakCtx.forEach(x => console.log('   leak:', x));
    bad += r.badN + Object.values(r.leaked).reduce((a, n) => a + n, 0);
    await p.close();
  }
  await b.close();
  console.log('problems:', bad);
  process.exit(bad ? 1 : 0);
})();
