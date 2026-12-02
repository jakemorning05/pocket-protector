// End-to-end checks for share links, My team / My roster and lazy-loaded tabs (served over http).
const { chromium, devices } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8765/';
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) process.exitCode = 1; };
(async () => {
  const b = await chromium.launch();
  // ---------- desktop: start/sit + trade share produce a link; the link reproduces the state in a fresh browser ----------
  let ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  let p = await ctx.newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
  const reqs = []; p.on('request', (r) => { if (/\/data\//.test(r.url())) reqs.push(r.url().replace(/^.*\/data\//, '')); });
  await p.goto(URL + '#fantasy'); await p.waitForTimeout(600);
  ok(reqs.length === 0, 'no secondary data fetched on first load (' + reqs.join(',') + ')');
  const ids = await p.evaluate(() => { const w = FAN.games.filter((r) => r.wk === fanWeek).sort((a, b) => fp(b) - fp(a)); return [w.find((r) => r.pos === 'WR').id, w.filter((r) => r.pos === 'WR')[1].id, w.find((r) => r.pos === 'RB').id, w.filter((r) => r.pos === 'RB')[3].id]; });
  await p.click('[data-fview="startsit"]');
  await p.selectOption('#ss-add', ids[0]); await p.selectOption('#ss-add', ids[1]);
  await p.click('[data-share="startsit"]'); await p.waitForTimeout(300);
  const ssClip = await p.evaluate(() => navigator.clipboard.readText());
  ok(/^Start\/sit, Week \d+ \(PPR\): /.test(ssClip) && ssClip.includes('#startsit?p=' + ids[0] + ',' + ids[1]), 'start/sit copy text + link: ' + JSON.stringify(ssClip.slice(0, 140)));
  ok(await p.isVisible('#toast'), 'toast shown after copy');
  await p.click('[data-fview="trade"]');
  await p.selectOption('#tr-add-give', ids[2]); await p.selectOption('#tr-add-get', ids[0]); await p.selectOption('#tr-add-get', ids[3]);
  await p.click('[data-share="trade"]'); await p.waitForTimeout(300);
  const trClip = await p.evaluate(() => navigator.clipboard.readText());
  ok(trClip.startsWith('Trade check (PPR scoring): giving ') && trClip.includes('#trade?give=' + ids[2] + '&get=' + ids[0] + ',' + ids[3] + '&f=ppr'), 'trade copy text + link: ' + JSON.stringify(trClip.slice(0, 160)));
  // game card share (icon in the header)
  await p.goto(URL + '#week'); await p.waitForTimeout(400);
  const gid = await p.evaluate(() => document.querySelector('.game:not(.done) [data-share^="game:"]').dataset.share);
  await p.click('.game:not(.done) .game-meta [data-share]'); await p.waitForTimeout(300);
  const gClip = await p.evaluate(() => navigator.clipboard.readText());
  ok(/Model pick: [A-Z]+ \(\d+%/.test(gClip) && /pocketprotector\.live\/games\/week-\d+-.+\.html$/.test(gClip) && / ET\n/.test(gClip), 'game copy text + game page link: ' + JSON.stringify(gClip));
  ok(errs.length === 0, 'no page errors (desktop share): ' + errs.join(' | '));
  await ctx.close();
  // fresh browser opens the shared links
  const ssLink = ssClip.split('\n').pop().replace('https://pocketprotector.live/', URL), trLink = trClip.split('\n').pop().replace('https://pocketprotector.live/', URL);
  ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
  await p.goto(ssLink); await p.waitForTimeout(500);
  const ssState = await p.evaluate(() => ({ hash: location.hash, cards: document.querySelectorAll('#view-fantasy .sscard').length, view: fanView, names: [...document.querySelectorAll('#view-fantasy .sscard .pname')].map((x) => x.textContent) }));
  ok(ssState.hash === '#fantasy' && ssState.view === 'startsit' && ssState.cards === 2, 'start/sit link opens the same 2-player comparison ' + JSON.stringify(ssState));
  await p.goto(URL + 'index.html#week'); await p.goto(trLink); await p.waitForTimeout(500);
  const trState = await p.evaluate(() => ({ view: fanView, give: trade.give.length, get: trade.get.length, verdict: !!document.querySelector('#view-fantasy .result') }));
  ok(trState.view === 'trade' && trState.give === 1 && trState.get === 2 && trState.verdict, 'trade link opens the same 1-for-2 trade with a verdict ' + JSON.stringify(trState));
  await p.goto(URL + '#startsit?p=<script>,x&w=99&f=zzz'); await p.waitForTimeout(300);
  ok(await p.evaluate(() => fanView === 'startsit' && ss.length === 0 && fmt === 'ppr'), 'malformed start/sit link is ignored safely');
  ok(errs.length === 0, 'no page errors (deep links): ' + errs.join(' | '));
  await ctx.close();
  // ---------- phone: navigator.share used; My team / My roster across tabs; persists after reload ----------
  ctx = await b.newContext({ ...devices['iPhone 13'] }); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
  await p.addInitScript(() => { window.__shared = []; navigator.share = (d) => { window.__shared.push(d); return Promise.resolve(); }; });
  await p.goto(URL + '#week'); await p.waitForTimeout(500);
  await p.click('.game:not(.done) .game-meta [data-share]'); await p.waitForTimeout(200);
  const sh = await p.evaluate(() => window.__shared);
  ok(sh.length === 1 && sh[0].url.endsWith('.html') && sh[0].text.includes('Model pick'), 'phone uses the share sheet: ' + JSON.stringify(sh[0] && { title: sh[0].title, url: sh[0].url }));
  // pick a team on Games
  const team = await p.evaluate(() => games.find((g) => g.wk === viewWeek && !g.done).h);
  await p.selectOption('#view-week [data-myteam]', team); await p.waitForTimeout(200);
  ok(await p.evaluate((t) => document.querySelectorAll('#view-week .game.mine').length === 1 && document.querySelector('#view-week .game.mine').id.includes(t), team), 'my team game highlighted on Games (' + team + ')');
  await p.click('#view-week [data-mygame]'); await p.waitForTimeout(600);
  ok(await p.evaluate(() => { const r = document.querySelector('.game.mine').getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }), 'jump link scrolls to my team’s game');
  await p.goto(URL + '#pools'); await p.waitForTimeout(400);
  ok(await p.evaluate(() => document.querySelectorAll('#view-pools tr.mine').length >= 1 && document.querySelector('#view-pools [data-myteam]').value === myTeam), 'my team row highlighted on Pools');
  // roster: star two players on Fantasy
  await p.goto(URL + '#fantasy'); await p.waitForTimeout(400);
  const starred = await p.evaluate(() => [...document.querySelectorAll('#view-fantasy [data-star]')].slice(0, 2).map((x) => x.dataset.star));
  for (const id of starred) { await p.click('#view-fantasy [data-star="' + id + '"]'); await p.waitForTimeout(150); }
  const ros = await p.evaluate(() => ({ n: myRoster.length, on: document.querySelectorAll('#view-fantasy .star.on').length, sum: document.querySelector('#mybox summary').textContent }));
  ok(ros.n === 2 && ros.on >= 2 && ros.sum.includes('2 players'), 'starring adds players to My roster ' + JSON.stringify(ros));
  await p.click('#view-fantasy [data-myonly]'); await p.waitForTimeout(200);
  ok(await p.evaluate(() => document.querySelectorAll('#view-fantasy tbody tr').length - document.querySelectorAll('#mybox tbody tr').length === 2), 'My roster filter shows only my 2 players in rankings');
  // reload: everything persists
  await p.reload(); await p.waitForTimeout(500);
  ok(await p.evaluate((t) => myTeam === t && myRoster.length === 2 && myOnly === true, team), 'team, roster and filter persist after reload (localStorage)');
  // News: badges + filter (add a player who is in the news first)
  const newsName = await p.evaluate(() => { const names = new Set(FAN.games.map((r) => normName(r.name))); const w = (NEWS.injuries || []).find((r) => names.has(normName(r.name))); return w ? w.name : null; });
  if (newsName) {
    await p.evaluate((n) => { const r = FAN.games.find((x) => normName(x.name) === normName(n)); toggleRoster(r.id); }, newsName);
    await p.goto(URL + '#news'); await p.waitForFunction(() => !document.querySelector('#view-news .lzload')); await p.waitForTimeout(300);
    const nw = await p.evaluate(() => ({ rows: document.querySelectorAll('#nw-inj tbody tr').length, mineRows: document.querySelectorAll('#nw-inj tbody tr.mine').length, toggle: document.querySelector('#view-news [data-myonly]').getAttribute('aria-pressed') }));
    ok(nw.toggle === 'true' && nw.rows >= 1 && nw.rows === nw.mineRows, 'News filtered to my roster with badges ' + JSON.stringify(nw) + ' via ' + newsName);
    await p.click('#view-news [data-myonly]'); await p.waitForTimeout(200);
    ok(await p.evaluate(() => document.querySelectorAll('#nw-inj tbody tr').length > document.querySelectorAll('#nw-inj tbody tr.mine').length && document.querySelectorAll('#nw-inj .mystar').length >= 1), 'turning the filter off shows everyone, my players still starred');
  } else console.log('SKIP news roster check (no injured fantasy player found)');
  ok(errs.length === 0, 'no page errors (phone): ' + errs.join(' | '));
  await ctx.close();
  // ---------- lazy tabs: fetched once on first visit, cached after; failure shows a retry that works ----------
  ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  const got = []; let block = true;
  await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
  await p.route(/\/data\/college\.json/, (r) => { got.push('college'); return block ? r.abort() : r.continue(); });
  await p.goto(URL + '#college'); await p.waitForTimeout(600);
  ok(await p.isVisible('#view-college .lzfail button'), 'failed load shows a Try again button');
  block = false; await p.click('#view-college .lzfail button'); await p.waitForFunction(() => document.querySelector('#view-college h2')); 
  ok(await p.evaluate(() => /College/.test(document.querySelector('#view-college h2').textContent)), 'Try again loads the College tab');
  await p.evaluate(() => { location.hash = 'week'; }); await p.waitForTimeout(200); await p.evaluate(() => { location.hash = 'college'; }); await p.waitForTimeout(300);
  ok(got.length === 2, 'College data requested once more after the retry, then cached (requests: ' + got.length + ')');
  // loading state is shown while the file is in flight
  await p.route(/\/data\/draft\.json/, async (r) => { await new Promise((res) => setTimeout(res, 900)); r.continue(); });
  await p.evaluate(() => { location.hash = 'draft'; }); await p.waitForTimeout(150);
  ok(await p.isVisible('#view-draft .lzload'), 'loading state visible while Draft data loads');
  await p.waitForFunction(() => document.querySelector('#view-draft .mock'), null, { timeout: 15000 });
  ok(true, 'Draft renders its mock after data + simulation');
  ok(errs.length === 0, 'no page errors (lazy): ' + errs.join(' | '));
  await ctx.close();
  // ---------- Claude preview (single file, file://): secondary tabs work with no fetch ----------
  ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.route(/^https?:\/\//, (r) => r.abort());
  for (const v of ['college', 'draft', 'parlays', 'news']) {
    await p.goto('file://' + require('path').resolve(__dirname, '../pocket-protector.html') + '#' + v); await p.waitForTimeout(v === 'draft' ? 2500 : 400);
    ok(await p.evaluate((v) => !document.querySelector('#view-' + v + ' .lzload') && !document.querySelector('#view-' + v + ' .lzfail') && document.querySelector('#view-' + v).innerText.length > 500, v), 'preview renders ' + v + ' from inline data');
  }
  ok(errs.length === 0, 'no page errors (preview): ' + errs.join(' | '));
  await b.close();
})();
