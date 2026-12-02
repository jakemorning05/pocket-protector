// Live-score checks for the Games tab with ESPN-shaped fake payloads and a fake game-day clock.
// Run: (cd docs && python3 -m http.server 8765) & node scripts/test_live.js
const { chromium, devices } = require('playwright');
const path = require('path'), fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8765/';
const SITE = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../data/site_data.json'), 'utf8'));
const kick = (g) => new Date(g.day + 'T' + (g.time || '13:00') + ':00' + (g.day < '2026-11-01' ? '-04:00' : '-05:00'));
const WK = Math.min(...SITE.games.filter((g) => g.hs == null).map((g) => g.wk));
const WEEK = SITE.games.filter((g) => g.wk === WK).sort((a, b) => kick(a) - kick(b));
const ESPN = { LA: 'LAR', WAS: 'WSH' };
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; process.exitCode = 1; } console.log((c ? 'PASS ' : 'FAIL ') + m); };

// one ESPN event for one of our games; st: {state, period, clock, name, detail, hs, as, poss: 'home'|'away', dd, red, last, wp}
function event(g, st, i) {
  const hid = String(100 + i), aid = String(200 + i), state = st.state || 'pre';
  const status = { clock: 0, displayClock: st.clock || '0:00', period: st.period || 0,
    type: { id: state === 'in' ? '2' : state === 'post' ? '3' : '1', name: st.name || (state === 'in' ? 'STATUS_IN_PROGRESS' : state === 'post' ? 'STATUS_FINAL' : 'STATUS_SCHEDULED'),
      state, completed: state === 'post', description: '', detail: st.detail || '', shortDetail: st.detail || (state === 'post' ? 'Final' : '') } };
  const comp = { id: 'E' + i, date: kick(g).toISOString().replace(/:00\.000Z$/, 'Z'), status,
    competitors: [{ id: hid, homeAway: 'home', team: { id: hid, abbreviation: ESPN[g.h] || g.h }, score: st.hs == null ? '0' : String(st.hs) },
      { id: aid, homeAway: 'away', team: { id: aid, abbreviation: ESPN[g.a] || g.a }, score: st.as == null ? '0' : String(st.as) }] };
  if (state === 'in') comp.situation = { downDistanceText: st.dd || '', isRedZone: !!st.red, possession: st.poss === 'home' ? hid : st.poss === 'away' ? aid : undefined,
    lastPlay: { id: 'P' + i, text: st.last || '', probability: st.wp == null ? undefined : { homeWinPercentage: st.wp, awayWinPercentage: 1 - st.wp, tiePercentage: 0 } } };
  return { id: 'E' + i, date: comp.date, shortName: (ESPN[g.a] || g.a) + ' @ ' + (ESPN[g.h] || g.h), competitions: [comp], status };
}
const board = (states, nested) => { const events = WEEK.map((g, i) => event(g, states[g.id] || { state: 'pre' }, i)); return nested ? { leagues: [{ events }] } : { leagues: [{ id: '28' }], week: { number: WK }, events }; };
const summary = (n) => ({ drives: { previous: [{ plays: Array.from({ length: n }, (_, k) => ({ id: 'd' + k, text: 'Play number ' + (k + 1) + ' <b>bold</b>', clock: { displayValue: (10 - k % 10) + ':00' }, period: { number: 3 }, start: { shortDownDistanceText: '1st & 10' }, scoringPlay: k === n - 1 })) }] },
  winprobability: [{ playId: 'x', homeWinPercentage: 0.5 }, { playId: 'y', homeWinPercentage: 0.37 }] });

