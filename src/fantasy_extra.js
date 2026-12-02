// ---------- Fantasy: buy low / sell high and the trade calculator ----------
const fanBase = () => { const b = {}; for (const r of FAN.games) if (!b[r.id] || r.wk === FAN_WK) b[r.id] = r; return b; };
const tdPts = (r) => 4 * (r.pass_td || 0) + 6 * ((r.rush_td || 0) + (r.rec_td || 0));
// compare what a player has scored per game with what the model projects per game the rest of the way
function marketRows() {
  const base = fanBase(), rows = [];
  for (const [id, ros] of Object.entries(FAN.ros)) {
    const b = base[id], s = (FAN.season || {})[id];
    if (!b || !s || s.g < 4 || !ros.n) continue;
    const act = fp(s) / s.g, proj = fp(ros) / ros.n;
    if (Math.max(act, proj) < (b.pos === 'QB' ? 14 : 8)) continue;
    const tdGap = tdPts(s) / s.g - tdPts(ros) / ros.n, use = b.pos !== 'QB' && s.before != null ? s.recent - s.before : 0;
    const diff = proj - act;
    let why;
    if (b.qbn && Math.abs(b.qb_adj) >= 0.04 && Math.sign(b.qb_adj) === Math.sign(diff)) why = (diff > 0 ? 'Upgrade' : 'Downgrade') + ' at quarterback: ' + b.qbn + ' starting';
    else if (diff > 0) why = use >= 3 ? 'Workload is growing: ' + s.before.toFixed(0) + ' touches a game before, ' + s.recent.toFixed(0) + ' in the last two'
      : tdGap <= -1.2 ? 'Touchdowns haven’t matched his workload yet' : 'Yardage has run below his usual efficiency';
    else why = use <= -3 ? 'Workload is shrinking: ' + s.before.toFixed(0) + ' touches a game before, ' + s.recent.toFixed(0) + ' in the last two'
      : tdGap >= 1.2 ? 'Scoring touchdowns at a rate that rarely lasts' : 'Yardage has run above his usual efficiency';
    rows.push({ ...b, act, proj, diff, why });
  }
  return rows;
}
function marketHtml() {
  const rows = marketRows();
  const table = (list, cls) => '<div class="tablewrap"><table class="ptable"><thead><tr><th class="l">Player</th><th>So far</th><th>Projected</th><th>Change</th><th class="l">Why</th></tr></thead><tbody>' +
    list.map((r) => '<tr><td class="l"><span class="pname">' + esc(r.name) + '</span><span class="ppos pos-' + r.pos + '">' + r.pos + ' · ' + r.team + '</span>' + (r.flag ? ' <span class="qbchip" data-tip="' + esc(r.flag) + '">News</span>' : '') + '</td><td>' + r.act.toFixed(1) + '</td><td><b>' + r.proj.toFixed(1) + '</b></td><td class="' + cls + '">' + signed(r.diff) + '</td><td class="l muted small" style="white-space:normal;min-width:11em">' + r.why + '</td></tr>').join('') +
    '</tbody></table></div>';
  const buy = rows.filter((r) => r.diff >= 1.5).sort((a, b) => b.diff - a.diff).slice(0, 12);
  const sell = rows.filter((r) => r.diff <= -1.5).sort((a, b) => a.diff - b.diff).slice(0, 12);
  return '<div class="panel"><div class="panel-head"><h3>Buy low</h3><span class="muted small">Projected to score more than they have</span></div>' + (buy.length ? table(buy, 'rank-good') : '<p class="muted">No clear buy-low players this week.</p>') + '</div>' +
    '<div class="panel"><div class="panel-head"><h3>Sell high</h3><span class="muted small">Projected to score less than they have</span></div>' + (sell.length ? table(sell, 'rank-bad') : '<p class="muted">No clear sell-high players this week.</p>') + '</div>' +
    '<p class="muted small">Points per game. “So far” is this season’s average; “Projected” is the model’s average over the player’s remaining games, including the schedule. Players need four games played to appear. These are candidates, not guarantees: check the “News” notes and the reason before making an offer.</p>';
}

