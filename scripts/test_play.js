// Play tab (daily guess + Impact card packs + binder) and My picks in Pools: lazy loading, date rollover, streaks,
// sharing, persistence, bonus packs and failures, on desktop and phone.
// Run: (cd docs && python3 -m http.server 8765) & node scripts/test_play.js
const { chromium, devices } = require('playwright');
const path = require('path'), fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8765/';
const rd = (f) => JSON.parse(fs.readFileSync(path.resolve(__dirname, '../data/' + f), 'utf8'));
const PLAY = rd('play.json'), IMP = rd('player_impact.json'), SITE = rd('site_data.json');
const DIVS = { 'AFC East': ['BUF', 'MIA', 'NE', 'NYJ'], 'AFC North': ['BAL', 'CIN', 'CLE', 'PIT'], 'AFC South': ['HOU', 'IND', 'JAX', 'TEN'], 'AFC West': ['DEN', 'KC', 'LV', 'LAC'],
  'NFC East': ['DAL', 'NYG', 'PHI', 'WAS'], 'NFC North': ['CHI', 'DET', 'GB', 'MIN'], 'NFC South': ['ATL', 'CAR', 'NO', 'TB'], 'NFC West': ['ARI', 'LA', 'SF', 'SEA'] };
const divOf = (t) => Object.keys(DIVS).find((d) => DIVS[d].includes(t));
const name = (pid) => IMP.players[pid][0];
const kick = (g) => new Date(g.day + 'T' + (g.time || '13:00') + ':00' + (g.day < '2026-11-01' ? '-04:00' : '-05:00'));
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; process.exitCode = 1; } console.log((c ? 'PASS ' : 'FAIL ') + m); };

