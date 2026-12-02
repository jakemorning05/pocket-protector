// Player Impact Ratings on the site: Stats leaderboard, Top 5 share, Games strips, deep link, lazy loading and failures.
// Run: (cd docs && python3 -m http.server 8765) & node scripts/test_impact.js
const { chromium, devices } = require('playwright');
const path = require('path'), fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8765/';
const IMP = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../data/player_impact.json'), 'utf8'));
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; process.exitCode = 1; } console.log((c ? 'PASS ' : 'FAIL ') + m); };

(async () => {
  const b = await chromium.launch();
  const open = async (opts, hash, block) => {
    const ctx = await b.newContext({ ...opts, permissions: ['clipboard-read', 'clipboard-write'] }); const p = await ctx.newPage();
    const errs = [], got = []; p.on('pageerror', (e) => errs.push(e.message));
    await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await p.route(/\/data\/impact/, (r) => { got.push(r.request().url().replace(/^.*\/data\//, '').replace(/\?.*/, '')); return block && block.test(r.request().url()) ? r.abort() : r.continue(); });
    await p.goto(URL + '?t=' + Math.random().toString(36).slice(2) + hash); await p.waitForTimeout(700);
    return { ctx, p, errs, got };
  };

  // ---------- Stats: leaderboard, filters, Top 5 + share ----------
  let s = await open({ viewport: { width: 1280, height: 900 } }, '#stats');
  let { p } = s;
  ok(s.got.join() === 'impact.json', 'Stats opens on Player Impact and loads impact.json only (' + s.got.join() + ')');
  const wk = String(IMP.thru);
  const t5 = await p.$$eval('.top5 .t5 li', (li) => li.map((x) => x.innerText.replace(/\s+/g, ' ')));
  ok(t5.length === 5, 'Week ' + wk + ' Top 5 shows 5 players: ' + t5.map((x) => x.split(' ').slice(1, 3).join(' ')).join(', '));
  const top = IMP.weeks[wk].slice().sort((a, c) => (c[4] + c[5] / 10) - (a[4] + a[5] / 10))[0];
  ok(t5[0].includes(IMP.players[top[0]][0]), 'Top 5 is ordered by value added (EPA + 10×WPA): #1 ' + IMP.players[top[0]][0]);
  await p.click('[data-share="impact"]'); await p.waitForTimeout(250);
  const clip = await p.evaluate(() => navigator.clipboard.readText());
  ok(clip.startsWith('Week ' + wk + ' Impact Top 5') && clip.split('\n').filter((l) => /^\d\. /.test(l)).length === 5 && clip.trim().endsWith('pocketprotector.live/#impact'), 'Share copies the Top 5 with a #impact link');
  const n0 = await p.$$eval('#view-stats .irow', (r) => r.length);
  ok(n0 === 25 && await p.isVisible('#imp-more'), 'week board shows 25 rows with a Show all button');
  await p.click('#imp-more'); await p.waitForTimeout(150);
  ok(await p.$$eval('#view-stats .irow', (r) => r.length) === IMP.weeks[wk].length, 'Show all lists every rated player (' + IMP.weeks[wk].length + ')');
  await p.click('[data-ipos="QB"]'); await p.waitForTimeout(150);
  const qbs = await p.$$eval('#view-stats .irow .ppos', (x) => x.map((e) => e.textContent.split(' ')[0]));
  ok(qbs.length > 10 && qbs.every((x) => x === 'QB'), 'QB filter shows only quarterbacks (' + qbs.length + ')');
  const ratings = await p.$$eval('#view-stats .irow .irb', (x) => x.map((e) => +e.textContent));
  ok(ratings.every((v, i) => i === 0 || v <= ratings[i - 1]) && ratings.every((v) => v >= 0 && v <= 100), 'ratings are 0–100 and sorted high to low');
  await p.click('[data-ipos="DEF"]'); await p.waitForTimeout(150);
  ok((await p.$$eval('#view-stats .irow .ppos', (x) => x.map((e) => e.textContent.split(' ')[0]))).every((x) => ['DL', 'LB', 'DB'].includes(x)), 'DEF filter shows only defenders');
  await p.selectOption('#imp-wk', String(IMP.thru - 3)); await p.waitForTimeout(150);
  ok((await p.textContent('#view-stats .top5 h3')).includes('Week ' + (IMP.thru - 3)) && (await p.textContent('#view-stats .ilist').catch(() => '')).length > 0, 'week picker switches the Top 5 and board to Week ' + (IMP.thru - 3));
  await p.click('[data-ipos="ALL"]'); await p.click('[data-imode="season"]'); await p.waitForTimeout(150);
  const mm = await p.$$eval('#view-stats .impmm .panel', (x) => x.map((e) => e.querySelectorAll('li').length));
  ok(mm.length === 2 && mm[0] > 0 && mm[1] > 0, 'Season view shows Buy low and Sell high lists (' + mm.join(' / ') + ')');
  await p.click('#imp-flags'); await p.waitForTimeout(150);
  const flags = await p.$$eval('#view-stats .irow', (r) => r.map((x) => !!x.querySelector('.impflag')));
  ok(flags.length > 5 && flags.every(Boolean), 'Buy / sell only keeps flagged players (' + flags.length + ')');
  await p.click('#imp-flags');
  ok(s.got.filter((x) => x === 'impact.json').length === 1, 'impact.json fetched once, however many filters are used');
  await p.reload(); await p.waitForTimeout(600);
  ok(await p.evaluate(() => impMode === 'season' && document.querySelector('[data-imode="season"]').getAttribute('aria-pressed') === 'true'), 'Week/Season choice is remembered');
  await p.click('[data-smode="teams"]'); await p.waitForTimeout(150);
  ok(await p.isVisible('#stat-sel') && await p.$$eval('#view-stats tr[data-team]', (r) => r.length) === 32, 'Team stats view still works (32 teams)');
  await p.click('[data-smode="impact"]'); await p.waitForTimeout(150);
  ok(await p.isVisible('.top5'), 'switch back to Player Impact');
  ok(s.errs.length === 0, 'no page errors (Stats): ' + s.errs.join(' | '));
  await s.ctx.close();

  // ---------- #impact deep link on a phone, with My roster ----------
  s = await open(devices['iPhone 13'], '#fantasy');
  const pid = IMP.season_rows[0][0];
  await s.p.evaluate((pid) => { const r = FAN.games.find((x) => x.id === pid); localStorage.setItem('gm:myRoster', JSON.stringify(r ? [{ id: pid, name: r.name, team: r.team, pos: r.pos }] : [])); localStorage.setItem('gm:statMode', '"teams"'); }, pid);
  await s.p.goto(URL + '?d=1#impact'); await s.p.waitForTimeout(700);
  ok(await s.p.evaluate(() => location.hash === '#stats' && statMode === 'impact' && !!document.querySelector('.top5')), '#impact opens Stats on Player Impact (even if Team stats was last used)');
  ok(await s.p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 0, 'phone: Impact view fits the screen');
  await s.p.screenshot({ path: path.join(require('os').tmpdir(), 'impact_phone.png') });
  ok(s.errs.length === 0, 'no page errors (phone deep link): ' + s.errs.join(' | '));
  await s.ctx.close();

  // ---------- Games: Top performers on finished cards, loaded only when finals are on screen ----------
  s = await open({ viewport: { width: 1280, height: 900 } }, '#week');
  const curDone = await s.p.evaluate(() => document.querySelectorAll('#view-week .game.done').length);
  ok(curDone > 0 || s.got.length === 0, 'current week with no finals: no impact request (' + s.got.join() + ')');
  await s.p.click('#wk-prev'); await s.p.waitForTimeout(600);
  const strips = await s.p.$$eval('#view-week .game.done', (cs) => cs.map((c) => [c.id.slice(2), c.querySelectorAll('.perf-row').length, !!c.querySelector('.impd')]));
  ok(strips.length > 10 && strips.every(([, n, d]) => n === 3 && d), 'every finished card shows 3 top performers + Impact details (' + strips.length + ' games)');
  const [gid] = strips[0], want = IMP.games[gid].top.map((e) => e[1].split(' ').slice(-1)[0]);
  const have = await s.p.$eval('#g-' + gid + ' .perf', (e) => e.innerText);
  ok(want.every((n) => have.includes(n)) && /[+−]\d+\.\d EPA/.test(have) && /% WP/.test(have), 'strip matches the data: ' + want.join(', ') + ' with EPA and WP');
  ok(s.got.filter((x) => x === 'impact_games.json').length === 1, 'impact_games.json loaded once');
  await s.p.click('#wk-prev'); await s.p.waitForTimeout(300);
  ok(s.got.filter((x) => x === 'impact_games.json').length === 1 && await s.p.$$eval('#view-week .game.done .perf', (x) => x.length) > 10, 'older weeks paint from the cache');
  const dudGame = Object.entries(IMP.games).find(([id, x]) => x.dud && id.startsWith('2026_' + String(IMP.thru - 1).padStart(2, '0')));
  ok(s.errs.length === 0, 'no page errors (Games): ' + s.errs.join(' | '));
  await s.ctx.close();
  if (dudGame) {
    s = await open({ viewport: { width: 1280, height: 900 } }, '#week');
    await s.p.click('#wk-prev'); await s.p.click('#wk-prev'); await s.p.waitForTimeout(600);
    await s.p.click('#g-' + dudGame[0] + ' details.gmore > summary'); await s.p.waitForTimeout(150);
    ok((await s.p.$eval('#g-' + dudGame[0] + ' .impd', (e) => e.innerText)).includes('rough day') && (await s.p.$eval('#g-' + dudGame[0] + ' .impd', (e) => e.innerText)).includes(dudGame[1].dud[1]), 'Details shows the biggest dud: ' + dudGame[1].dud[1] + ' (' + dudGame[1].dud[4] + ')');
    await s.ctx.close();
  }

  // ---------- failures: no data file -> Stats offers a retry, Games cards stay as they were ----------
  s = await open({ viewport: { width: 1280, height: 900 } }, '#stats', /impact\.json/);
  ok(await s.p.isVisible('#view-stats .lzfail button') && await s.p.isVisible('[data-smode="teams"]'), 'impact.json unreachable: retry button, Team stats still one tap away');
  await s.p.unroute(/\/data\/impact/); await s.p.click('#view-stats .lzfail button'); await s.p.waitForTimeout(500);
  ok(await s.p.isVisible('.top5'), 'Try again loads the leaderboard');
  ok(s.errs.length === 0, 'no page errors (Stats failure): ' + s.errs.join(' | '));
  await s.ctx.close();
  s = await open({ viewport: { width: 1280, height: 900 } }, '#week', /impact_games/);
  await s.p.click('#wk-prev'); await s.p.waitForTimeout(500);
  ok(await s.p.$$eval('#view-week .game.done', (x) => x.length) > 10 && await s.p.$$eval('#view-week .perf', (x) => x.length) === 0 && s.errs.length === 0, 'impact_games.json unreachable: finished cards unchanged, no errors');
  await s.ctx.close();

  // ---------- static game page + Claude preview ----------
  const gp = fs.readFileSync(path.resolve(__dirname, '../docs/games/' + fs.readdirSync(path.resolve(__dirname, '../docs/games')).find((f) => f.startsWith('week-' + IMP.thru + '-'))), 'utf8');
  ok(/<h2>Top performers<\/h2>/.test(gp) && /class="irb t-/.test(gp) && /#impact/.test(gp), 'static game page for a finished game has a Top performers table');
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); const pv = await ctx.newPage(); const perr = [];
  pv.on('pageerror', (e) => perr.push(e.message)); await pv.route(/^https?:\/\//, (r) => r.abort());
  await pv.goto('file://' + path.resolve(__dirname, '../pocket-protector.html') + '#stats'); await pv.waitForTimeout(600);
  ok(await pv.isVisible('.top5') && perr.length === 0, 'preview file: Impact leaderboard works from inline data');
  await ctx.close();
  await b.close();
  console.log(pass + ' passed, ' + fail + ' failed');
})();