(async () => {
  const b = await chromium.launch();
  const sunday1 = WEEK.find((g) => g.time === '13:00');           // a 1:00 PM game
  const early = WEEK.filter((g) => g.time === '13:00');
  const thu = WEEK[0];                                             // first game of the week (Thursday)
  const at = (g, mins) => new Date(+kick(g) + mins * 60e3);

  async function open(opts, time, handler, hash = '#week', corsBlock = false) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage();
    // what a browser does when a server doesn't allow cross-site reads: the request goes out, then fetch rejects with a TypeError
    if (corsBlock) await p.addInitScript(() => { const f = window.fetch; window.fetch = (u, o) => /espn\.com/.test(String(u)) ? f(u, o).then(() => { throw new TypeError('Failed to fetch'); }) : f(u, o); });
    const errs = []; p.on('pageerror', (e) => errs.push(e.message));
    const hits = { sb: 0, sum: 0 };
    await p.route(/^https?:\/\/(?!localhost|site\.api\.espn\.com)/, (r) => r.abort());
    await p.route(/site\.api\.espn\.com/, (r) => { const u = r.request().url(); const kind = /summary/.test(u) ? 'sum' : 'sb'; hits[kind]++; return handler(r, kind, u); });
    await p.clock.install({ time });
    await p.goto(URL + hash); await p.waitForTimeout(400);
    await p.clock.pauseAt(new Date(+time + 2000)); await p.waitForTimeout(300);
    return { ctx, p, errs, hits };
  }
  // advance the fake clock in steps, letting network replies land in between (a single long jump would skip them)
  const tick = async (p, ms, step = 5000) => { for (let t = 0; t < ms; t += step) { await p.clock.runFor(Math.min(step, ms - t)); await p.waitForTimeout(40); } };
  const json = (r, body, status = 200, cors = true) => r.fulfill({ status, contentType: 'application/json', headers: cors ? { 'access-control-allow-origin': '*' } : {}, body: typeof body === 'string' ? body : JSON.stringify(body) });
  const cardState = (p, id) => p.evaluate((id) => { const c = document.getElementById('g-' + id); if (!c) return null; const bar = c.querySelector('.livebar');
    return { live: c.classList.contains('is-live'), final: c.classList.contains('is-final'), bar: bar ? bar.innerText.replace(/\s+/g, ' ').trim() : '', scores: [...c.querySelectorAll('.tscore')].map((s) => s.textContent), ball: [...c.querySelectorAll('.team-row')].map((r) => r.classList.contains('has-ball')) }; }, id);

  // ---------- 1. Sunday, 1:00 games live: overlays, cadence, updates, play-by-play on expand ----------
  let states = {};
  early.forEach((g, i) => { states[g.id] = { state: 'in', period: 3, clock: '7:05', hs: 17, as: 14, poss: 'away', dd: '2nd & 2 at ' + (ESPN[g.h] || g.h) + ' 32', last: 'J.Doe pass short right to A.Wide to ' + g.h + ' 32 for 8 yards <script>alert(1)</script>', wp: 0.41 }; });
  const [g1, g2, g3, g4] = early;
  states[g2.id] = { state: 'in', period: 2, clock: '0:00', name: 'STATUS_HALFTIME', detail: 'Halftime', hs: 10, as: 3 };
  states[g3.id] = { ...states[g3.id], red: true, dd: '1st & Goal at ' + g3.h + ' 4', poss: 'away' };
  if (g4) states[g4.id] = { state: 'in', period: 5, clock: '6:12', hs: 20, as: 20, poss: 'home', dd: '3rd & 7 at ' + g4.a + ' 40', last: 'Overtime play' };
  let s = await open({ viewport: { width: 1280, height: 900 } }, at(sunday1, 95), (r, kind) => kind === 'sb' ? json(r, board(states)) : json(r, summary(8)));
  let { p, errs, hits } = s;
  ok(hits.sb === 1, 'one scoreboard request when the Games tab opens during games (' + hits.sb + ')');
  let st = await cardState(p, g1.id);
  ok(st.live && /^Live Q3 7:05 /i.test(st.bar) && st.bar.includes(g1.a + ' ball · 2nd & 2 at') && /Updated just now/.test(st.bar), 'live card: badge, quarter + clock, possession, down & distance, updated time — ' + st.bar.slice(0, 90));
  ok(st.scores[0] === '14' && st.scores[1] === '17' && st.ball[0] && !st.ball[1], 'live scores in the team rows + football icon on the team with the ball ' + JSON.stringify(st.scores));
  ok(st.bar.includes('<script>alert(1)</script>') && await p.evaluate(() => !document.querySelector('.livebar script')), 'play text is shown as text, never as HTML');
  ok(/Halftime/.test((await cardState(p, g2.id)).bar), 'halftime shows "Halftime"');
  ok(/red zone/.test((await cardState(p, g3.id)).bar) && await p.evaluate((id) => !!document.querySelector('#g-' + id + ' .lb-dd.red'), g3.id), 'red zone flagged');
  if (g4) ok(/^Live OT 6:12/i.test((await cardState(p, g4.id)).bar), 'overtime shows "OT 6:12"');
  const pre = WEEK.find((g) => g.time !== '13:00' && kick(g) > at(sunday1, 95));
  if (pre) ok(!(await cardState(p, pre.id)).bar, 'games not started yet keep the normal card');
  // cadence + live refresh without re-rendering
  await p.clock.runFor(12000); await p.waitForTimeout(50);
  ok(/Updated 1\ds ago/.test((await cardState(p, g1.id)).bar), '"Updated Xs ago" ticks: ' + (await cardState(p, g1.id)).bar.match(/Updated[^·]*/)[0]);
  await p.click('#g-' + g1.id + ' details.gmore > summary'); await p.waitForTimeout(150);
  ok(hits.sum === 1, 'opening a live card fetches its play-by-play once');
  const lsum = await p.evaluate((id) => { const b = document.querySelector('#g-' + id + ' .lsum'); return b && !b.hidden ? { text: b.innerText, plays: b.querySelectorAll('.lplays li').length, html: b.innerHTML } : null; }, g1.id);
  ok(lsum && lsum.plays === 5 && /Play number 8/.test(lsum.text.split('\n').slice(0, 8).join(' ')) && lsum.text.indexOf('Play number 8') < lsum.text.indexOf('Play number 7') && !/<b>/.test(lsum.html.replace(/&lt;b&gt;/g, '')), 'expanded card: last 5 plays, newest first, escaped');
  ok(lsum && /Live win chance \(ESPN\)/i.test(lsum.text) && lsum.text.includes(g1.a + ' 63%') && lsum.text.includes(g1.h + ' 37%'), 'expanded card: ESPN live win chance ' + (lsum && lsum.text.split('\n').slice(0, 2).join(' | ')));
  states[g1.id] = { ...states[g1.id], hs: 24, as: 14, poss: 'home', last: 'TOUCHDOWN! New play text', dd: '1st & 10 at ' + g1.h + ' 25' };
  await p.clock.runFor(14000); await p.waitForTimeout(150);
  ok(hits.sb === 2, 'second scoreboard request ~25 s later (' + hits.sb + ')');
  st = await cardState(p, g1.id);
  ok(st.scores[1] === '24' && st.bar.includes('TOUCHDOWN! New play text') && st.ball[1], 'card updates in place: new score, new last play, possession flips');
  ok(await p.evaluate((id) => document.querySelector('#g-' + id + ' details.gmore').open, g1.id), 'the opened card stays open through updates');
  await p.clock.runFor(25000); await p.waitForTimeout(150);
  ok(hits.sb === 3, 'keeps polling every 25 s while games are live (' + hits.sb + ')');
  ok(hits.sum === 2, 'opened live card refreshes its play-by-play with the polls, at most every 20 s (' + hits.sum + ')');
  // hidden browser tab: pause; visible again: refresh at once
  await p.evaluate(() => { Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
  await p.clock.runFor(120000); await p.waitForTimeout(50);
  ok(hits.sb === 3, 'no requests while the browser tab is hidden (' + hits.sb + ')');
  await p.evaluate(() => { Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
  await p.clock.runFor(100); await p.waitForTimeout(150);
  ok(hits.sb === 4, 'tab visible again: refreshes right away (' + hits.sb + ')');
  // leave the Games tab: stop; come back: refresh
  await p.evaluate(() => { location.hash = 'fantasy'; }); await p.waitForTimeout(100);
  await tick(p, 120000);
  ok(hits.sb === 4, 'no requests while on another tab (' + hits.sb + ')');
  await p.evaluate(() => { location.hash = 'week'; }); await p.waitForTimeout(100); await p.clock.runFor(100); await p.waitForTimeout(150);
  ok(hits.sb === 5 && (await cardState(p, g1.id)).live, 'back on Games: refreshes and repaints live cards');
  // all games over: stop polling
  for (const g of early) states[g.id] = { state: 'post', hs: 27, as: 20, detail: g === g4 ? 'Final/OT' : 'Final' };
  await p.clock.runFor(25000); await p.waitForTimeout(100);
  const n = hits.sb; st = await cardState(p, g1.id);
  ok(st.final && /^Final Final/i.test(st.bar) && st.scores.join('-') === '20-27', 'game over: card shows Final from ESPN with the final score ' + st.bar.slice(0, 40));
  const fakeNow = await p.evaluate(() => Date.now());
  const nextKick = WEEK.map(kick).filter((t) => +t > fakeNow).sort((a, b) => a - b)[0];
  if (nextKick) {
    await tick(p, +nextKick - fakeNow - 60e3, 60e3);
    ok(hits.sb === n, 'no live games: polling stops (0 requests in the ' + Math.round((+nextKick - fakeNow) / 60e3) + ' min before the next kickoff; got ' + (hits.sb - n) + ')');
    await tick(p, 90e3);
    ok(hits.sb === n + 1, 'one check right after the next kickoff (' + (hits.sb - n) + ')');
  } else {
    await tick(p, 3 * 3600e3, 60e3);
    ok(hits.sb === n, 'no live games and none left today: polling stops');
  }
  ok(errs.length === 0, 'no page errors (live run): ' + errs.join(' | '));
  await s.ctx.close();

  // ---------- 2. Thursday night, ESPN uses LAR/WSH codes; events nested under leagues ----------
  states = { [thu.id]: { state: 'in', period: 1, clock: '11:48', hs: 0, as: 7, poss: 'home', dd: '1st & 10 at ' + (ESPN[thu.h] || thu.h) + ' 25', last: 'Kickoff return' } };
  s = await open(devices['iPhone 13'], at(thu, 20), (r) => json(r, board(states, true)));
  st = await cardState(s.p, thu.id);
  ok(st.live && st.scores.join('-') === '7-0', 'ESPN team codes (' + (ESPN[thu.a] || thu.a) + ' @ ' + (ESPN[thu.h] || thu.h) + ') match our ' + thu.a + ' @ ' + thu.h + ' card; nested payload parsed');
  ok(await s.p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 0, 'phone: live card fits the screen');
  await s.p.evaluate((id) => document.getElementById('g-' + id).scrollIntoView({ block: 'center' }), thu.id); await s.p.waitForTimeout(100);
  await s.p.screenshot({ path: path.join(require('os').tmpdir(), 'live_phone.png') });
  ok(s.errs.length === 0, 'no page errors (Thursday, phone): ' + s.errs.join(' | '));
  await s.ctx.close();

  // ---------- 3. no games on: never calls ESPN; before kickoff: one call right after kickoff ----------
  s = await open({ viewport: { width: 1280, height: 900 } }, new Date(+kick(thu) - 30 * 3600e3), (r) => json(r, board({})));
  await tick(s.p, 3 * 3600e3, 60e3);
  ok(s.hits.sb === 0, 'a day before the week starts: zero ESPN requests over 3 hours');
  await s.ctx.close();
  s = await open({ viewport: { width: 1280, height: 900 } }, at(thu, -40), (r) => json(r, board({ [thu.id]: { state: 'in', period: 1, clock: '14:55', hs: 0, as: 0 } })));
  await tick(s.p, 30 * 60e3, 60e3);
  ok(s.hits.sb === 0, '40 min before kickoff: no requests yet');
  await tick(s.p, 10 * 60e3 + 20000, 5000);
  ok(s.hits.sb === 1 && (await cardState(s.p, thu.id)).live, 'one request right after kickoff, then live');
  await s.ctx.close();

  // ---------- 4. failures: CORS block, rate limit, junk, network error, summary down ----------
  for (const [label, handler] of [
    ['blocked by CORS', 'cors'],
    ['rate-limited (429)', (r) => json(r, '{"error":"too many"}', 429)],
    ['junk response', (r) => r.fulfill({ status: 200, headers: { 'access-control-allow-origin': '*' }, contentType: 'text/html', body: '<html>oops</html>' })],
    ['network error', (r) => r.abort('failed')],
  ]) {
    states = { [thu.id]: { state: 'in', period: 2, clock: '3:00', hs: 3, as: 3 } };
    s = await open({ viewport: { width: 1280, height: 900 } }, at(thu, 40), handler === 'cors' ? (r) => json(r, board(states)) : handler, '#week', handler === 'cors');
    const html0 = await s.p.evaluate((id) => document.getElementById('g-' + id).outerHTML, thu.id);
    await tick(s.p, 20 * 60e3, 10000);
    const html1 = await s.p.evaluate((id) => document.getElementById('g-' + id).outerHTML, thu.id);
    ok(html0 === html1 && !html1.includes('livebar'), label + ': card unchanged, no live UI');
    ok(s.hits.sb === 4, label + ': backs off and gives up after 4 tries (' + s.hits.sb + ' requests in 20 min)');
    ok(s.errs.length === 0 && await s.p.evaluate(() => document.querySelectorAll('#view-week .game').length > 0), label + ': no page errors, page works');
    await s.ctx.close();
  }
  states = { [thu.id]: { state: 'in', period: 2, clock: '3:00', hs: 3, as: 3, last: 'x' } };
  s = await open({ viewport: { width: 1280, height: 900 } }, at(thu, 40), (r, kind) => kind === 'sb' ? json(r, board(states)) : json(r, '{}', 500));
  await s.p.click('#g-' + thu.id + ' details.gmore > summary'); await s.p.waitForTimeout(200);
  ok(await s.p.evaluate((id) => { const b = document.querySelector('#g-' + id + ' .lsum'); return b && b.hidden; }, thu.id) && (await cardState(s.p, thu.id)).live, 'play-by-play down: the opened card just shows its normal details');
  ok(s.errs.length === 0, 'no page errors (summary down)');
  await s.ctx.close();

  // ---------- 5. our own final result always wins over ESPN ----------
  s = await open({ viewport: { width: 1280, height: 900 } }, at(thu, 40), (r) => json(r, board({})));
  const done = SITE.games.filter((g) => g.wk === WK - 1 && g.hs != null)[0];
  const r5 = await s.p.evaluate((id) => { live.games[id] = { ev: '1', state: 'in', name: '', detail: '', period: 1, clock: '1:00', hs: 0, as: 0, poss: '', dd: '', red: false, last: 'x', wp: null };
    viewWeek--; renderWeek(); const c = document.getElementById('g-' + id); return c && !c.querySelector('.livebar'); }, done.id);
  ok(r5, 'a game already final in our data never gets a live overlay');
  await s.ctx.close();

  // ---------- 6. Claude preview file: ESPN unreachable, nothing breaks ----------
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); const pv = await ctx.newPage(); const perr = [];
  pv.on('pageerror', (e) => perr.push(e.message)); await pv.route(/^https?:\/\//, (r) => r.abort());
  await pv.clock.install({ time: at(thu, 40) });
  await pv.goto('file://' + path.resolve(__dirname, '../pocket-protector.html') + '#week'); await pv.waitForTimeout(500);
  ok(perr.length === 0 && await pv.evaluate(() => document.querySelectorAll('#view-week .game').length > 0 && !document.querySelector('.livebar')), 'preview file: ESPN blocked, cards unchanged, no errors');
  await ctx.close();

  // ---------- screenshots: desktop live grid with one card opened ----------
  states = {};
  early.forEach((g) => { states[g.id] = { state: 'in', period: 3, clock: '7:05', hs: 17, as: 14, poss: 'away', dd: '2nd & 2 at ' + (ESPN[g.h] || g.h) + ' 32', last: 'J.Allen pass short right to K.Coleman to NE 32 for 8 yards (C.Gonzalez).', wp: 0.41 }; });
  states[g2.id] = { state: 'in', period: 2, clock: '0:00', name: 'STATUS_HALFTIME', detail: 'Halftime', hs: 10, as: 3 };
  s = await open({ viewport: { width: 1280, height: 1100 } }, at(sunday1, 95), (r, kind) => kind === 'sb' ? json(r, board(states)) : json(r, summary(8)));
  await s.p.click('#g-' + g1.id + ' details.gmore > summary'); await s.p.waitForTimeout(200);
  await s.p.evaluate((id) => document.getElementById('g-' + id).scrollIntoView({ block: 'start' }), g1.id); await s.p.evaluate(() => scrollBy(0, -90)); await s.p.waitForTimeout(100);
  await s.p.screenshot({ path: path.join(require('os').tmpdir(), 'live_desk.png') });
  await s.ctx.close();
  await b.close();
  console.log(pass + ' passed, ' + fail + ' failed');
})();