// 3pm Eastern on a given date
const at = (day, hh = '20') => new Date(day + 'T' + hh + ':00:00Z');
const addDays = (day, n) => new Date(Date.parse(day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
const D0 = PLAY.start, ANS = (d) => PLAY.daily[d];
const wrong = (d, n) => PLAY.pool.filter((pid) => pid !== ANS(d)).slice(0, n);

(async () => {
  const b = await chromium.launch();
  for (const [label, dev] of [['desktop', { viewport: { width: 1280, height: 900 }, timezoneId: 'America/Chicago' }], ['phone', { ...devices['iPhone 13'], timezoneId: 'America/Los_Angeles' }]]) {
    console.log('\n===== ' + label + ' =====');
    const ctx = await b.newContext({ ...dev, permissions: ['clipboard-read', 'clipboard-write'] });
    const p = await ctx.newPage();
    const errs = [], got = [];
    let block = null;
    p.on('pageerror', (e) => errs.push(e.message));
    await p.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await p.route(/\/(play\.js|data\/[a-z_]+\.json)/, (r) => { const f = r.request().url().replace(/^.*\/(data\/)?/, '').replace(/\?.*/, ''); got.push(f); return block && block.test(f) ? r.abort() : r.continue(); });
    await p.clock.setFixedTime(at(D0));
    const go = async (hash) => { await p.goto(URL + '?t=' + Math.random().toString(36).slice(2) + hash); await p.waitForTimeout(600); };
    const copied = async (sel) => { await p.evaluate(() => navigator.clipboard.writeText('')); await p.click(sel); await p.waitForTimeout(250); return p.evaluate(() => navigator.clipboard.readText()); };
    const ls = (k) => p.evaluate((k) => JSON.parse(localStorage.getItem('gm:' + k) || 'null'), k);
    const noOverflow = async (what) => ok(await p.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth + 1), what + ': no sideways scrolling');
    const guess = async (pid) => { await p.fill('#g-in', name(pid)); await p.waitForTimeout(80); await p.click('#g-ac [data-guess="' + pid + '"]'); await p.waitForTimeout(120); };

    // ---------- lazy loading ----------
    await go('#week');
    ok(!got.some((f) => /play/.test(f)), 'Games loads without play.js or play.json (' + (got.join(', ') || 'nothing lazy') + ')');
    got.length = 0;
    await go('#daily');
    ok(['play.js', 'impact.json', 'play.json'].every((f) => got.includes(f)) && got.length === 3, 'Play loads play.js, impact.json and play.json on first visit (' + got.join(', ') + ')');
    ok(await p.isVisible('#view-play') && !(await p.isVisible('#view-week')), '#daily opens the Play tab');

    // ---------- nav ----------
    const sheetPlay = await p.$$eval('.sheet .sgroup:first-child a', (a) => a.map((x) => x.textContent.trim() + '|' + x.getAttribute('href')));
    ok(sheetPlay.join() === 'Daily guess|#daily,Card packs|#packs', 'More menu leads with a Play group: ' + sheetPlay.join(', '));
    ok(await p.$eval('.sheet a[href="#daily"]', (a) => a.getAttribute('aria-current') === 'page' && a.classList.contains('dot')), 'Daily guess is marked current and dotted (puzzle waiting)');
    if (label === 'desktop') ok((await p.textContent('#more-top .morelbl')) === 'Play', 'desktop More button reads “Play” on the Play tab');
    const bottom = await p.$$eval('.bottombar a', (a) => a.map((x) => x.textContent.trim()));
    ok(bottom.join() === 'Fantasy,Pools,Games', 'primary nav unchanged: ' + bottom.join(', '));

    // ---------- daily guess ----------
    ok((await p.textContent('.daily h3')) === 'Daily #1', 'first day is Daily #1 (' + D0 + ')');
    await p.fill('#g-in', 'zzqx'); await p.waitForTimeout(80);
    ok((await p.textContent('#g-ac')).includes('No match'), 'unknown names show “No match”');
    const [w1, w2] = wrong(D0, 2), a0 = ANS(D0);
    await guess(w1);
    const tiles = await p.$$eval('.gboard .grow:first-child .gt', (t) => t.map((x) => x.className.replace('gt ', '')));
    const bw = PLAY.bio[w1], ba = PLAY.bio[a0];
    const expDiv = divOf(bw[2]) === divOf(ba[2]) ? 'hit' : divOf(bw[2]).slice(0, 3) === divOf(ba[2]).slice(0, 3) ? 'near' : 'miss';
    ok(tiles.length === 6 && tiles[0] === expDiv && tiles[1] === (bw[2] === ba[2] ? 'hit' : 'miss'), 'guess 1 (' + name(w1) + ') gets 6 clue tiles; division ' + tiles[0] + ', team ' + tiles[1]);
    ok((await p.textContent('.daily .panel-head .muted')).includes('5 guesses left'), '5 guesses left after one');
    await p.fill('#g-in', name(w1)); await p.waitForTimeout(80);
    ok(!(await p.$('#g-ac [data-guess="' + w1 + '"]')), 'a player already guessed drops out of the suggestions');
    await guess(w2);
    await p.fill('#g-in', name(a0)); await p.waitForTimeout(80); await p.press('#g-in', 'Enter'); await p.waitForTimeout(200);
    const gotIt = await p.textContent('.gres').catch(() => '');
    ok(/Got him in 3/.test(gotIt), 'the answer (' + name(a0) + ') on guess 3 wins: “' + gotIt + '”');
    ok(!(await p.$('#g-in')), 'the input goes away once the puzzle is solved');
    const sh = await copied('[data-share="daily"]');
    const rows = sh.split('\n').filter((l) => /^[🟩🟨⬛]+$/u.test(l));
    ok(sh.startsWith('Pocket Protector Daily #1 — 3/6') && rows.length === 3 && rows.every((r) => [...r].length === 6) && rows[2] === '🟩'.repeat(6) && sh.trim().endsWith('pocketprotector.live/#daily') && !sh.includes(name(a0)),
      'Share result is a spoiler-free emoji grid: ' + JSON.stringify(sh.split('\n').slice(0, 4)));
    let D = await ls('daily');
    ok(D.played === 1 && D.wins === 1 && D.streak === 1 && D.dist[2] === 1, 'stats saved: played 1, won 1, streak 1, solved in 3');
    await go('#daily');
    ok(/Got him in 3/.test(await p.textContent('.gres')), 'reload keeps today’s finished board');
    ok(!(await p.$eval('.sheet a[href="#daily"]', (a) => a.classList.contains('dot'))), 'the Daily dot clears once today is played');
    await noOverflow('Daily');

    // next day: new puzzle, streak 2
    const d1 = addDays(D0, 1);
    await p.clock.setFixedTime(at(d1)); await go('#daily');
    ok((await p.textContent('.daily h3')) === 'Daily #2' && await p.$('#g-in'), 'next day (ET) brings Daily #2 with a fresh board');
    await guess(ANS(d1));
    D = await ls('daily');
    ok(D.streak === 2 && D.best === 2 && D.dist[0] === 1, 'winning on consecutive days builds the streak (2)');
    // skip a day, then lose: streak resets
    const d3 = addDays(D0, 3);
    await p.clock.setFixedTime(at(d3)); await go('#daily');
    ok((await p.textContent('.daily h3')) === 'Daily #4', 'puzzle number counts days since launch (#4)');
    for (const pid of wrong(d3, 6)) await guess(pid);
    const lost = await p.textContent('.gres');
    ok(lost.includes(name(ANS(d3))), 'six misses reveal the player: “' + lost + '”');
    D = await ls('daily');
    ok(D.streak === 0 && D.played === 3 && D.wins === 2 && D.best === 2, 'a loss resets the streak; win rate 2/3');
    ok((await p.textContent('.gstats')).includes('67%'), 'win rate shows 67%');
    ok((await copied('[data-share="daily"]')).startsWith('Pocket Protector Daily #4 — X/6'), 'a lost day shares as X/6');
    // late evening Pacific is already the next day in New York
    if (label === 'phone') {
      await p.clock.setFixedTime(new Date(addDays(D0, 4) + 'T05:30:00Z')); await go('#daily');
      ok((await p.textContent('.daily h3')) === 'Daily #5', '9:30pm Pacific is already the next day in New York: Daily #5');
    }

    // ---------- packs ----------
    await p.clock.setFixedTime(at(d3));
    await go('#packs');
    ok(await p.isVisible('#rip') && (await p.textContent('#rip')).includes('free pack'), 'Packs offers today’s free pack');
    await p.click('#rip'); await p.waitForTimeout(400);
    const pulled = await p.$$eval('.pullgrid .pc', (c) => c.map((x) => ({ id: x.dataset.card, tag: (x.querySelector('.pc-tag') || {}).textContent, rate: +x.querySelector('.pc-rate').textContent, cls: x.className })));
    ok(pulled.length === 3 && pulled.every((c) => c.tag === 'NEW'), 'a pack holds 3 new cards: ' + pulled.map((c) => c.id + ' ' + c.rate).join(', '));
    ok(pulled[2].rate >= 65, 'the third card is Silver or better (' + pulled[2].rate + ')');
    ok(pulled.every((c) => c.id.startsWith(IMP.thru + ':')), 'cards come from the latest rated week (Week ' + IMP.thru + ')');
    ok(pulled.every((c) => { const r = IMP.weeks[IMP.thru].find((x) => x[0] === c.id.split(':')[1]); const t = r[3] >= 90 ? 'foil' : r[3] >= 80 ? 'gold' : r[3] >= 65 ? 'silver' : 'bronze'; return c.cls.includes('r-' + t) && r[3] === c.rate; }), 'card rarity matches the Impact Rating (Bronze <65, Silver 65–79, Gold 80–89, Foil 90+)');
    ok(!(await p.$('#rip')) && (await p.textContent('.packbox')).includes('Next free pack in'), 'one free pack a day: the button is gone, with a countdown');
    // cartoon player + box score on every card
    const art = await p.$$eval('.pullgrid .pc', (c) => c.map((x) => ({ use: (x.querySelector('.pc-fig use') || { getAttribute: () => '' }).getAttribute('href'), num: (x.querySelector('.pc-fig text') || {}).textContent,
      cells: [...x.querySelectorAll('.pc-box span')].map((s) => s.querySelector('small').textContent + '=' + s.querySelector('b').textContent), txt: x.textContent })));
    const figOk = art.every((a, i) => { const pid = pulled[i].id.split(':')[1], pos = IMP.players[pid][1]; return a.use === '#ppf-' + pos && String(a.num) === String(PLAY.bio[pid][0]); });
    ok(figOk, 'each card shows the cartoon for his position wearing his number: ' + art.map((a) => a.use + ' #' + a.num).join(', '));
    const boxOk = art.every((a, i) => { const [wk, pid] = pulled[i].id.split(':'), st = PLAY.stats[wk][pid], pos = IMP.players[pid][1];
      const want = pos === 'QB' ? 'C/Att=' + st[0] + '/' + st[1] : pos === 'RB' ? 'Car=' + st[0] : pos === 'WR' || pos === 'TE' ? 'Rec=' + st[0] : 'Tkl=' + st[0];
      return a.cells.length === 6 && a.cells[0] === want; });
    ok(boxOk, 'each card has a 6-stat box score from the week: ' + art.map((a) => a.cells.slice(0, 3).join(' ')).join(' | '));
    ok(art.every((a) => !/EPA|WPA/.test(a.txt)), 'cards no longer show EPA or WPA');
    ok(await p.$$eval('#pp-figs symbol', (s) => s.length) === 7, 'the 7 position cartoons are defined once and reused');
    const pullTxt = await copied('[data-share="pull"]');
    ok(pullTxt.startsWith('Pocket Protector pack pull: ') && pullTxt.split(' · ').length === 3 && pullTxt.trim().endsWith('#packs'), 'Share this pull lists the 3 cards: ' + pullTxt.split('\n')[0].slice(0, 90) + '…');
    // tap a card -> binder with that card and its own share
    await p.click('.pullgrid .pc >> nth=0'); await p.waitForTimeout(300);
    ok(await p.isVisible('.selcard') && (await p.$eval('[data-ptab="binder"]', (x) => x.getAttribute('aria-pressed'))) === 'true', 'tapping a pulled card opens it in the Binder');
    const cardTxt = await copied('[data-share="card"]');
    const r0 = IMP.weeks[IMP.thru].find((x) => x[0] === pulled[0].id.split(':')[1]);
    ok(cardTxt.includes(name(r0[0])) && cardTxt.includes(r0[7]) && !/EPA|WPA/.test(cardTxt) && cardTxt.includes('Impact card'), 'Share card names the player with his statline: ' + cardTxt.split('\n')[0].slice(0, 110));
    let B = await ls('binder');
    ok(Object.keys(B).length === 3, 'binder saved 3 cards');
    const head = await p.textContent('.binderhead');
    const total = Object.values(IMP.weeks).reduce((s, w) => s + w.length, 0);
    ok(head.replace(/\s+/g, ' ').includes('3 / ' + total) && head.includes('0 duplicates'), 'Binder shows 3 / ' + total + ' collected, 0 duplicates');
    ok(await p.$$eval('.bgrid .pc', (c) => c.length) === 3, 'Binder opens on your own cards (3), not the blanks');
    await p.click('[data-bown="miss"]'); await p.waitForTimeout(150);
    ok(await p.$$eval('.bgrid .pc', (c) => c.length && c.every((x) => x.classList.contains('missing'))), 'Missing filter shows the empty slots');
    await p.click('[data-bown="all"]'); await p.click('[data-bpos="QB"]'); await p.waitForTimeout(150);
    const qbCards = await p.$$eval('.bgrid .pc', (c) => c.map((x) => x.querySelector('.pc-pos').textContent.split(' ')[0]));
    ok(qbCards.length > 0 && qbCards.every((x) => x === 'QB'), 'QB filter shows only quarterbacks (' + qbCards.length + ')');
    await p.selectOption('#b-set', String(IMP.thru)); await p.click('[data-brar="foil"]'); await p.waitForTimeout(150);
    const foil = await p.$$eval('.bgrid .pc', (c) => c.map((x) => x.className));
    ok(foil.every((c) => c.includes('r-foil')), 'Foil filter + Week ' + IMP.thru + ' set (' + foil.length + ' QB foils)');
    await noOverflow('Binder');
    // duplicates: own the whole set, then open the next day's pack
    await p.evaluate((ids) => { const b = JSON.parse(localStorage.getItem('gm:binder')); ids.forEach((id) => { b[id] = b[id] || 1; }); localStorage.setItem('gm:binder', JSON.stringify(b)); }, IMP.weeks[IMP.thru].map((r) => IMP.thru + ':' + r[0]));
    await p.clock.setFixedTime(at(addDays(D0, 4), '18')); await go('#packs');
    ok((await p.textContent('#rip')).includes('free pack'), 'a new local day brings a new free pack');
    await p.click('#rip'); await p.waitForTimeout(300);
    const dupTags = await p.$$eval('.pullgrid .pc-tag', (t) => t.map((x) => x.textContent));
    B = await ls('binder');
    ok(dupTags.length === 3 && dupTags.every((t) => t === 'Duplicate') && Object.values(B).reduce((s, n) => s + n - 1, 0) === 3, 'cards you already own come out as duplicates (binder counts 3)');

    // ---------- My picks + bonus pack ----------
    const wk = (n) => SITE.games.filter((g) => g.wk === n);
    const doneWk = Math.max(...SITE.games.filter((g) => g.hs != null).map((g) => g.wk));
    const winners = Object.fromEntries(wk(doneWk).filter((g) => g.hs !== g.as).map((g) => [g.id, g.hs > g.as ? g.h : g.a]));
    const losers = Object.fromEntries(wk(doneWk - 1).filter((g) => g.hs !== g.as).map((g) => [g.id, g.hs > g.as ? g.a : g.h]));
    // keep the season record exact: 2 wrong picks in the finished week (still >= 60%)
    const keys = Object.keys(winners); const picks = { ...winners, ...losers };
    keys.slice(0, 2).forEach((id) => { const g = SITE.games.find((x) => x.id === id); picks[id] = picks[id] === g.h ? g.a : g.h; });
    await p.evaluate((pk) => localStorage.setItem('gm:mypicks', JSON.stringify(pk)), picks);
    await go('#mypicks?w=' + doneWk);
    await p.waitForTimeout(300);
    let packs = await ls('packs');
    ok(packs.bonus === 1 && JSON.stringify(packs.bonusWeeks) === '[' + doneWk + ']', 'a finished week at 60%+ on 5+ picks earns one bonus pack (Week ' + doneWk + '); the losing week earns none');
    ok((await p.textContent('#toast')).includes('bonus card pack'), 'a toast announces the bonus pack');
    ok(await p.isVisible('#view-pools') && (await p.$eval('[data-pool="mine"]', (x) => x.getAttribute('aria-pressed'))) === 'true' && (await p.evaluate(() => location.hash)) === '#pools', '#mypicks opens Pools on My picks (and tidies the address)');
    const wkTxt = await p.textContent('.mptiles .tile:first-child b');
    const nW = keys.length - 2, nL = 2;
    ok(wkTxt === nW + '–' + nL, 'Week ' + doneWk + ' grades to ' + nW + '–' + nL + ' (' + wkTxt + ')');
    ok((await p.textContent('.mptiles .tile:nth-child(2) b')) === nW + '–' + (nL + Object.keys(losers).length), 'season record adds the all-wrong week');
    ok(await p.$$eval('.mpteam', (b) => b.every((x) => x.disabled)), 'finished games are locked');
    ok(await p.$$eval('.mpteam.on.r-w', (b) => b.length) === nW && await p.$$eval('.mpteam.on.r-l', (b) => b.length) === nL, 'right and wrong picks are marked');
    const scTxt = await copied('[data-share="mypicks"]');
    ok(scTxt.startsWith('I went ' + nW + '-' + nL + ' in Week ' + doneWk + ' on pocketprotector.live') && scTxt.trim().endsWith('#mypicks'), 'Share scorecard: “' + scTxt.split('\n')[0] + '”');
    await go('#mypicks?w=' + doneWk);
    ok((await ls('packs')).bonus === 1, 'the bonus is credited once, not on every visit');
    // this week's picks: tap, untap, fill, lock at kickoff
    const nextWk = doneWk + 1, ng = wk(nextWk).sort((a, c) => kick(a) - kick(c));
    await p.clock.setFixedTime(new Date(kick(ng[0]).getTime() - 3600e3)); await go('#mypicks?w=' + nextWk);
    const g0 = ng[0];
    await p.click('[data-mp="' + g0.id + '"][data-t="' + g0.a + '"]'); await p.waitForTimeout(100);
    ok((await ls('mypicks'))[g0.id] === g0.a && await p.$eval('[data-mp="' + g0.id + '"][data-t="' + g0.a + '"]', (x) => x.getAttribute('aria-pressed')) === 'true', 'tapping a team saves the pick');
    await p.click('[data-mp="' + g0.id + '"][data-t="' + g0.a + '"]'); await p.waitForTimeout(100);
    ok(!(await ls('mypicks'))[g0.id], 'tapping it again clears the pick');
    await p.click('#mp-fill'); await p.waitForTimeout(100);
    const mp = await ls('mypicks');
    ok(ng.every((g) => mp[g.id] === (g.p >= 0.5 ? g.h : g.a)), 'Fill with the model’s picks fills every open game');
    await p.clock.setFixedTime(new Date(kick(g0).getTime() + 60e3)); await go('#mypicks?w=' + nextWk);
    ok(await p.$eval('[data-mp="' + g0.id + '"]', (x) => x.disabled) && !(await p.$eval('[data-mp="' + ng[ng.length - 1].id + '"]', (x) => x.disabled)), 'a game locks at kickoff; later games stay open');
    await noOverflow('My picks');
    // Games cards mark your pick
    await go('#week');
    const you = await p.$eval('#g-' + g0.id, (a) => [...a.querySelectorAll('.team-row')].map((r) => r.textContent.includes('You')));
    ok(you[g0.p >= 0.5 ? 1 : 0] && !you[g0.p >= 0.5 ? 0 : 1], 'the Games card shows “You” on the picked team');
    ok((await p.textContent('.myrow .mplink')).includes('My picks: ' + ng.length + '/' + ng.length), 'Games links to My picks with the count');
    // bonus pack opens after the daily one (same local day as the last free pack)
    await p.clock.setFixedTime(at(addDays(D0, 4), '22')); await go('#packs');
    ok((await p.textContent('#rip')).includes('bonus'), 'with today’s free pack used, the bonus pack is next');
    await p.click('#rip'); await p.waitForTimeout(250);
    ok((await ls('packs')).bonus === 0 && !(await p.$('#rip')), 'opening it uses the bonus');
    await noOverflow('Packs');

    // ---------- private unlock link (GIFT=<code> node scripts/test_play.js to check the real code) ----------
    {
      const c3 = await b.newContext(dev); const g = await c3.newPage(); const e3 = [];
      g.on('pageerror', (e) => e3.push(e.message));
      await g.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
      await g.goto(URL + '?g=' + label + '#binder?gift=not-the-code'); await g.waitForTimeout(900);
      ok((await g.textContent('#toast')).includes('isn’t valid') && !(await g.evaluate(() => localStorage.getItem('gm:binder'))), 'a wrong unlock code changes nothing');
      ok((await g.evaluate(() => location.hash)) === '#binder', 'the code is removed from the address bar');
      if (process.env.GIFT) {
        await g.evaluate(() => localStorage.setItem('gm:binder', JSON.stringify({ x: 0 })));
        const id0 = IMP.thru + ':' + IMP.weeks[IMP.thru][0][0];
        await g.evaluate((id) => localStorage.setItem('gm:binder', JSON.stringify({ [id]: 3 })), id0);
        await g.goto(URL + '?g2=' + label + '#binder?gift=' + encodeURIComponent(process.env.GIFT)); await g.waitForTimeout(900);
        const bb = await g.evaluate(() => JSON.parse(localStorage.getItem('gm:binder')));
        const allIds = Object.entries(IMP.weeks).flatMap(([w, rows]) => rows.map((r) => w + ':' + r[0]));
        ok(allIds.every((id) => bb[id] >= 1) && bb[id0] === 3, 'the real code fills the binder with all ' + allIds.length + ' cards and keeps duplicates');
        ok((await g.textContent('.binderhead')).replace(/\s+/g, ' ').includes(allIds.length + ' / ' + allIds.length), 'Binder reads ' + allIds.length + ' / ' + allIds.length);
        ok((await g.textContent('#toast')).includes('Unlocked'), 'a toast confirms the unlock');
      } else console.log('SKIP real unlock code (set GIFT=...)');
      ok(!e3.length, 'no script errors on the unlock link' + (e3.length ? ': ' + e3.join(' | ') : ''));
      await c3.close();
    }

    // ---------- failures ----------
    const ctx2 = await b.newContext(dev); const q = await ctx2.newPage(); const e2 = [];
    q.on('pageerror', (e) => e2.push(e.message));
    let blk = /play\.js/;
    await q.route(/^https?:\/\/(?!localhost)/, (r) => r.abort());
    await q.route(/play\.js|data\/play\.json/, (r) => (blk && blk.test(r.request().url()) ? r.abort() : r.continue()));
    await q.goto(URL + '?f=' + label + '#packs'); await q.waitForTimeout(600);
    ok(await q.isVisible('.lzfail') && (await q.textContent('.lzfail')).includes('Couldn’t load Play'), 'if play.js fails, Play shows a retry instead of breaking');
    blk = /data\/play\.json/; await q.click('.lzfail button'); await q.waitForTimeout(500);
    ok(await q.isVisible('.lzfail'), 'if play.json fails, the same retry shows');
    blk = null; await q.click('.lzfail button'); await q.waitForTimeout(600);
    ok(await q.isVisible('#rip'), 'Try again loads Play once the network is back');
    ok(!e2.length, 'no script errors on the failure path' + (e2.length ? ': ' + e2.join(' | ') : ''));
    await ctx2.close();

    await p.screenshot({ path: '/tmp/play-' + label + '.png', fullPage: false });
    ok(!errs.length, 'no script errors' + (errs.length ? ': ' + errs.join(' | ') : ''));
    await ctx.close();
  }
  await b.close();
  console.log('\n' + pass + ' passed, ' + fail + ' failed');
})();
