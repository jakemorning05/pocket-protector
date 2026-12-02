// ---------- Player Impact Ratings (pipeline/player_impact.py -> docs/data/impact.json + impact_games.json, loaded on demand) ----------
// rows: [pid, team, opp | games played, rating, EPA (per game for season), WPA %, success % (defense: stop %), line, PPR pts (per game), flag b/s]
let IMPACT = null, IMPACT_G = null;
let impMode = prefs.get('impMode', 'week'), impPos = prefs.get('impPos', 'ALL'), impWeek = 0, impFlags = false, impMore = false;
const IMP_DEF = ['DL', 'LB', 'DB'];
const irTier = (r) => r >= 90 ? 'elite' : r >= 75 ? 'strong' : r >= 50 ? 'solid' : 'rough';
const irName = (r) => ({ elite: 'Elite', strong: 'Strong', solid: 'Solid', rough: 'Rough' })[irTier(r)];
const irBadge = (r) => '<span class="irb t-' + irTier(r) + '" title="Impact Rating ' + r + ' of 100 (' + irName(r) + ')">' + r + '</span>';
const sgn = (v, d = 1) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
const shortName = (n) => { const t = String(n || '').split(' '); return t.length > 1 ? t[0][0] + '. ' + t.slice(1).join(' ') : n; };
const impValue = (r) => r[4] + r[5] / 10;   // EPA + 10 x WPA: what orders the Top 5 (and each game's Top 3)

// finished game cards: a Top performers strip (top 3 by value added), full lines + the dud inside Details
function impactStrip(g) {
  const x = IMPACT_G && IMPACT_G[g.id]; if (!x || !x.top || !x.top.length) return '';
  return '<div class="perf"><p class="perf-h">Top performers</p>' + x.top.map((e) => '<div class="perf-row" title="' + esc(e[1] + ' (' + e[2] + ', ' + e[3] + '): ' + e[5] + ' · EPA ' + sgn(e[6]) + ' · WPA ' + sgn(e[7], 0) + '%') + '">' +
    irBadge(e[4]) + '<span class="perf-n"><b>' + esc(shortName(e[1])) + '</b>' + myStar(e[1]) + ' <span class="muted">' + esc(e[2] + ' · ' + e[3]) + '</span></span>' +
    '<span class="perf-e num">' + sgn(e[6]) + ' EPA</span><span class="perf-l">' + esc(e[5]) + '</span><span class="perf-e num">' + sgn(e[7], 0) + '% WP</span></div>').join('') + '</div>';
}
function impactDetails(g) {
  const x = IMPACT_G && IMPACT_G[g.id]; if (!x || !x.top || !x.top.length) return '';
  const row = (e, lab) => '<li>' + irBadge(e[4]) + ' <b>' + esc(e[1]) + '</b> <span class="muted small">' + esc(e[2] + ' · ' + e[3]) + (lab ? ' · ' + lab : '') + '</span><br><span class="small">' + esc(e[5]) + ' · EPA ' + sgn(e[6]) + ' · WPA ' + sgn(e[7], 0) + '%</span></li>';
  return '<div class="impd"><p class="label">Impact Ratings</p><ol class="impl">' + x.top.map((e) => row(e)).join('') + (x.dud ? row(x.dud, 'rough day') : '') + '</ol>' +
    '<p class="muted small">0–100 vs. qualified 2023–25 games at the same position. <a href="#impact">Leaderboard</a></p></div>';
}
function impactApply() {
  if (!IMPACT_G) return;
  for (const card of document.querySelectorAll('#view-week .game.done')) {
    const g = gameById(card.id.slice(2)); if (!g || card.querySelector('.perf')) continue;
    const s = impactStrip(g); if (!s) continue;
    (card.querySelector('.gline') || card.querySelector('.teams')).insertAdjacentHTML('afterend', s);
    const det = card.querySelector('details.gmore'), d = impactDetails(g);
    if (det && d) det.querySelector('summary').insertAdjacentHTML('afterend', d);
  }
}
function impactCards() {   // called after each Games render: finished games on screen -> load the small file once, then paint
  if (!document.querySelector('#view-week .game.done')) return;
  if (IMPACT_G) return impactApply();
  loadData('impact_games').then(() => { if (curView === 'week') impactApply(); }).catch(() => {});
}

