// Playoff Machine (Playoffs tab) and Injury impact (News tab): lazy loading, picks, seeds vs. the engine, sharing, filters,
// links and failures, on desktop and phone. Run: (cd docs && python3 -m http.server 8765) & node scripts/test_december.js
const { chromium, devices } = require('playwright');
const path = require('path'), fs = require('fs'), vm = require('vm');
const URL = process.argv[2] || 'http://localhost:8765/';
const rd = (f) => JSON.parse(fs.readFileSync(path.resolve(__dirname, '../data/' + f), 'utf8'));
const SITE = rd('site_data.json'), INJ = rd('injury_impact.json');
const DIVS = {
  'AFC East': ['BUF', 'MIA', 'NE', 'NYJ'], 'AFC North': ['BAL', 'CIN', 'CLE', 'PIT'], 'AFC South': ['HOU', 'IND', 'JAX', 'TEN'], 'AFC West': ['DEN', 'KC', 'LV', 'LAC'],
  'NFC East': ['DAL', 'NYG', 'PHI', 'WAS'], 'NFC North': ['CHI', 'DET', 'GB', 'MIN'], 'NFC South': ['ATL', 'CAR', 'NO', 'TB'], 'NFC West': ['ARI', 'LA', 'SF', 'SEA'],
};
const ctx = { games: [], prefs: { get: () => ({}), set() {} }, gameById: () => null, window: {}, console };
vm.createContext(ctx); vm.runInContext(fs.readFileSync(path.resolve(__dirname, '../src/machine.js'), 'utf8'), ctx);
const engine = ctx.window.PP_MACHINE.standings;
const done = SITE.games.filter((g) => g.hs != null), open = SITE.games.filter((g) => g.hs == null);
const results = (pick) => [...done.map((g) => ({ a: g.a, h: g.h, r: g.hs > g.as ? 'h' : g.as > g.hs ? 'a' : 't' })), ...open.filter((g) => pick(g)).map((g) => ({ a: g.a, h: g.h, r: pick(g) }))];
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; process.exitCode = 1; } console.log((c ? 'PASS ' : 'FAIL ') + m); };

