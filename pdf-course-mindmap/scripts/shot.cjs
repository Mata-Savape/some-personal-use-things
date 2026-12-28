const path = require('path');
const fs = require('fs');
const NM = 'C:/Users/38406/.dsh/profiles/desktop/node_modules';
const { chromium } = require(NM + '/playwright-core');

(async () => {
  const url = process.argv[2];
  const out = process.argv[3];
  const width = parseInt(process.argv[4] || '1280', 10);
  const full = process.argv[5] !== 'viewport';
  const browser = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    args: ['--no-sandbox', '--disable-gpu'],
  });
  const page = await browser.newPage({ viewport: { width, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  await page.goto(url, { waitUntil: 'load', timeout: 30000 }).catch(e => errors.push('goto: ' + e.message));
  await page.waitForTimeout(1200);
  const info = await page.evaluate(() => ({
    title: document.title,
    h: document.documentElement.scrollHeight,
    topics: document.querySelectorAll('.topic').length,
    nodes: document.querySelectorAll('.node').length,
    chapters: document.querySelectorAll('.chapter').length,
    chaptersVisible: [...document.querySelectorAll('.chapter')].filter(c => !c.hidden && c.offsetParent !== null).length,
    index: (window.DATA && window.DATA.index && window.DATA.index.length) || document.querySelectorAll('.chapter-btn').length,
    bg: getComputedStyle(document.body).backgroundColor,
  }));
  console.log(JSON.stringify({ info, errors }, null, 2));
  await page.screenshot({ path: out, fullPage: full });
  await browser.close();
})();