// ---------- Stats tab: Player Impact leaderboard ----------
function impTop5(wk) {
  const rows = (IMPACT.weeks[wk] || []).slice().sort((a, b) => impValue(b) - impValue(a)).slice(0, 5);
  SHARES.impact = () => ({ title: 'Week ' + wk + ' Impact Top 5',
    text: 'Week ' + wk + ' Impact Top 5 (Pocket Protector Impact Ratings, 0–100):\n' + rows.map((r, i) => (i + 1) + '. ' + IMPACT.players[r[0]][0] + ' (' + IMPACT.players[r[0]][1] + ', ' + r[1] + ') ' + r[3] + ': ' + r[7]).join('\n'),
    url: SITE_ABS + '#impact' });
  return '<div class="panel top5"><div class="panel-head"><h3>Week ' + wk + ' Impact Top 5</h3><span class="muted small">Most value added (EPA + win probability)</span></div>' +
    '<ol class="t5">' + rows.map((r) => { const p = IMPACT.players[r[0]];
      return '<li>' + irBadge(r[3]) + '<div class="t5-m"><b>' + esc(p[0]) + '</b>' + myStar(p[0]) + ' <span class="muted small">' + esc(p[1] + ' · ' + r[1] + ' vs ' + r[2]) + '</span><span class="small">' + esc(r[7]) + '</span></div>' +
        '<span class="t5-v num">' + sgn(r[4]) + ' EPA<br><span class="muted">' + sgn(r[5], 0) + '% WP</span></span></li>'; }).join('') + '</ol>' +
    '<p class="shareline">' + shareBtn('impact', 'Share the Top 5') + '<span class="muted small">Copies the list with a link (or opens your phone’s share sheet)</span></p></div>';
}
function impRow(r, i, season) {
  const p = IMPACT.players[r[0]] || ['?', '?'], def = IMP_DEF.includes(p[1]);
  const flag = r[9] === 'b' ? '<span class="impflag buy" title="Impact well above his fantasy-points rank">Buy low</span>' : r[9] === 's' ? '<span class="impflag sell" title="Fantasy points well above his impact">Sell high</span>' : '';
  return '<div class="irow">' + '<span class="irk muted">' + (i + 1) + '</span>' + irBadge(r[3]) +
    '<div class="irm"><p><span class="pname">' + esc(p[0]) + '</span>' + myStar(p[0]) + '<span class="ppos pos-' + esc(p[1]) + '">' + esc(p[1]) + ' · ' + esc(r[1]) + '</span>' +
    '<span class="muted small"> ' + (season ? r[2] + ' g' : 'vs ' + esc(r[2])) + '</span>' + flag + '</p>' +
    '<p class="small">' + esc(r[7] || '') + '</p>' +
    '<p class="small muted num">EPA' + (season ? '/g ' : ' ') + sgn(r[4]) + ' · WPA' + (season ? '/g ' : ' ') + sgn(r[5], 0) + '%' + (r[6] != null ? ' · ' + (def ? 'stops ' : 'success ') + r[6] + '%' : '') +
    (r[8] != null ? ' · ' + r[8].toFixed(1) + (season ? ' PPR/g' : ' PPR') : '') + '</p></div></div>';
}
function renderImpact(el, head) {
  if (!IMPACT) {
    el.innerHTML = head + '<div class="lzload" role="status" aria-live="polite"><span class="spin" aria-hidden="true"></span>Loading Impact Ratings…</div>';
    loadData('impact').then(() => { if (curView === 'stats') renderStats(); }).catch(() => {
      if (curView !== 'stats') return;
      el.innerHTML = head + '<div class="panel lzfail" role="alert"><p><b>Couldn’t load Impact Ratings.</b> Check your connection, then try again.</p><button class="btn" type="button">Try again</button></div>';
      el.querySelector('.lzfail button').onclick = () => renderStats();
    });
    return;
  }
  const wks = Object.keys(IMPACT.weeks).map(Number).sort((a, b) => a - b);
  if (!wks.length) { el.innerHTML = head + '<p class="muted">Impact Ratings appear after the first week of games.</p>'; return; }
  if (!wks.includes(impWeek)) impWeek = wks[wks.length - 1];
  const season = impMode === 'season';
  let rows = season ? IMPACT.season_rows : IMPACT.weeks[impWeek] || [];
  const pos = (r) => (IMPACT.players[r[0]] || [])[1];
  rows = rows.filter((r) => impPos === 'ALL' || (impPos === 'DEF' ? IMP_DEF.includes(pos(r)) : pos(r) === impPos));
  if (impFlags) rows = rows.filter((r) => r[9]);
  if (myFilterOn()) rows = rows.filter((r) => onRoster(r[0]) || isMine((IMPACT.players[r[0]] || [])[0]));
  const shown = impMore ? rows : rows.slice(0, 25);
  const buys = IMPACT.season_rows.filter((r) => r[9] === 'b').slice(0, 5), sells = IMPACT.season_rows.filter((r) => r[9] === 's').sort((a, b) => b[8] - a[8]).slice(0, 5);
  const mini = (xs) => xs.map((r) => '<li>' + irBadge(r[3]) + ' <b>' + esc(IMPACT.players[r[0]][0]) + '</b>' + myStar(IMPACT.players[r[0]][0]) + ' <span class="muted small">' + esc(IMPACT.players[r[0]][1] + ' · ' + r[1]) + ' · ' + r[8].toFixed(1) + ' PPR/g</span></li>').join('');
  el.innerHTML = head +
    '<p class="intro">Impact Ratings (0–100) grade every qualified game on EPA, win probability added, success rate and usage, against ' + esc(IMPACT.ref) + ' games at the same position. ' +
    '<span class="irb t-elite">90+</span> Elite · <span class="irb t-strong">75–89</span> Strong · <span class="irb t-solid">50–74</span> Solid · <span class="irb t-rough">&lt;50</span> Rough. Through Week ' + IMPACT.thru + '.</p>' +
    impTop5(season ? wks[wks.length - 1] : impWeek) +
    '<div class="controls">' + segBtns('imode', impMode, [['week', 'Week'], ['season', 'Season']]) +
    (season ? '' : '<label class="field" style="min-width:0"><span class="label">Week</span><select id="imp-wk">' + wks.slice().reverse().map((w) => '<option value="' + w + '"' + (w === impWeek ? ' selected' : '') + '>Week ' + w + '</option>').join('') + '</select></label>') +
    segBtns('ipos', impPos, [['ALL', 'All'], ['QB', 'QB'], ['RB', 'RB'], ['WR', 'WR'], ['TE', 'TE'], ['DEF', 'DEF']]) +
    '<button type="button" class="mytoggle" id="imp-flags" aria-pressed="' + impFlags + '">Buy / sell only</button>' + myToggle() + '</div>' +
    (season && !impFlags && (buys.length || sells.length) ? '<div class="impmm"><div class="panel"><h3>Buy low</h3><p class="muted small">Impact far above his fantasy points</p><ol class="impl">' + mini(buys) + '</ol></div>' +
      '<div class="panel"><h3>Sell high</h3><p class="muted small">Fantasy points far above his impact</p><ol class="impl">' + mini(sells) + '</ol></div></div>' : '') +
    '<div class="panel"><div class="panel-head"><h3>' + (season ? 'Season to date' : 'Week ' + impWeek) + (impPos === 'ALL' ? '' : ' · ' + impPos) + '</h3><span class="muted small">' + rows.length + ' rated player' + (rows.length === 1 ? '' : 's') + '</span></div>' +
    (shown.length ? '<div class="ilist">' + shown.map((r, i) => impRow(r, i, season)).join('') + '</div>' : '<p class="muted">No players match these filters.</p>') +
    (rows.length > 25 ? '<div class="tablefoot">' + showMoreBtn('imp-more', impMore ? 'Show top 25' : 'Show all ' + rows.length) + '</div>' : '') + '</div>' +
    '<details class="howto"><summary>How Impact Ratings work</summary><div class="muted small">' +
    '<p><b>Offense</b> (QB, RB, WR, TE): every pass, run and target a player was part of. EPA (expected points added; QBs use qb_epa) ' + Math.round(IMPACT.weights.off.epa * 100) + '%, win probability added ' + Math.round(IMPACT.weights.off.wpa * 100) + '%, success rate ' + Math.round(IMPACT.weights.off.sr * 100) + '%, and share of his team’s plays ' + Math.round(IMPACT.weights.off.vol * 100) + '%.</p>' +
    '<p><b>Defense</b> (DL, LB, DB): impact plays (sack 1, interception 1.5, forced fumble 1.25, tackle for loss 0.5, pass defensed 0.5) ' + Math.round(IMPACT.weights.def.imp * 100) + '%, EPA taken away on those plays ' + Math.round(IMPACT.weights.def.epa * 100) + '%, win probability taken away ' + Math.round(IMPACT.weights.def.wpa * 100) + '%, share of tackles that stopped a play ' + Math.round(IMPACT.weights.def.stop * 100) + '%, and snap share ' + Math.round(IMPACT.weights.def.vol * 100) + '%.</p>' +
    '<p>Each part is compared with qualified ' + esc(IMPACT.ref) + ' regular-season games (or seasons) at the same position; the rating is the share of those a player beat. Minimums per game: QB ' + IMPACT.min_game.QB + ' plays, RB ' + IMPACT.min_game.RB + ', WR ' + IMPACT.min_game.WR + ', TE ' + IMPACT.min_game.TE + ', defenders ' + IMPACT.min_game.DL + ' snaps. ' +
    'The Top 5 and each game’s top performers are the players who added the most value in points (EPA plus 10 × win probability added). Buy low / sell high flags offensive players whose rating sits far above or below where their fantasy points rank at the position. Data: nflverse play-by-play, updated ' + esc(IMPACT.asof) + '.</p></div></details>';
  const ws = el.querySelector('#imp-wk'); if (ws) ws.onchange = (e) => { impWeek = +e.target.value; impMore = false; renderStats(); };
  el.querySelectorAll('[data-imode]').forEach((b) => b.onclick = () => { impMode = b.dataset.imode; prefs.set('impMode', impMode); impMore = false; renderStats(); });
  el.querySelectorAll('[data-ipos]').forEach((b) => b.onclick = () => { impPos = b.dataset.ipos; prefs.set('impPos', impPos); impMore = false; renderStats(); });
  el.querySelector('#imp-flags').onclick = () => { impFlags = !impFlags; impMore = false; renderStats(); };
  const mb = el.querySelector('#imp-more'); if (mb) mb.onclick = () => { impMore = !impMore; renderStats(); };
}
