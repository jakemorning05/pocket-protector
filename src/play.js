// ---------- Play tab: Impact card packs + binder, and the daily guess-the-player game ----------
// Loaded on first visit to Play (docs/play.js; inline in the Claude preview). Uses the page's globals (esc, prefs, toast,
// SHARES, shareBtn, IMPACT, PLAYD, DIVS ...). Everything a visitor collects or plays is kept in this browser only.
(() => {
  // the Play tab's styles (src/play.css) travel with its code, so the main page stays light
  const css = document.createElement('style'); css.id = 'play-css';
  css.textContent = `__PLAYCSS__`;
  document.head.appendChild(css);
/*__PLAYFIG__*/
  // team colors for card backgrounds (colors only: no logos, no photos)
  const TC = {
    ARI: ['#97233F', '#FFB612'], ATL: ['#A71930', '#101820'], BAL: ['#241773', '#9E7C0C'], BUF: ['#00338D', '#C60C30'], CAR: ['#0085CA', '#101820'],
    CHI: ['#0B162A', '#C83803'], CIN: ['#FB4F14', '#101820'], CLE: ['#311D00', '#FF3C00'], DAL: ['#003594', '#869397'], DEN: ['#FB4F14', '#002244'],
    DET: ['#0076B6', '#B0B7BC'], GB: ['#203731', '#FFB612'], HOU: ['#03202F', '#A71930'], IND: ['#002C5F', '#A2AAAD'], JAX: ['#006778', '#D7A22A'],
    KC: ['#E31837', '#FFB81C'], LA: ['#003594', '#FFA300'], LAC: ['#0080C6', '#FFC20E'], LV: ['#101820', '#A5ACAF'], MIA: ['#008E97', '#FC4C02'],
    MIN: ['#4F2683', '#FFC62F'], NE: ['#002244', '#C60C30'], NO: ['#101820', '#D3BC8D'], NYG: ['#0B2265', '#A71930'], NYJ: ['#125740', '#E8EDEB'],
    PHI: ['#004C54', '#A5ACAF'], PIT: ['#101820', '#FFB612'], SEA: ['#002244', '#69BE28'], SF: ['#AA0000', '#B3995D'], TB: ['#D50A0A', '#34302B'],
    TEN: ['#0C2340', '#4B92DB'], WAS: ['#5A1414', '#FFB612'],
  };
  const RAR = [[90, 'foil', 'Foil'], [80, 'gold', 'Gold'], [65, 'silver', 'Silver'], [0, 'bronze', 'Bronze']];
  const rarity = (r) => RAR.find((x) => r >= x[0]);
  const ODDS = { foil: 0.06, gold: 0.14, silver: 0.30, bronze: 0.50 };
  const DEFP = ['DL', 'LB', 'DB'];
  const rnd = () => { const a = new Uint32Array(1); (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : (a[0] = Math.random() * 4294967296); return a[0] / 4294967296; };
  const localDay = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
  const etDay = (t = Date.now()) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(t));
  const pl = (pid) => (IMPACT.players[pid] || ['Unknown', '?']);
  const bio = (pid) => (PLAYD.bio[pid] || [null, null, '', 0]);
  const divOf = (t) => Object.keys(DIVS).find((d) => DIVS[d].includes(t)) || '';
  const divShort = (d) => d ? d.split(' ')[0] + ' ' + d.split(' ')[1][0] : '?';

  // ---------- cards ----------
  // a card is one player's week: id "<week>:<player id>", from the Impact Ratings weekly rows
  const cardIndex = {};
  const setOf = (wk) => (IMPACT.weeks[wk] || []);
  function cardData(id) {
    if (cardIndex[id]) return cardIndex[id];
    const [wk, pid] = id.split(':'); const r = setOf(wk).find((x) => x[0] === pid); if (!r) return null;
    return (cardIndex[id] = { id, wk: +wk, pid, team: r[1], opp: r[2], rating: r[3], epa: r[4], wpa: r[5], line: r[7] });
  }
  // the card's box score: 6 cells, 3 a row (stats from nflverse, built by play_data.py)
  const n0 = (v) => (v == null ? '–' : Number(v).toLocaleString('en-US'));
  function boxCells(pos, s) {
    if (!s) return null;
    if (pos === 'QB') return [['C/Att', s[0] + '/' + s[1]], ['Yds', n0(s[2])], ['TD', s[3]], ['INT', s[4]], ['Rush', n0(s[5])], ['Rush TD', s[6]]];
    if (pos === 'RB') return [['Car', s[0]], ['Yds', n0(s[1])], ['TD', s[2]], ['Rec', s[3]], ['Rec yds', n0(s[4])], ['Rec TD', s[5]]];
    if (pos === 'WR' || pos === 'TE') return [['Rec', s[0]], ['Tgt', s[1]], ['Yds', n0(s[2])], ['TD', s[3]], ['Y/Rec', s[0] ? (s[2] / s[0]).toFixed(1) : '–'], ['Catch', s[1] ? Math.round(100 * s[0] / s[1]) + '%' : '–']];
    return [['Tkl', s[0]], ['Sack', s[1]], ['TFL', s[2]], ['INT', s[3]], ['PD', s[4]], ['FF', s[5]]];
  }
  const cardStats = (c) => (c.season ? (PLAYD.season_stats || {})[c.pid] : ((PLAYD.stats || {})[c.wk] || {})[c.pid]);
  function cardHtml(c, opts = {}) {
    const p = pl(c.pid), [num] = bio(c.pid), [, rk, rlab] = rarity(c.rating), col = TC[c.team] || ['#333', '#777'];
    const own = opts.count || 0, miss = !!opts.missing, cells = boxCells(p[1], cardStats(c));
    return '<div class="pc r-' + rk + (opts.small ? ' sm' : '') + (miss ? ' missing' : '') + '" style="--c1:' + col[0] + ';--c2:' + col[1] + '" data-card="' + esc(c.id) + '" role="img" aria-label="' +
      esc(p[0] + ', ' + p[1] + ', ' + c.team + ', ' + (c.season ? IMPACT.season + ' season' : 'Week ' + c.wk) + ', Impact ' + c.rating + ', ' + rlab + (c.line && !miss ? ', ' + c.line : '')) + '">' +
      '<div class="pc-top"><span class="pc-team">' + esc(c.team) + '</span><span class="pc-rar">' + rlab + '</span></div>' +
      '<div class="pc-art">' + figHtml(c.pid, p[1], c.team, miss ? null : num) + '</div>' +
      '<div class="pc-rate" aria-hidden="true">' + (miss ? '??' : c.rating) + '</div>' +
      '<div class="pc-body"><p class="pc-name">' + (miss ? '???' : esc(p[0])) + '</p><p class="pc-pos">' + esc(p[1]) + (num != null && !miss && !opts.small ? ' · #' + num : '') +
        (c.season ? ' · ' + IMPACT.season + ' season' : ' · Week ' + c.wk + (miss || opts.small ? '' : ' vs ' + esc(c.opp))) + '</p>' +
      (miss || opts.small ? '' : cells ? '<div class="pc-box">' + cells.map(([k, v]) => '<span><b>' + esc(String(v)) + '</b><small>' + k + '</small></span>').join('') + '</div>' : '<p class="pc-txt">' + esc(c.line || '') + '</p>') + '</div>' +
      (opts.tag ? '<span class="pc-tag' + (opts.tag === 'NEW' ? ' new' : '') + '">' + opts.tag + '</span>' : own > 1 ? '<span class="pc-tag">×' + own + '</span>' : '') + '</div>';
  }
  const cardText = (c) => { const p = pl(c.pid), rl = rarity(c.rating)[2]; return (rl === 'Foil' ? '✨ ' : '') + rl + ' ' + p[0] + ' (' + p[1] + ', ' + c.team + ') ' + c.rating; };

  // ---------- packs ----------
  const packs = () => Object.assign({ daily: '', bonus: 0, opened: 0, last: [] }, prefs.get('packs', {}) || {});
  const binder = () => prefs.get('binder', {}) || {};
  const latestSet = () => String(IMPACT.thru);
  function draw(wk, minTier) {
    const rows = setOf(wk), tiers = { foil: [], gold: [], silver: [], bronze: [] };
    rows.forEach((r) => tiers[rarity(r[3])[1]].push(r));
    const order = ['foil', 'gold', 'silver', 'bronze'], allowed = order.slice(0, order.indexOf(minTier) + 1);
    let x = rnd() * allowed.reduce((s, k) => s + ODDS[k], 0), pick = allowed[allowed.length - 1];
    for (const k of allowed) { if (x < ODDS[k]) { pick = k; break; } x -= ODDS[k]; }
    // an empty tier falls back to the next one down, then up
    const tryOrder = [pick, ...order.slice(order.indexOf(pick) + 1), ...order.slice(0, order.indexOf(pick)).reverse()];
    const k = tryOrder.find((t) => tiers[t].length); const list = tiers[k];
    const r = list[Math.floor(rnd() * list.length)];
    return wk + ':' + r[0];
  }
  function openPack() {
    const pk = packs(), today = localDay(), wk = latestSet();
    let kind;
    if (pk.daily !== today) { pk.daily = today; kind = 'daily'; } else if (pk.bonus > 0) { pk.bonus--; kind = 'bonus'; } else return;
    const b = binder(), ids = [];
    for (let i = 0; i < 3; i++) { let id, n = 0; do { id = draw(wk, i === 2 ? 'silver' : 'bronze'); } while (ids.includes(id) && ++n < 12); ids.push(id); }
    const pulled = ids.map((id) => { const had = b[id] || 0; b[id] = had + 1; return [id, had ? 'dup' : 'new']; });
    pk.last = pulled; pk.opened = (pk.opened || 0) + 1; pk.lastKind = kind; pk.at = Date.now();
    prefs.set('binder', b); prefs.set('packs', pk);
    reveal = true;
    playDots();
  }
  let reveal = false, selCard = '', bSet = 'all', bPos = 'ALL', bRar = 'all', bOwn = 'own', bMore = false;   // the binder opens on your own cards, not a wall of blanks

  function untilMidnight(et) {   // time left until the next local (or New York) midnight
    const now = new Date();
    let ms;
    if (et) { const s = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' })); const m = new Date(s); m.setHours(24, 0, 0, 0); ms = m - s; }
    else { const m = new Date(now); m.setHours(24, 0, 0, 0); ms = m - now; }
    const h = Math.floor(ms / 3600e3), mi = Math.floor((ms % 3600e3) / 60e3);
    return (h ? h + 'h ' : '') + mi + 'm';
  }

  function packsHtml() {
    if (!setOf(latestSet()).length) return '<div class="panel"><p class="muted">Card packs open once the first week of games has Impact Ratings.</p></div>';
    const pk = packs(), today = localDay(), dailyReady = pk.daily !== today, n = (dailyReady ? 1 : 0) + (pk.bonus || 0);
    const last = (pk.last || []).map(([id, st]) => [cardData(id), st]).filter(([c]) => c);
    if (last.length) SHARES.pull = () => ({ title: 'My Pocket Protector pack', text: 'Pocket Protector pack pull: ' + last.map(([c]) => cardText(c)).join(' · '), url: SITE_ABS + '#packs' });
    return '<div class="panel packbox"><div class="panel-head"><h3>' + (n ? n + ' pack' + (n > 1 ? 's' : '') + ' to open' : 'All packs opened') + '</h3>' +
      '<span class="muted small">Week ' + latestSet() + ' set · 3 cards a pack, the third is Silver or better</span></div>' +
      '<div class="packrow">' + (n ? '<button type="button" class="btn rip" id="rip">' + (dailyReady ? 'Open today’s free pack' : 'Open a bonus pack') + '</button>' : '<p class="muted">Next free pack in ' + untilMidnight(false) + '.</p>') +
      '<p class="muted small">1 free pack a day. Bonus packs: go 60%+ on 5 or more <a href="#mypicks">My picks</a> in a finished week' + ((pk.bonus || 0) ? ' · <b>' + pk.bonus + ' bonus waiting</b>' : '') + '.</p></div>' +
      (last.length ? '<p class="label" style="margin-top:14px">' + (reveal ? 'You pulled' : 'Last pull') + '</p><div class="pullgrid' + (reveal ? ' reveal' : '') + '">' +
        last.map(([c, st], i) => '<div class="pullslot" style="--i:' + i + '">' + cardHtml(c, { tag: st === 'new' ? 'NEW' : 'Duplicate' }) + '</div>').join('') + '</div>' +
        '<p class="shareline">' + shareBtn('pull', 'Share this pull') + '<span class="muted small">Tap a card to share just that one</span></p>' : '') + '</div>' +
      odds();
  }
  const odds = () => '<details class="howto"><summary>Rarity and odds</summary><div class="muted small"><p>Rarity follows the player’s Impact Rating that week: ' +
    '<b>Foil</b> 90+ (holographic), <b>Gold</b> 80–89, <b>Silver</b> 65–79, <b>Bronze</b> under 65. Each card slot rolls Foil 6%, Gold 14%, Silver 30%, Bronze 50%; the third card never rolls Bronze. ' +
    'Cards come from the latest graded week (' + latestSet() + ') until the next one is rated. Collections live in this browser only.</p></div></details>';

  function binderHtml() {
    const b = binder(), wks = Object.keys(IMPACT.weeks).map(Number).sort((a, x) => x - a);
    const total = wks.reduce((s, w) => s + setOf(String(w)).length, 0), have = Object.keys(b).filter((id) => cardData(id)).length;
    const dups = Object.values(b).reduce((s, n) => s + Math.max(0, n - 1), 0);
    let ids = [];
    (bSet === 'all' ? wks : [+bSet]).forEach((w) => setOf(String(w)).forEach((r) => ids.push(w + ':' + r[0])));
    ids = ids.map(cardData).filter((c) => {
      const pos = pl(c.pid)[1], rk = rarity(c.rating)[1], own = !!b[c.id];
      return (bPos === 'ALL' || (bPos === 'DEF' ? DEFP.includes(pos) : pos === bPos)) && (bRar === 'all' || rk === bRar) && (bOwn === 'all' || (bOwn === 'own') === own);
    }).sort((x, y) => (!!b[y.id] - !!b[x.id]) || y.rating - x.rating);
    const shown = bMore ? ids : ids.slice(0, 48);
    const sel = selCard && b[selCard] && cardData(selCard);
    if (sel) SHARES.card = () => ({ title: pl(sel.pid)[0] + ' Impact card', text: 'Pulled a ' + cardText(sel) + ' Impact card on Pocket Protector. Week ' + sel.wk + ' vs ' + sel.opp + ': ' + sel.line + '.', url: SITE_ABS + '#packs' });
    const setSize = (w) => setOf(String(w)).length, setHave = (w) => setOf(String(w)).filter((r) => b[w + ':' + r[0]]).length;
    return '<div class="panel"><div class="binderhead"><div><p class="bigpct num">' + have + ' <span class="muted">/ ' + total + '</span></p><p class="muted small">cards collected · ' + dups + ' duplicate' + (dups === 1 ? '' : 's') + '</p></div>' +
      '<div class="setbars">' + wks.slice(0, 4).map((w) => '<div><span class="small">Week ' + w + '</span><span class="sbar"><span style="width:' + (100 * setHave(w) / Math.max(1, setSize(w))).toFixed(1) + '%"></span></span><span class="small muted num">' + setHave(w) + '/' + setSize(w) + '</span></div>').join('') + '</div></div>' +
      (sel ? '<div class="selcard">' + cardHtml(sel, { count: b[sel.id] }) + '<div><p><b>' + esc(pl(sel.pid)[0]) + '</b> · ' + rarity(sel.rating)[2] + ' · owned ×' + b[sel.id] + '</p><p class="shareline">' + shareBtn('card', 'Share card') + '<button type="button" class="linkbtn" id="unsel">Close</button></p></div></div>' : '') +
      '<div class="controls"><label class="field" style="min-width:0"><span class="label">Set</span><select id="b-set"><option value="all">All weeks</option>' + wks.map((w) => '<option value="' + w + '"' + (String(w) === String(bSet) ? ' selected' : '') + '>Week ' + w + '</option>').join('') + '</select></label>' +
      segBtns('bpos', bPos, [['ALL', 'All'], ['QB', 'QB'], ['RB', 'RB'], ['WR', 'WR'], ['TE', 'TE'], ['DEF', 'DEF']]) +
      segBtns('brar', bRar, [['all', 'Any'], ['foil', 'Foil'], ['gold', 'Gold'], ['silver', 'Silver'], ['bronze', 'Bronze']]) +
      segBtns('bown', bOwn, [['all', 'All'], ['own', 'Owned'], ['miss', 'Missing']]) + '</div>' +
      (shown.length ? '<div class="bgrid">' + shown.map((c) => cardHtml(c, { small: true, missing: !b[c.id], count: b[c.id] })).join('') + '</div>' : '<p class="muted">' + (have ? 'No cards match these filters.' : 'No cards yet. <a href="#packs">Open today’s free pack</a> to start your binder.') + '</p>') +
      (ids.length > 48 ? '<div class="tablefoot">' + showMoreBtn('b-more', bMore ? 'Show fewer' : 'Show all ' + ids.length) + '</div>' : '') + '</div>';
  }

  // ---------- daily guess ----------
  const daily = () => Object.assign({ games: {}, played: 0, wins: 0, streak: 0, best: 0, lastWin: '', dist: [0, 0, 0, 0, 0, 0] }, prefs.get('daily', {}) || {});
  const seasonRating = () => { if (!seasonRating.m) { seasonRating.m = {}; IMPACT.season_rows.forEach((r) => { seasonRating.m[r[0]] = r; }); } return seasonRating.m; };
  function attrs(pid, day) {
    const [num, birth, team] = bio(pid), p = pl(pid), sr = seasonRating()[pid];
    let age = null;
    if (birth) { const d = new Date(day + 'T12:00:00'), b = new Date(birth + 'T12:00:00'); age = d.getFullYear() - b.getFullYear() - ((d.getMonth() < b.getMonth() || (d.getMonth() === b.getMonth() && d.getDate() < b.getDate())) ? 1 : 0); }
    const t = team || (sr && sr[1]) || '', dv = divOf(t);
    return { pid, name: p[0], pos: p[1], team: t, div: dv, conf: dv.split(' ')[0], age, num, imp: sr ? sr[3] : null, line: sr ? sr[7] : '', epa: sr ? sr[4] : 0, wpa: sr ? sr[5] : 0 };
  }
  const NEARPOS = [['WR', 'TE'], ['RB', 'WR']];
  function clue(g, a) {
    const n = (x, y, near) => x == null || y == null ? ['miss', ''] : x === y ? ['hit', ''] : [Math.abs(x - y) <= near ? 'near' : 'miss', y > x ? '↑' : '↓'];
    return [
      [g.div === a.div ? 'hit' : g.conf === a.conf ? 'near' : 'miss', ''],
      [g.team === a.team ? 'hit' : 'miss', ''],
      [g.pos === a.pos ? 'hit' : NEARPOS.some(([x, y]) => (g.pos === x && a.pos === y) || (g.pos === y && a.pos === x)) ? 'near' : 'miss', ''],
      n(g.age, a.age, 2), n(g.num, a.num, 5), n(g.imp, a.imp, 5),
    ];
  }
  const COLS = ['Division', 'Team', 'Pos', 'Age', '#', 'Impact'];
  const tileVals = (g) => [divShort(g.div), g.team || '?', g.pos, g.age ?? '?', g.num ?? '?', g.imp ?? '–'];
  const EMO = { hit: '🟩', near: '🟨', miss: '⬛' };
  function puzzle() {
    const day = etDay(), start = PLAYD.start || day;
    const no = Math.max(1, Math.round((Date.parse(day + 'T12:00:00Z') - Date.parse(start + 'T12:00:00Z')) / 864e5) + 1);
    let ans = PLAYD.daily[day];
    if (!ans || !PLAYD.bio[ans]) {   // schedule ran out (no refresh for a month): pick from the pool by date
      let h = 0; for (const ch of day) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
      ans = PLAYD.pool[h % PLAYD.pool.length];
    }
    return { day, no, ans };
  }
  let dq = '';
  function dailyHtml() {
    if (!PLAYD.pool.length) return '<div class="panel"><p class="muted">The daily player game starts once this season’s player data is in.</p></div>';
    const P = puzzle(), D = daily(), st = D.games[P.day] || { g: [], c: [], st: '' }, a = attrs(P.ans, P.day);
    const done = !!st.st, left = 6 - st.g.length;
    const rows = st.g.map((pid, i) => { const g = attrs(pid, P.day), c = st.c[i] || clue(g, a), vals = (st.v && st.v[i]) || tileVals(g);
      return '<div class="grow"><p class="gname"><b>' + esc(g.name) + '</b></p><div class="gtiles">' + c.map(([k, arrow], j) => '<span class="gt ' + k + '" title="' + COLS[j] + ': ' + ({ hit: 'match', near: 'close', miss: 'no' })[k] + '"><small>' + COLS[j] + '</small>' + esc(String(vals[j])) + (arrow ? ' ' + arrow : '') + '</span>').join('') + '</div></div>'; }).join('');
    const winPct = D.played ? Math.round(100 * D.wins / D.played) : 0;
    if (done) SHARES.daily = () => ({ title: 'Pocket Protector Daily #' + P.no, text: 'Pocket Protector Daily #' + P.no + ' — ' + (st.st === 'win' ? st.g.length : 'X') + '/6\n' + st.c.map((r) => r.map(([k]) => EMO[k]).join('')).join('\n'), url: SITE_ABS + '#daily' });

    return '<div class="panel daily"><div class="panel-head"><h3>Daily #' + P.no + '</h3><span class="muted small">' + (done ? 'Next player in ' + untilMidnight(true) : left + ' guess' + (left === 1 ? '' : 'es') + ' left') + '</span></div>' +
      '<p class="muted small">Name today’s mystery QB, RB, WR or TE in 6 tries. 🟩 match · 🟨 close · ↑↓ the answer is higher or lower.</p>' +
      '<details class="howto"><summary>How the clues work</summary><div class="muted small"><p><b>Division:</b> 🟩 same division, 🟨 same conference. <b>Pos:</b> 🟨 for WR↔TE or RB↔WR. <b>Age</b> 🟨 within 2 years, <b>#</b> (jersey) within 5, <b>Impact</b> (his season Impact Rating, 0–100) within 5. Everyone gets the same player each day; a new one drops at midnight Eastern.</p></div></details>' +
      (done ? '' : '<div class="gin"><input id="g-in" type="text" autocomplete="off" autocorrect="off" autocapitalize="words" spellcheck="false" enterkeyhint="go" placeholder="Type a player’s name" aria-label="Guess a player" aria-controls="g-ac" value="' + esc(dq) + '"><div id="g-ac" class="gac">' + acHtml(st) + '</div></div>') +
      '<div class="gboard">' + rows + '</div>' +
      (done ? '<div class="gdone"><div>' + cardHtml({ id: 'season:' + a.pid, season: true, pid: a.pid, team: a.team, opp: '', rating: a.imp ?? 50, epa: a.epa, wpa: a.wpa, line: a.line }, { tag: st.st === 'win' ? 'Got it' : 'Answer' }) + '</div>' +
        '<div><p class="gres">' + (st.st === 'win' ? 'Got him in ' + st.g.length + '!' : 'Today’s player: <b>' + esc(a.name) + '</b>') + '</p>' +
        '<p class="small muted">' + esc(a.pos + ' · ' + full(a.team) + (a.num != null ? ' · #' + a.num : '') + (a.age != null ? ' · age ' + a.age : '') + (a.imp != null ? ' · Impact ' + a.imp : '')) + '</p>' +
        '<p class="shareline">' + shareBtn('daily', 'Share result') + '</p></div></div>' : '') +
      '<div class="gstats"><div><b class="num">' + D.played + '</b><span>played</span></div><div><b class="num">' + winPct + '%</b><span>win rate</span></div><div><b class="num">' + D.streak + '</b><span>streak</span></div><div><b class="num">' + D.best + '</b><span>best</span></div>' +
      '<div class="gdist">' + D.dist.map((n, i) => '<span title="' + n + ' win' + (n === 1 ? '' : 's') + ' in ' + (i + 1) + '"><i style="height:' + Math.max(3, Math.round(40 * n / Math.max(...D.dist, 1))) + 'px"></i><small>' + (i + 1) + '</small></span>').join('') + '</div></div></div>';
  }
  function acHtml(st) {
    const q = normName(dq);
    if (q.length < 2) return '';
    const ac = PLAYD.pool.filter((pid) => !st.g.includes(pid) && normName(pl(pid)[0]).split(' ').some((w, i, ws) => ws.slice(i).join(' ').startsWith(q))).slice(0, 7);
    return ac.length ? '<div role="listbox" aria-label="Matching players">' + ac.map((pid, i) => '<button type="button" role="option" class="gopt' + (i === 0 ? ' first' : '') + '" data-guess="' + pid + '"><b>' + esc(pl(pid)[0]) + '</b> <span class="muted small">' + esc(pl(pid)[1] + ' · ' + (bio(pid)[2] || '')) + '</span></button>').join('') + '</div>'
      : '<p class="muted small">No match in today’s player pool (fantasy-relevant QBs, RBs, WRs and TEs).</p>';
  }
  function guess(pid) {
    const P = puzzle(), D = daily(), st = D.games[P.day] || { g: [], c: [], st: '' };
    if (st.st || st.g.includes(pid) || !PLAYD.pool.includes(pid)) return;
    const a = attrs(P.ans, P.day);
    const g = attrs(pid, P.day);
    st.g.push(pid); st.c.push(clue(g, a)); (st.v || (st.v = [])).push(tileVals(g));
    if (pid === P.ans || st.g.length >= 6) {
      st.st = pid === P.ans ? 'win' : 'lose';
      D.played++;
      if (st.st === 'win') {
        D.wins++; D.dist[st.g.length - 1]++;
        const y = new Date(Date.parse(P.day + 'T12:00:00Z') - 864e5).toISOString().slice(0, 10);   // the day before, as a plain date
        D.streak = D.lastWin === y ? D.streak + 1 : 1; D.lastWin = P.day; D.best = Math.max(D.best, D.streak);
      } else D.streak = 0;
    }
    D.games[P.day] = st;
    const keep = Object.keys(D.games).sort().slice(-60); D.games = Object.fromEntries(keep.map((k) => [k, D.games[k]]));   // last 60 days is plenty
    prefs.set('daily', D); dq = '';
    playDots();
  }

  // ---------- the tab ----------
  const DOT = '<i class="sdot" aria-hidden="true"></i>';
  // private unlock link (#binder?gift=<code>): only the code's SHA-256 is stored here. Adds one of every card rated so far
  // to this browser's binder, keeping duplicates already owned. Reusing the link later adds the newer weeks.
  const GIFT_HASH = '1b685489bf3a9ff752a9a1abbee2adab728cab9a1f81676a7056bc280dcedfac';
  async function giftCheck(code) {
    let hex = '';
    try { hex = [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(code)))].map((x) => x.toString(16).padStart(2, '0')).join(''); } catch (e) { hex = ''; }
    if (hex !== GIFT_HASH) { toast('That unlock link isn’t valid.'); return; }
    const b = binder(); let added = 0;
    for (const [wk, rows] of Object.entries(IMPACT.weeks)) for (const r of rows) { const id = wk + ':' + r[0]; if (!b[id]) { b[id] = 1; added++; } }
    prefs.set('binder', b);
    selCard = ''; bSet = 'all'; bPos = 'ALL'; bRar = 'all'; bOwn = 'own'; bMore = false;
    toast(added ? 'Unlocked ' + added.toLocaleString() + ' cards: your binder is complete.' : 'You already have every card.');
    if (curView === 'play') renderPlay();
  }
  function render(el) {
    figSymbols();
    if (playGift) { const code = playGift; playGift = ''; giftCheck(code); }
    const sub = ['daily', 'packs', 'binder'].includes(playTab) ? playTab : 'daily';
    const pk = packs(), D = daily(), today = etDay();
    const ready = { daily: !(D.games[today] && D.games[today].st), packs: pk.daily !== localDay() || pk.bonus > 0 };
    el.innerHTML = '<div><h2>Play</h2><p class="intro">A daily player puzzle and collectible Impact cards, built from this season’s play-by-play. Your streaks and binder stay in this browser.</p></div>' +
      '<div class="controls">' + segBtns('ptab', sub, [['daily', 'Daily guess' + (ready.daily ? DOT : '')], ['packs', 'Packs' + (ready.packs ? DOT : '')], ['binder', 'Binder']]) + '</div>' +
      (sub === 'daily' ? dailyHtml() : sub === 'packs' ? packsHtml() : binderHtml());
    const go = (t) => { playTab = t; prefs.set('playTab', t); try { history.replaceState(null, '', location.pathname + location.search + '#' + t); } catch (e) { /* sandboxed preview */ } document.querySelectorAll('.sheet a[data-sub]').forEach((a) => { if (a.dataset.sub === (t === 'daily' ? 'daily' : 'packs')) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }); };
    el.querySelectorAll('[data-ptab]').forEach((b) => b.onclick = () => { go(b.dataset.ptab); reveal = false; renderPlay(); });
    const rip = el.querySelector('#rip'); if (rip) rip.onclick = () => { openPack(); renderPlay(); };
    el.querySelectorAll('.pullgrid [data-card], .bgrid .pc:not(.missing)').forEach((c) => { c.tabIndex = 0; c.setAttribute('role', 'button');
      c.onclick = c.onkeydown = (e) => { if (e.type === 'keydown' && e.key !== 'Enter' && e.key !== ' ') return; e.preventDefault(); selCard = c.dataset.card; go('binder'); renderPlay(); const sc = el.querySelector('.selcard'); if (sc) sc.scrollIntoView({ block: 'center', behavior: 'smooth' }); }; });
    const un = el.querySelector('#unsel'); if (un) un.onclick = () => { selCard = ''; renderPlay(); };
    const bs = el.querySelector('#b-set'); if (bs) bs.onchange = (e) => { bSet = e.target.value; bMore = false; renderPlay(); };
    el.querySelectorAll('[data-bpos]').forEach((b) => b.onclick = () => { bPos = b.dataset.bpos; bMore = false; renderPlay(); });
    el.querySelectorAll('[data-brar]').forEach((b) => b.onclick = () => { bRar = b.dataset.brar; bMore = false; renderPlay(); });
    el.querySelectorAll('[data-bown]').forEach((b) => b.onclick = () => { bOwn = b.dataset.bown; bMore = false; renderPlay(); });
    const bm = el.querySelector('#b-more'); if (bm) bm.onclick = () => { bMore = !bMore; renderPlay(); };
    const gi = el.querySelector('#g-in'), gac = el.querySelector('#g-ac');
    const pickGuess = (pid) => { guess(pid); renderPlay(); const n = el.querySelector('#g-in'); if (n) n.focus({ preventScroll: true }); };
    if (gi) {
      gi.oninput = (e) => { dq = e.target.value; const P = puzzle(); gac.innerHTML = acHtml(daily().games[P.day] || { g: [] }); };
      gi.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); const f = gac.querySelector('.gopt.first'); if (f) pickGuess(f.dataset.guess); } };
      gac.onclick = (e) => { const b = e.target.closest('[data-guess]'); if (b) pickGuess(b.dataset.guess); };
    }
    reveal = false;
  }
  window.PP_PLAY = { render, packs, daily, localDay, etDay, puzzle, cardHtml, cardData };
})();
