#!/usr/bin/env node
/** Figure check for the 数字电路 知识点手册: images loaded, inside their topic, clickable link, no page errors. */
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');
const { pathToFileURL } = require('url');
const OUTDIR = process.env.COURSE_OUT || 'D:/学习资料/数字电路与逻辑设计';
const NAME = process.env.COURSE_NAME || '数字电路与逻辑设计';
const ROOT = process.env.COURSE_ROOT || 'D:/inner class/_shuzi';

(async () => {
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true, args: ['--no-sandbox', '--disable-gpu'],
  });
  const p = await b.newPage({ viewport: { width: 1440, height: 960 } });
  const errs = [];
  p.on('pageerror', e => errs.push(String(e).slice(0, 200)));
  await p.goto(pathToFileURL(OUTDIR + '/' + NAME + '-知识点手册.html').href);
  await p.waitForTimeout(1500);

  // scroll through so loading=lazy images decode
  await p.evaluate(async () => {
    const step = 900;
    for (let y = 0; y < document.body.scrollHeight; y += step) {
      window.scrollTo(0, y);
      await new Promise(r => setTimeout(r, 60));
    }
    window.scrollTo(0, 0);
  });
  await p.waitForTimeout(800);

  const r = await p.evaluate(() => {
    const imgs = [...document.querySelectorAll('.fig img')];
    const broken = imgs.filter(i => !i.complete || i.naturalWidth === 0).length;
    const outside = [];
    for (const fig of document.querySelectorAll('.fig')) {
      const topic = fig.closest('.topic');
      const fr = fig.getBoundingClientRect();
      const tr = topic.getBoundingClientRect();
      if (fr.left < tr.left - 2 || fr.right > tr.right + 2) outside.push(fig.querySelector('.fig-pg')?.textContent);
      if (fig.scrollWidth > fig.clientWidth + 2) outside.push('img-wide:' + fig.querySelector('.fig-pg')?.textContent);
    }
    return {
      figs: imgs.length,
      broken,
      outside,
      figsBlocks: document.querySelectorAll('.figs').length,
      links: document.querySelectorAll('.fig-link').length,
      topicsWithFigs: [...new Set([...document.querySelectorAll('.fig')].map(f => f.closest('.topic').id))].length,
      firstHref: document.querySelector('.fig-link')?.getAttribute('href'),
      docScrollW: document.documentElement.scrollWidth,
      docClientW: document.documentElement.clientWidth,
    };
  });
  console.log(JSON.stringify(r), 'errs', errs.length);
  await p.evaluate(() => { const t = document.querySelector('.topic'); if (t) location.hash = '#' + t.id; });
  await p.waitForTimeout(600);
  await p.screenshot({ path: ROOT + '/shot-figs.png' });
  await b.close();
  process.exit(!errs.length && r.broken === 0 && r.outside.length === 0 && r.figs > 0 ? 0 : 1);
})();