(async () => {
  const b = await chromium.launch();
  for (const [label, dev] of [['desktop', { viewport: { width: 1280, height: 900 } }], ['phone', { ...devices['iPhone 13'] }]]) {
    console.log('\n===== ' + label + ' =====');
    const c = await b.newContext({ ...dev, permissions: ['clipboard-read', 'clipboard-write'] }); const p = await c.newPage();
    const errs = [], got = [];
    p.on('pageerror', (e) => errs.push(e.message));
    await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await p.route(/\/(machine|injuries|play)\.js|\/data\/[a-z_]+\.json/, (r) => { got.push(r.request().url().replace(/^.*\/(data\/)?/, '').replace(/\?.*/, '')); return r.continue(); });
    const go = async (hash) => { await p.goto(URL + '?t=' + Math.random().toString(36).slice(2) + hash); await p.waitForTimeout(700); };
    const copied = async (sel) => { await p.evaluate(() => navigator.clipboard.writeText('')); await p.click(sel); await p.waitForTimeout(250); return p.evaluate(() => navigator.clipboard.readText()); };
    const seeds = (cf) => p.$$eval('.mconf', (els, cf) => { const e = els.find((x) => x.querySelector('h3').textContent === cf); return [...e.querySelectorAll('.mseeds:first-of-type .mseed .abbr')].map((a) => a.textContent); }, cf);
    const noOverflow = async (what) => ok(await p.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth + 1), what + ': no sideways scrolling');

    // ---------- lazy loading ----------
    await go('#week');
    ok(!got.some((f) => /machine|injur/.test(f)), 'Games loads neither module (' + (got.join(', ') || 'nothing lazy') + ')');
    got.length = 0;
    await go('#machine');
    ok(got.join() === 'machine.js', '#machine fetches only machine.js (' + got.join(', ') + ')');
    ok(await p.evaluate(() => sim === null), 'the 5,000-season simulation doesn’t run for the machine');
    const RATING = await p.evaluate(() => RATING);
    ok(await p.$eval('.sheet a[href="#machine"]', (a) => a.getAttribute('aria-current') === 'page') && !(await p.$eval('.sheet a[href="#playoffs"]', (a) => a.getAttribute('aria-current'))), 'More menu marks Playoff Machine, not Playoffs');

    // ---------- seeds match the engine ----------
    let R = engine(results(() => null), DIVS, RATING);
    ok((await seeds('AFC')).join() === R.conf.AFC.seeds.join() && (await seeds('NFC')).join() === R.conf.NFC.seeds.join(), 'no picks: seeds are today’s standings (AFC ' + R.conf.AFC.seeds.join(' ') + ')');
    const wk1 = await p.$$eval('.mplist .mprow', (r) => r.length);
    const first = open.filter((g) => g.wk === Math.min(...open.map((x) => x.wk))).sort((a, x) => (a.day + a.time).localeCompare(x.day + x.time));
    ok(wk1 === first.length, 'Week ' + first[0].wk + ' lists its ' + first.length + ' games');
    const shownFirst = await p.$eval('.mplist .mprow [data-mm]', (x) => x.dataset.mm);
    ok(shownFirst === first[0].id, 'games run in kickoff order (' + shownFirst + ' first)');
    // one pick
    const g0 = first[0];
    await p.click('[data-mm="' + g0.id + '"][data-side="a"]'); await p.waitForTimeout(150);
    ok((await p.evaluate(() => JSON.parse(localStorage.getItem('gm:machine'))))[g0.id] === 'a' && (await p.textContent('#mpick .panel-head .muted')).includes('1 of ' + open.length), 'tapping ' + g0.a + ' saves the pick (1 of ' + open.length + ')');
    R = engine(results((g) => (g.id === g0.id ? 'a' : null)), DIVS, RATING);
    ok((await seeds('AFC')).join() === R.conf.AFC.seeds.join() && (await seeds('NFC')).join() === R.conf.NFC.seeds.join(), 'seeds recalculate instantly after a pick');
    await p.click('[data-mm="' + g0.id + '"][data-side="a"]'); await p.waitForTimeout(150);
    ok(!(await p.evaluate(() => JSON.parse(localStorage.getItem('gm:machine'))))[g0.id], 'tapping it again clears it');
    // fills
    await p.click('[data-mfill="model"]'); await p.waitForTimeout(250);
    R = engine(results((g) => (g.p >= 0.5 ? 'h' : 'a')), DIVS, RATING);
    const afcM = await seeds('AFC'), nfcM = await seeds('NFC');
    ok(afcM.join() === R.conf.AFC.seeds.join() && nfcM.join() === R.conf.NFC.seeds.join(), 'Model favorites: every game picked; AFC ' + afcM.join(' ') + ' · NFC ' + nfcM.join(' '));
    const notesUI = await p.$$eval('.mnotes li', (l) => l.length);
    ok(notesUI === R.notes.filter((x) => x.kind === 'div' || x.seed <= 8).length, 'tiebreak notes listed (' + notesUI + ')');
    const recUI = await p.$$eval('.mconf .mseed .mrec', (x) => x[0].textContent);
    const w0 = R.S[R.conf.AFC.seeds[0]].all;
    ok(recUI === w0.w + '-' + w0.l + (w0.t ? '-' + w0.t : ''), 'records include the picks (AFC 1 seed ' + recUI + ')');
    await p.click('[data-mfill="home"]'); await p.waitForTimeout(250);
    R = engine(results(() => 'h'), DIVS, RATING);
    ok((await seeds('NFC')).join() === R.conf.NFC.seeds.join(), 'Home teams fill: NFC ' + R.conf.NFC.seeds.join(' '));
    // share + restore
    await p.click('[data-mfill="model"]'); await p.waitForTimeout(200);
    const mine = await p.evaluate(() => localStorage.getItem('gm:machine'));
    const sh = await copied('[data-share="machine"]');
    const link = (sh.match(/https?:\S+#machine\?p=\S+/) || [''])[0];
    ok(sh.includes('AFC: 1 ' + afcM[0] + ', 2 ' + afcM[1]) && sh.includes('NFC: 1 ' + nfcM[0]) && !!link, 'Share my bracket copies the seeds + a link: ' + sh.split('\n')[1].slice(0, 70) + '…');
    ok(link.length < 120, 'the bracket link is short (' + link.length + ' chars)');
    await p.click('[data-mfill="reset"]'); await p.waitForTimeout(150);
    ok((await p.textContent('#mpick .panel-head .muted')).startsWith('0 of'), 'Reset clears every pick');
    const c2 = await b.newContext(dev); const q = await c2.newPage();
    await q.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await q.goto(URL + '?s=1' + link.slice(link.indexOf('#'))); await q.waitForTimeout(900);
    ok((await q.evaluate(() => localStorage.getItem('gm:machine'))) === mine, 'opening the link in another browser loads the same ' + open.length + ' picks');
    ok((await q.evaluate(() => location.hash)) === '#machine' && (await q.textContent('#toast')).includes('Loaded a shared bracket'), 'the code leaves the address bar and a toast confirms');
    ok((await q.$$eval('.mconf', (els) => [...els[0].querySelectorAll('.mseeds:first-of-type .abbr')].map((a) => a.textContent))).join() === afcM.join(), 'and shows the same AFC seeds');
    await q.goto(URL + '?s=2#machine?p=zz.!!'); await q.waitForTimeout(800);
    ok((await q.textContent('#toast')).includes('didn’t work'), 'a broken link says so and changes nothing');
    await c2.close();
    // week tabs, standings
    const weeks = [...new Set(open.map((g) => g.wk))].sort((a, x) => a - x);
    await p.click('[data-mwk="' + weeks[weeks.length - 1] + '"]'); await p.waitForTimeout(150);
    ok(await p.$$eval('.mplist .mprow', (r) => r.length) === open.filter((g) => g.wk === weeks[weeks.length - 1]).length, 'Week ' + weeks[weeks.length - 1] + ' tab lists that week');
    await p.click('.mstand summary'); await p.waitForTimeout(100);
    ok(await p.$$eval('.mst', (t) => t.length) === 4 && await p.isVisible('.mst'), 'Division standings open with the AFC’s 4 divisions');
    await p.click('[data-mconf="NFC"]'); await p.waitForTimeout(150);
    ok((await p.textContent('.mstgrid')).includes('NFC North') && await p.$eval('.mstand', (d) => d.open), 'switching to NFC keeps the standings open');
    await noOverflow('Playoff Machine');
    // odds mode still works
    await p.click('[data-pomode="odds"]'); await p.waitForTimeout(1600);
    ok((await p.textContent('#view-playoffs h2')).includes('Playoff Odds') && (await p.evaluate(() => location.hash)) === '#playoffs' && await p.evaluate(() => sim !== null), 'Playoff odds tab still runs the simulation');
    await go('#playoffs');
    ok((await p.textContent('#view-playoffs h2')).includes('Playoff Odds'), '#playoffs opens the odds, #machine the machine');

    // ---------- Injury impact ----------
    got.length = 0;
    await go('#injuries');
    ok(got.sort().join() === 'injuries.js,injury_impact.json' || got.sort().join() === 'injuries.js,injuries.json', 'Injury impact loads its module + data only (' + got.join(', ') + ')');
    ok(!got.includes('news_items.json'), 'headlines aren’t fetched for the injury view');
    const rows = await p.$$eval('.ijrow', (r) => r.length);
    ok(rows === Math.min(25, INJ.rows.length), 'lists ' + rows + ' of ' + INJ.rows.length + ' injured regulars');
    const pts = await p.$$eval('.ijrow .ijpts b', (x) => x.map((e) => Math.abs(parseFloat(e.textContent.replace('−', '-')))));
    ok(pts.every((v, i) => i === 0 || v <= pts[i - 1] + 1e-9), 'sorted by biggest swing first (' + pts.slice(0, 4).join(', ') + ' …)');
    const r0 = INJ.rows[0];
    const t0 = await p.$eval('.ijrow', (x) => x.textContent);
    ok(t0.includes(r0.name) && t0.includes(Math.abs(r0.pts).toFixed(1)) && (!r0.backup || t0.includes(r0.backup.name)), 'top row: ' + r0.name + ' (' + r0.pos + ', ' + r0.team + ') −' + r0.pts.toFixed(1) + ', backup ' + (r0.backup || {}).name);
    ok(await p.$$eval('.ijrow', (r) => r.every((x) => x.querySelector('.ijwho b') && x.querySelectorAll('.ijcell').length === 2)), 'every row shows the player, who steps in and the fantasy angle');
    ok(await p.$$eval('.ijcell .ppos', (x) => x.every((e) => e.getBoundingClientRect().width < 60)), 'position badges stay compact');
    if (INJ.rows.length > 25) { await p.click('#ij-more'); await p.waitForTimeout(150); ok(await p.$$eval('.ijrow', (r) => r.length) === INJ.rows.length, 'Show all lists every row'); }
    await p.click('[data-ijpos="QB"]'); await p.waitForTimeout(120);
    const qbRows = await p.$$eval('.ijrow .ijwho .ppos', (x) => x.map((e) => e.textContent));
    ok(qbRows.length === INJ.rows.filter((r) => r.pos === 'QB').length && qbRows.every((x) => x === 'QB'), 'QB filter (' + qbRows.length + ')');
    await p.click('[data-ijpos="ALL"]'); await p.click('[data-ijst="Q"]'); await p.waitForTimeout(120);
    ok(await p.$$eval('.ijrow', (r) => r.length) === INJ.rows.filter((r) => !r.counted).length, 'Questionable filter (' + INJ.rows.filter((r) => !r.counted).length + ')');
    await p.click('[data-ijst="ALL"]'); await p.waitForTimeout(100);
    await p.selectOption('#news-team', r0.team); await p.waitForTimeout(150);
    ok(await p.$$eval('.ijrow', (r) => r.length) === INJ.rows.filter((r) => r.team === r0.team || r.opp === r0.team).length, 'team filter (' + r0.team + ' and its opponent)');
    await p.selectOption('#news-team', 'ALL'); await p.click('[data-ijsort="game"]'); await p.waitForTimeout(150);
    const firstGame = INJ.games.find((x) => INJ.rows.some((r) => r.game === x.id));
    ok((await p.$eval('.ijrow', (x) => x.textContent)).includes(INJ.rows.filter((r) => r.game === firstGame.id).sort((a, x) => x.pts - a.pts)[0].name), 'By game puts the most-affected game first (' + firstGame.a + ' @ ' + firstGame.h + ')');
    if (INJ.games.some((x) => Math.abs(x.net) >= 0.3)) ok(await p.$$eval('.ijgames li', (l) => l.length) > 0, 'Games the injuries move most strip');
    await noOverflow('Injury impact');
    await p.click('[data-nmode="news"]'); await p.waitForTimeout(800);
    ok(await p.isVisible('#nw-head') && (await p.evaluate(() => location.hash)) === '#news', 'Headlines & QBs switches back (and loads headlines)');
    // links in
    await go('#fantasy');
    await p.click('#view-fantasy a.injlink'); await p.waitForTimeout(700);
    ok((await p.evaluate(() => location.hash)) === '#injuries' && await p.isVisible('.ijlist'), 'Fantasy links to Injury impact');
    await go('#betting');
    ok(await p.$('#view-betting a.injlink[href="#injuries"]') !== null, 'Betting links to Injury impact');

    // ---------- failures ----------
    const c3 = await b.newContext(dev); const f = await c3.newPage(); const e3 = [];
    f.on('pageerror', (e) => e3.push(e.message));
    let blk = /machine\.js|injuries\.js/;
    await f.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await f.route(/machine\.js|injuries\.js/, (r) => (blk && blk.test(r.request().url()) ? r.abort() : r.continue()));
    await f.goto(URL + '?f=1#machine'); await f.waitForTimeout(700);
    ok((await f.textContent('.lzfail')).includes('Playoff Machine'), 'machine.js unreachable: a retry, not a broken tab');
    await f.goto(URL + '?f=2#injuries'); await f.waitForTimeout(700);
    ok((await f.textContent('.lzfail')).includes('injury impact'), 'injuries.js unreachable: a retry');
    blk = null; await f.click('.lzfail button'); await f.waitForTimeout(800);
    ok(await f.isVisible('.ijlist'), 'Try again works once the network is back');
    ok(!e3.length, 'no script errors on the failure path' + (e3.length ? ': ' + e3.join(' | ') : ''));
    await c3.close();
    ok(!errs.length, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
    await c.close();
  }
  await b.close();
  console.log('\n' + pass + ' passed, ' + fail + ' failed');
})();