// trade value = rest-of-season points above the player you could get off waivers at that position (12-team league)
const REPL_RANK = { QB: 12, RB: 30, WR: 36, TE: 12 };
function tradeValues() {
  const base = fanBase(), by = { QB: [], RB: [], WR: [], TE: [] };
  for (const [id, ros] of Object.entries(FAN.ros)) { const b = base[id]; if (b && by[b.pos]) by[b.pos].push({ ...b, tot: fp(ros), n: ros.n }); }
  const out = {};
  for (const [pos, list] of Object.entries(by)) {
    list.sort((a, b) => b.tot / Math.max(1, b.n) - a.tot / Math.max(1, a.n));
    const rp = list[Math.min(REPL_RANK[pos], list.length - 1)], replPg = rp ? rp.tot / Math.max(1, rp.n) : 0;
    for (const r of list) out[r.id] = { ...r, pg: r.n ? r.tot / r.n : 0, value: Math.max(0, r.tot - replPg * r.n) };
  }
  return out;
}
let trade = prefs.get('trade', { give: [], get: [] });
function tradeHtml() {
  const V = tradeValues(), max = Math.max(1, ...Object.values(V).map((x) => x.value));
  const score = (x) => Math.round(x.value / max * 100);
  trade.give = trade.give.filter((id) => V[id]); trade.get = trade.get.filter((id) => V[id]);
  const taken = new Set([...trade.give, ...trade.get]);
  const opt = (x) => '<option value="' + x.id + '">' + esc(x.name) + ' (' + x.team + ') · ' + score(x) + '</option>';
  const options = ['QB', 'RB', 'WR', 'TE'].map((pos) => '<optgroup label="' + pos + '">' + Object.values(V).filter((x) => x.pos === pos && !taken.has(x.id)).sort((a, b) => b.value - a.value)
    .map(opt).join('') + '</optgroup>').join('');
  const mineOpts = myRoster.map((p) => V[p.id]).filter((x) => x && !taken.has(x.id)).sort((a, b) => b.value - a.value);
  const side = (key, title) => {
    const list = trade[key].map((id) => V[id]), tot = list.reduce((s, x) => s + x.value, 0);
    return '<div class="panel"><div class="panel-head"><h3>' + title + '</h3><span class="muted small">Value ' + Math.round(list.reduce((s, x) => s + score(x), 0)) + '</span></div>' +
      (list.length ? '<div class="tablewrap"><table class="ptable"><thead><tr><th class="l">Player</th><th>Pts/game</th><th>Value</th><th></th></tr></thead><tbody>' +
        list.map((x) => '<tr><td class="l"><span class="pname">' + esc(x.name) + '</span><span class="ppos pos-' + x.pos + '">' + x.pos + ' · ' + x.team + '</span></td><td>' + x.pg.toFixed(1) + '</td><td><b>' + score(x) + '</b></td><td><button class="linkbtn" data-trm="' + key + ':' + x.id + '" aria-label="Remove ' + esc(x.name) + '" style="text-decoration:none;font-size:1.1rem;padding:0 4px">✕</button></td></tr>').join('') + '</tbody></table></div>'
        : '<p class="muted small">No players yet.</p>') +
      '<label class="field" style="margin-top:10px"><span class="label">Add a player</span><select id="tr-add-' + key + '"><option value="">Choose…</option>' +
      (key === 'give' && mineOpts.length ? '<optgroup label="★ My roster">' + mineOpts.map(opt).join('') + '</optgroup>' : '') + options + '</select></label></div>';
  };
  const g = trade.give.map((id) => V[id]), r = trade.get.map((id) => V[id]);
  const gv = g.reduce((s, x) => s + x.value, 0), rv = r.reduce((s, x) => s + x.value, 0), diff = rv - gv;
  const weeks = Math.max(1, ...[...g, ...r].map((x) => x.n));
  let verdict = '';
  if (g.length && r.length) {
    const even = Math.abs(diff) < Math.max(6, 0.08 * Math.max(gv, rv));
    const head = even ? 'About even' : diff > 0 ? 'You win this trade' : 'You lose this trade';
    const detail = even ? 'The two sides are within a few points of each other over the rest of the season.'
      : 'You ' + (diff > 0 ? 'gain' : 'give up') + ' about ' + Math.abs(diff).toFixed(0) + ' points of starter value over the rest of the season, roughly ' + (Math.abs(diff) / weeks).toFixed(1) + ' a week.';
    const slots = r.length < g.length ? ' You also get ' + (g.length - r.length) + ' roster spot' + (g.length - r.length > 1 ? 's' : '') + ' back for waiver pickups, and the side that gets the single best player usually does better than the totals show.'
      : r.length > g.length ? ' You’d have to drop ' + (r.length - g.length) + ' player' + (r.length - g.length > 1 ? 's' : '') + ' to make room, so count what you’d lose there too.' : '';
    const names = (xs) => xs.map((x) => x.name).join(' + ');
    SHARES.trade = () => ({ title: 'Trade check: ' + names(g) + ' for ' + names(r),
      text: 'Trade check (' + FMT_LABEL[fmt] + ' scoring): giving ' + names(g) + ', getting ' + names(r) + '. Verdict: ' + head.toLowerCase() + (even ? '' : ', about ' + Math.abs(diff).toFixed(0) + ' points of rest-of-season value') + '. Values from Pocket Protector.',
      url: SITE_ABS + '#trade?give=' + trade.give.join(',') + '&get=' + trade.get.join(',') + '&f=' + fmt });
    verdict = '<div class="panel"><div class="result"><div class="side"><span class="label">You give</span><span class="bigpct num">' + Math.round(g.reduce((s, x) => s + score(x), 0)) + '</span></div><div class="side r"><span class="label">You get</span><span class="bigpct num">' + Math.round(r.reduce((s, x) => s + score(x), 0)) + '</span></div></div>' +
      '<p style="margin-top:10px"><b class="' + (even ? '' : diff > 0 ? 'rank-good' : 'rank-bad') + '">' + head + '.</b> ' + detail + slots + '</p>' +
      '<p class="shareline">' + shareBtn('trade', 'Share this trade') + '<span class="muted small">Sends a link that opens this exact trade</span></p></div>';
  }
  return '<div class="tradegrid">' + side('give', 'You give') + side('get', 'You get') + '</div>' + verdict +
    (g.length || r.length ? '<p><button class="linkbtn" id="tr-clear">Clear trade</button></p>' : '') +
    '<p class="muted small">Value is a player’s projected rest-of-season points above the kind of starter you could find on waivers in a 12-team league, scaled so the most valuable player is 100. It follows the scoring format above. Injured players who are out of the projections aren’t listed. It doesn’t know your roster, so a trade that fills a hole in your lineup is worth more to you than the numbers say.</p>';
}
// ---------- start/sit: 2-4 players side by side for one week ----------
let ss = prefs.get('ss', []);
function startSitHtml() {
  const rows = FAN.games.filter((r) => r.wk === fanWeek);
  const byId = Object.fromEntries(rows.map((r) => [r.id, r]));
  const picked = ss.map((id) => byId[id]).filter(Boolean).map((r) => ({ ...r, pts: fp(r), g: games.find((x) => x.id === r.game) }));
  const missing = ss.filter((id) => !byId[id]).length;
  const taken = new Set(ss);
  const options = ['QB', 'RB', 'WR', 'TE'].map((pos) => '<optgroup label="' + pos + '">' + rows.filter((r) => r.pos === pos && !taken.has(r.id)).map((r) => ({ ...r, pts: fp(r) })).sort((a, b) => b.pts - a.pts)
    .map((r) => '<option value="' + r.id + '">' + esc(r.name) + ' (' + r.team + ') · ' + r.pts.toFixed(1) + '</option>').join('') + '</optgroup>').join('');
  const order = picked.slice().sort((a, b) => b.pts - a.pts);
  const card = (r) => {
    const rank = order.indexOf(r), home = r.g && r.g.h === r.team, started = r.g && (r.g.done || kickDate(r.g) <= new Date());
    const work = r.pos === 'QB' ? Math.round(r.att || 0) + ' pass att' : (r.targets ? r.targets.toFixed(1) + ' targets' : '') + (r.targets && r.carries ? ', ' : '') + (r.carries ? r.carries.toFixed(1) + ' carries' : '');
    return '<div class="sscard' + (rank === 0 && order.length > 1 ? ' best' : '') + '">' +
      '<div class="sshead"><span class="pname">' + esc(r.name) + '</span><span class="ppos pos-' + r.pos + '">' + r.pos + ' · ' + r.team + '</span>' +
      (order.length > 1 ? '<span class="ssbadge ' + (rank === 0 ? 'start' : '') + '">' + (rank === 0 ? 'Start' : 'Sit') + '</span>' : '') + '</div>' +
      '<div class="sspts num"><b>' + r.pts.toFixed(1) + '</b><span class="muted small">projected pts</span></div>' +
      '<dl class="ssdl"><dt>Matchup</dt><dd>' + (home ? 'vs ' : '@ ') + r.opp + (r.g ? ' · ' + (started ? (r.g.done ? 'final' : 'started') : kick(r.g)) : '') + '</dd>' +
      '<dt>Projection</dt><dd>' + statLine(r) + '</dd>' + (work ? '<dt>Workload</dt><dd>' + work + '</dd>' : '') +
      '<dt>Any TD</dt><dd>' + pct(r.td_p || 0) + '</dd>' +
      (r.flag || r.q ? '<dt>News</dt><dd>' + (r.flag ? esc(r.flag) : 'Questionable on the last injury report') + '</dd>' : '') + '</dl>' +
      '<button class="linkbtn" data-ssrm="' + r.id + '">Remove</button></div>';
  };
  let verdict = '';
  if (order.length >= 2) {
    const [a, b] = order, d = a.pts - b.pts;
    SHARES.startsit = () => ({ title: 'Start/sit: ' + order.map((r) => r.name).join(' or ') + '?',
      text: 'Start/sit, Week ' + fanWeek + ' (' + FMT_LABEL[fmt] + '): ' + (d < 1.5 ? 'close call, ' + a.name + ' ' + a.pts.toFixed(1) + ' vs ' + b.name + ' ' + b.pts.toFixed(1) + ' projected points'
        : 'start ' + a.name + ' (' + a.pts.toFixed(1) + ' projected points) over ' + b.name + ' (' + b.pts.toFixed(1) + ')') + (order.length > 2 ? '. Full order: ' + order.map((r) => r.name + ' ' + r.pts.toFixed(1)).join(', ') : '') + '. Projections from Pocket Protector.',
      url: SITE_ABS + '#startsit?p=' + picked.map((r) => r.id).join(',') + '&w=' + fanWeek + '&f=' + fmt });
    verdict = '<div class="panel"><p><b>' + (d < 1.5 ? 'Close call.' : 'Start ' + esc(a.name) + '.') + '</b> ' +
      (d < 1.5 ? esc(a.name) + ' projects just ' + d.toFixed(1) + ' more points than ' + esc(b.name) + ', which is well inside a normal week’s swing. Go with the better matchup, the safer role, or the one with less injury risk.'
        : esc(a.name) + ' projects ' + d.toFixed(1) + ' more points than ' + esc(b.name) + ' in ' + FMT_LABEL[fmt] + ' scoring.') +
      (order.length > 2 ? ' Best to worst: ' + order.map((r) => esc(r.name) + ' ' + r.pts.toFixed(1)).join(', ') + '.' : '') + '</p>' +
      '<p class="shareline">' + shareBtn('startsit', 'Share this call') + '<span class="muted small">Sends a link that opens this exact comparison</span></p></div>';
  }
  const quick = picked.length < 4 ? myRoster.filter((p) => byId[p.id] && !taken.has(p.id)).map((p) => ({ ...byId[p.id], pts: fp(byId[p.id]) })).sort((x, y) => y.pts - x.pts) : [];
  return '<div class="controls">' + '<div class="seg" role="group" aria-label="fwk">' + (FAN_LATE ? [[FAN.cw + 1, 'Week ' + (FAN.cw + 1)], [FAN.cw, 'Wk ' + FAN.cw + ' (MNF)']] : [[FAN.cw, 'Week ' + FAN.cw], [FAN.cw + 1, 'Week ' + (FAN.cw + 1)]]).map(([k, l]) => '<button data-fwk="' + k + '" aria-pressed="' + (k === fanWeek) + '">' + l + '</button>').join('') + '</div></div>' +
    (picked.length ? '<div class="ssgrid">' + picked.map(card).join('') + '</div>' : '<p class="muted" style="margin:6px 0 12px">Pick two to four players to compare for Week ' + fanWeek + '.</p>') +
    (missing ? '<p class="muted small">' + missing + ' of your players ' + (missing > 1 ? 'aren’t' : 'isn’t') + ' projected in Week ' + fanWeek + ' (bye, ruled out or traded).</p>' : '') +
    verdict +
    (quick.length ? '<div class="ssmine"><span class="label">★ From my roster</span><div class="ssmine-list">' + quick.map((r) => '<button type="button" class="ssq" data-ssq="' + r.id + '">' + esc(r.name) + ' <span class="muted">' + r.pos + ' · ' + r.pts.toFixed(1) + '</span></button>').join('') + '</div></div>' : '') +
    (picked.length < 4 ? '<label class="field" style="max-width:420px"><span class="label">' + (picked.length ? 'Add another player' : 'Add a player') + '</span><select id="ss-add"><option value="">Choose…</option>' + options + '</select></label>' : '') +
    (ss.length ? '<p><button class="linkbtn" id="ss-clear">Clear</button></p>' : '') +
    '<p class="muted small" style="margin-top:8px;max-width:64ch">Projected points follow the scoring format above and work across positions, so it handles flex and superflex calls too. Projections are averages: when two players are within about a point and a half, the matchup and the news matter more than the gap.</p>';
}
const FMT_LABEL = { ppr: 'PPR', half: 'half-PPR', std: 'standard' };
// a shared link (#startsit?... or #trade?...) opens that exact comparison; it replaces what was saved here before
function applyFantasyLink(kind, q) {
  const ids = (k, n) => [...new Set((q.get(k) || '').split(',').map((s) => s.trim()).filter((s) => /^[\w.-]{2,24}$/.test(s)))].slice(0, n);
  const f = q.get('f'); if (f && REC_PTS[f] != null) { fmt = f; prefs.set('fmt', fmt); }
  if (kind === 'startsit') {
    const w = +q.get('w'); if (FAN.games.some((r) => r.wk === w)) fanWeek = w;
    ss = ids('p', 4); prefs.set('ss', ss); fanView = 'startsit';
  } else {
    const give = ids('give', 8), get = ids('get', 8).filter((id) => !give.includes(id));
    trade = { give, get }; prefs.set('trade', trade); fanView = 'trade';
  }
}
function wireFantasyExtra(el) {
  const ssAdd = el.querySelector('#ss-add');
  const addSS = (id) => { ss = [...ss.filter((x) => FAN.games.some((r) => r.id === x && r.wk === fanWeek)), id].slice(-4); prefs.set('ss', ss); renderFantasy(); };
  if (ssAdd) ssAdd.onchange = (e) => { if (e.target.value) addSS(e.target.value); };
  el.querySelectorAll('[data-ssq]').forEach((b) => b.onclick = () => addSS(b.dataset.ssq));
  el.querySelectorAll('[data-ssrm]').forEach((b) => b.onclick = () => { ss = ss.filter((x) => x !== b.dataset.ssrm); prefs.set('ss', ss); renderFantasy(); });
  const ssc = el.querySelector('#ss-clear'); if (ssc) ssc.onclick = () => { ss = []; prefs.set('ss', ss); renderFantasy(); };
  for (const key of ['give', 'get']) {
    const sel = el.querySelector('#tr-add-' + key);
    if (sel) sel.onchange = (e) => { if (e.target.value) { trade[key].push(e.target.value); prefs.set('trade', trade); renderFantasy(); } };
  }
  el.querySelectorAll('[data-trm]').forEach((b) => b.onclick = () => { const [key, id] = b.dataset.trm.split(':'); trade[key] = trade[key].filter((x) => x !== id); prefs.set('trade', trade); renderFantasy(); });
  const c = el.querySelector('#tr-clear'); if (c) c.onclick = () => { trade = { give: [], get: [] }; prefs.set('trade', trade); renderFantasy(); };
}
