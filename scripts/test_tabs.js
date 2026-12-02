const { chromium, devices } = require('playwright');
const OUT = require('os').tmpdir() + '/';
const VIEWS = ['week', 'matchup', 'rankings', 'teams', 'playoffs', 'betting', 'parlays', 'college', 'draft', 'fantasy', 'pools', 'stats', 'news', 'model', 'about', 'play'];
(async () => {
  const b = await chromium.launch();
  for (const [label, opts] of [['desk', { viewport: { width: 1280, height: 900 } }], ['phone', devices['iPhone 13']]]) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage(); const errs = [];
    p.on('pageerror', e => errs.push('pageerror ' + e.message));
    p.on('console', m => { if (m.type() === 'error' && !/ERR_FAILED|net::/.test(m.text())) errs.push('console ' + m.text()); });
    await p.route(/^https?:\/\/(?!localhost)/, r => r.abort());
    await p.goto(process.argv[2] || 'http://localhost:8765/'); await p.waitForTimeout(800); if (errs.length) console.log(label, 'LOAD ERRORS', errs);
    for (const v of VIEWS) {
      const before = errs.length;
      const btn = await p.$(`[data-view="${v}"]`);
      if (btn && await btn.isVisible()) await btn.click(); else await p.evaluate(v => { location.hash = v; }, v);
      await p.waitForTimeout(500); await p.waitForFunction((v) => !document.querySelector('#view-' + v + ' .lzload'), v, { timeout: 15000 }).catch(() => {}); if (['rankings','playoffs','teams','draft'].includes(v)) await p.waitForTimeout(2500);
      const info = await p.evaluate(v => {
        const el = document.getElementById('view-' + v);
        const vis = el && el.offsetParent !== null;
        const txt = el ? el.innerText : '';
        const over = document.documentElement.scrollWidth - window.innerWidth;
        const wide = el ? [...el.querySelectorAll('*')].filter(x => { const r = x.getBoundingClientRect(); return r.width > 0 && r.right > window.innerWidth + 2 && getComputedStyle(x).position !== 'fixed' && !x.closest('[style*="overflow"], .scroll, .tablewrap, .tbl-wrap'); }).slice(0, 3).map(x => x.tagName + '.' + x.className + ' ' + Math.round(x.getBoundingClientRect().right)) : [];
        return { vis, len: txt.length, over, wide, nan: (txt.match(/NaN|undefined|null|Infinity/g) || []).length, head: txt.slice(0, 160).replace(/\s+/g, ' ') };
      }, v);
      console.log(label, v, JSON.stringify(info), errs.slice(before));
      await p.screenshot({ path: `${OUT}${label}-${v}.png`, fullPage: label === 'desk' ? false : false });
    }
    await ctx.close();
  }
  await b.close();
})();
