/* League Recap (docs/recap/): type a Sleeper username, pick a league, get a weekly recap with awards, start/sit calls
   from the Pocket Protector model, league power rankings and a shareable season "Wrapped" card.
   Everything runs in the visitor's browser against Sleeper's free public API (https://docs.sleeper.com): nothing is
   saved on any server. Core (the maths) is plain functions so scripts/test_recap.js can test it in Node. */
(function () {
'use strict';

/* ---------- core: pure functions ---------- */
const SLOTS = {
  QB: ['QB'], RB: ['RB'], WR: ['WR'], TE: ['TE'], K: ['K'], DEF: ['DEF'], DL: ['DL'], LB: ['LB'], DB: ['DB'],
  FLEX: ['RB', 'WR', 'TE'], WRRB_FLEX: ['RB', 'WR'], REC_FLEX: ['WR', 'TE'], SUPER_FLEX: ['QB', 'RB', 'WR', 'TE'],
  IDP_FLEX: ['DL', 'LB', 'DB'],
};
const OFFENSE = new Set(['QB', 'RB', 'WR', 'TE']);
const r1 = x => Math.round(x * 10) / 10;
const r2 = x => Math.round(x * 100) / 100;
const sum = a => a.reduce((s, x) => s + x, 0);

// best lineup from a pool of {id, pos, pts}: fixed slots first, then flex slots from the narrowest to the widest
function bestLineup(rosterPositions, pool) {
  const slots = (rosterPositions || []).filter(s => SLOTS[s]);
  const order = slots.map((s, i) => [s, i]).sort((a, b) => SLOTS[a[0]].length - SLOTS[b[0]].length || a[1] - b[1]);
  const left = pool.filter(p => p.pts != null).slice().sort((a, b) => b.pts - a.pts);
  const picked = [];
  for (const [s] of order) {
    const k = left.findIndex(p => SLOTS[s].includes(p.pos));
    if (k >= 0) picked.push(Object.assign({ slot: s }, left.splice(k, 1)[0]));
  }
  return { players: picked, pts: r1(sum(picked.map(p => p.pts))) };
}

function teamsFrom(users, rosters) {
  const byUser = {};
  for (const u of users || []) byUser[u.user_id] = u;
  return (rosters || []).map(r => {
    const u = byUser[r.owner_id] || {};
    const st = r.settings || {};
    const name = ((u.metadata && u.metadata.team_name) || u.display_name || `Team ${r.roster_id}`).trim();
    return {
      rid: r.roster_id, owner: r.owner_id, user: u.display_name || name, name,
      wins: st.wins || 0, losses: st.losses || 0, ties: st.ties || 0,
      pf: (st.fpts || 0) + (st.fpts_decimal || 0) / 100, pa: (st.fpts_against || 0) + (st.fpts_against_decimal || 0) / 100,
      players: r.players || [], starters: r.starters || [], reserve: r.reserve || [],
    };
  });
}

// one week's matchups -> per-team rows with opponent, starters' points and the best lineup they could have set
function weekRows(matchups, rosterPositions, posOf) {
  const rows = (matchups || []).map(m => {
    const pp = m.players_points || {};
    const starters = (m.starters || []).filter(id => id && id !== '0');
    const pool = (m.players || []).map(id => ({ id, pos: posOf(id), pts: pp[id] != null ? pp[id] : 0 }));
    const best = bestLineup(rosterPositions, pool);
    const pts = m.points != null ? m.points : sum(starters.map(id => pp[id] || 0));
    return {
      rid: m.roster_id, mid: m.matchup_id, pts: r2(pts), best: best.pts, left: r1(Math.max(0, best.pts - pts)),
      starters: starters.map(id => ({ id, pts: pp[id] || 0 })),
      bench: (m.players || []).filter(id => !starters.includes(id)).map(id => ({ id, pts: pp[id] || 0 })),
    };
  });
  const byM = {};
  for (const r of rows) if (r.mid != null) (byM[r.mid] = byM[r.mid] || []).push(r);
  for (const g of Object.values(byM)) if (g.length === 2) { g[0].opp = g[1].rid; g[1].opp = g[0].rid; g[0].oppPts = g[1].pts; g[1].oppPts = g[0].pts; }
  return rows;
}

const played = rows => rows.some(r => r.pts > 0);

function weekAwards(rows) {
  const games = rows.filter(r => r.opp != null && r.rid < r.opp).map(a => {
    const b = rows.find(r => r.rid === a.opp);
    const [w, l] = a.pts >= b.pts ? [a, b] : [b, a];
    return { w, l, margin: r1(w.pts - l.pts) };
  });
  const sorted = rows.slice().sort((a, b) => b.pts - a.pts);
  let pow = null;
  for (const r of rows) for (const s of r.starters) if (!pow || s.pts > pow.pts) pow = { id: s.id, pts: s.pts, rid: r.rid };
  let dud = null;   // the lowest-scoring starter on a team that lost
  for (const g of games) for (const s of g.l.starters) if (!dud || s.pts < dud.pts) dud = { id: s.id, pts: s.pts, rid: g.l.rid };
  let benchBoom = null;
  for (const r of rows) for (const s of r.bench) if (!benchBoom || s.pts > benchBoom.pts) benchBoom = { id: s.id, pts: s.pts, rid: r.rid };
  const leftMost = rows.slice().sort((a, b) => b.left - a.left)[0];
  const byMargin = games.slice().sort((a, b) => b.margin - a.margin);
  const median = sorted.length ? sorted[Math.floor((sorted.length - 1) / 2)].pts : 0;
  return {
    games, top: sorted[0], low: sorted[sorted.length - 1], blowout: byMargin[0], close: byMargin[byMargin.length - 1],
    pow, dud, benchBoom, leftMost, median,
    // lost while beating the league median: the week's hard-luck loser
    unlucky: games.filter(g => g.l.pts > median).sort((a, b) => b.l.pts - a.l.pts)[0] || null,
  };
}

// all-play record: each week, a team "beats" every team it outscored
function allPlay(weeks) {
  const ap = {};
  for (const rows of weeks) for (const r of rows) {
    const t = ap[r.rid] = ap[r.rid] || { w: 0, l: 0, t: 0 };
    for (const o of rows) if (o.rid !== r.rid) { if (r.pts > o.pts) t.w++; else if (r.pts < o.pts) t.l++; else t.t++; }
  }
  return ap;
}

function wrapped(rid, weeks, teams, nameOf, opts) {
  opts = opts || {};
  const me = teams.find(t => t.rid === rid);
  const mine = [];
  weeks.forEach((rows, i) => { const r = rows.find(x => x.rid === rid); if (r && r.opp != null) mine.push(Object.assign({ wk: i + 1 }, r)); });
  let w = 0, l = 0, t = 0, close = 0, pf = 0, left = 0;
  const mvp = {}, vs = {};
  for (const g of mine) {
    pf += g.pts; left += g.left;
    if (g.pts > g.oppPts) w++; else if (g.pts < g.oppPts) l++; else t++;
    if (g.pts < g.oppPts && g.oppPts - g.pts < 5) close++;
    for (const s of g.starters) mvp[s.id] = (mvp[s.id] || 0) + s.pts;
    const v = vs[g.opp] = vs[g.opp] || { w: 0, l: 0, pa: 0 };
    if (g.pts > g.oppPts) v.w++; else if (g.pts < g.oppPts) v.l++;
    v.pa += g.oppPts;
  }
  const best = mine.slice().sort((a, b) => b.pts - a.pts)[0];
  const worst = mine.slice().sort((a, b) => a.pts - b.pts)[0];
  const mvpId = Object.keys(mvp).sort((a, b) => mvp[b] - mvp[a])[0];
  const nemesisRid = Object.keys(vs).sort((a, b) => (vs[b].l - vs[b].w) - (vs[a].l - vs[a].w) || vs[b].pa - vs[a].pa)[0];
  const ap = allPlay(weeks.filter(rows => rows.some(r => r.opp != null)))[rid] || { w: 0, l: 0, t: 0 };
  const games = mine.length;
  const apPct = ap.w + ap.l + ap.t ? (ap.w + ap.t / 2) / (ap.w + ap.l + ap.t) : 0;
  const luck = r1((w + t / 2) - apPct * games);
  // rank by points across the league, from the same matchup data
  const pfAll = {};
  weeks.forEach(rows => rows.forEach(r => { if (r.opp != null) pfAll[r.rid] = (pfAll[r.rid] || 0) + r.pts; }));
  const pfRank = 1 + Object.values(pfAll).filter(x => x > pf + 1e-6).length;
  const leftAll = {};
  weeks.forEach(rows => rows.forEach(r => { if (r.opp != null) leftAll[r.rid] = (leftAll[r.rid] || 0) + r.left; }));
  const leftRank = 1 + Object.values(leftAll).filter(x => x > left + 1e-6).length;
  const n = teams.length;
  let persona;
  if (opts.finish === 1) persona = ['League Champion', 'Nobody can take this one away.'];
  else if (pfRank === 1 && luck <= -1) persona = ['Robbed', `Most points in the league, and the schedule still had other plans.`];
  else if (pfRank === 1) persona = ['Points Machine', 'Nobody in the league scored more.'];
  else if (luck >= 2) persona = ['Lucky Goat', `About ${Math.round(luck)} more wins than the points deserved. Don't apologize.`];
  else if (luck <= -2) persona = ['Cursed', `About ${Math.round(-luck)} wins stolen by the schedule.`];
  else if (leftRank === 1) persona = ['Bench Hoarder', `Left more points on the bench than anyone in the league.`];
  else if (close >= 3) persona = ['Heartbreak Kid', `${close} losses by less than 5 points.`];
  else if (pfRank > n - 2) persona = ['Rebuilding Year', 'There is always next season.'];
  else persona = ['Steady Hand', 'No disasters, no miracles, just football.'];
  return {
    team: me ? me.name : '', games, w, l, t, pf: r1(pf), ppg: games ? r1(pf / games) : 0, pfRank, n,
    best: best && { wk: best.wk, pts: best.pts, opp: nameOf(best.opp) }, worst: worst && { wk: worst.wk, pts: worst.pts, opp: nameOf(worst.opp) },
    mvp: mvpId && { id: mvpId, pts: r1(mvp[mvpId]) }, left: r1(left), leftRank, close,
    nemesis: nemesisRid != null && vs[nemesisRid].l ? { name: nameOf(+nemesisRid), w: vs[nemesisRid].w, l: vs[nemesisRid].l } : null,
    ap, luck, persona, finish: opts.finish || null,
    series: mine.map(g => ({ wk: g.wk, pts: g.pts, res: g.pts > g.oppPts ? 'W' : g.pts < g.oppPts ? 'L' : 'T' })),
  };
}

// fantasy points from the model's projected stat line, with the league's own scoring
function projPts(stats, s, pos) {
  if (!stats) return null;
  const [py, ptd, int, ry, rtd, rec, recy, rectd] = stats;
  let p = py * (s.pass_yd || 0) + ptd * (s.pass_td || 0) + int * (s.pass_int || 0) + ry * (s.rush_yd || 0) + rtd * (s.rush_td || 0)
    + rec * (s.rec || 0) + recy * (s.rec_yd || 0) + rectd * (s.rec_td || 0);
  if (pos === 'TE') p += rec * (s.bonus_rec_te || 0);
  if (pos === 'RB') p += rec * (s.bonus_rec_rb || 0);
  if (pos === 'WR') p += rec * (s.bonus_rec_wr || 0);
  return r1(p);
}

// start/sit: the best offensive lineup by projection; kickers, defenses and IDP stay as set
function startSit(team, rosterPositions, scoring, proj, posOf) {
  const offSlots = (rosterPositions || []).filter(s => SLOTS[s] && SLOTS[s].every(p => OFFENSE.has(p)));
  const benchable = new Set(team.reserve || []);
  const pool = team.players.filter(id => !benchable.has(id) && OFFENSE.has(posOf(id))).map(id => ({ id, pos: posOf(id), pts: projPts(proj[id], scoring, posOf(id)) }));
  const cur = new Set(team.starters.filter(id => OFFENSE.has(posOf(id))));
  // on a tie the player already starting keeps the spot
  const withPts = pool.filter(p => p.pts != null).map(p => Object.assign({}, p, { pts: p.pts + (cur.has(p.id) ? 0.001 : 0) }));
  const best = bestLineup(offSlots, withPts);
  best.players.forEach(p => { p.pts = r1(p.pts); });
  best.pts = r1(sum(best.players.map(p => p.pts)));
  const bestIds = new Set(best.players.map(p => p.id));
  const ptsOf = id => { const p = pool.find(x => x.id === id); return p ? p.pts : null; };
  const start = best.players.filter(p => !cur.has(p.id)).map(p => ({ id: p.id, pts: p.pts }));
  const sit = [...cur].filter(id => !bestIds.has(id)).map(id => ({ id, pts: ptsOf(id) })).sort((a, b) => (a.pts ?? -1) - (b.pts ?? -1));
  const curPts = r1(sum([...cur].map(id => ptsOf(id) || 0)));
  return { best, start, sit, gain: r1(best.pts - curPts), curPts, noProj: [...cur].filter(id => ptsOf(id) == null) };
}

function grade(rank, n) {
  const g = ['A+', 'A', 'A-', 'B+', 'B', 'B-', 'C+', 'C', 'C-', 'D', 'F'];
  return g[Math.min(g.length - 1, Math.round((rank - 1) / Math.max(1, n - 1) * (g.length - 1)))];
}

// a small, repeatable random pick so the same league and week always read the same
function seeded(seed) {
  let h = 2166136261;
  for (const c of String(seed)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); }
  return arr => { h = Math.imul(h ^ (h >>> 15), 2246822507); h ^= h >>> 13; return arr[Math.abs(h) % arr.length]; };
}

function recapLines(a, nameOf, playerName, seed) {
  const pick = seeded(seed);
  const T = rid => nameOf(rid), P = id => playerName(id), n = x => r1(x).toFixed(1);
  const out = [];
  if (a.top) out.push(['Top dog', pick([
    `${T(a.top.rid)} put up ${n(a.top.pts)}, the best score of the week.`,
    `${T(a.top.rid)} dropped ${n(a.top.pts)} on the league and would like everyone to notice.`,
    `Nobody touched ${T(a.top.rid)} this week: ${n(a.top.pts)} points.`])]);
  if (a.blowout && a.blowout.margin > 0) out.push(['Blowout', pick([
    `${T(a.blowout.w.rid)} beat ${T(a.blowout.l.rid)} by ${n(a.blowout.margin)}. Someone check on them.`,
    `${T(a.blowout.w.rid)} won by ${n(a.blowout.margin)}. ${T(a.blowout.l.rid)} might want to mute the group chat.`,
    `${n(a.blowout.margin)} points. That's how much ${T(a.blowout.w.rid)} won by over ${T(a.blowout.l.rid)}.`])]);
  if (a.close && a.games.length > 1) out.push(['Nail-biter', pick([
    `${T(a.close.w.rid)} edged ${T(a.close.l.rid)} by ${n(a.close.margin)}. Every waiver claim mattered.`,
    `${T(a.close.l.rid)} lost to ${T(a.close.w.rid)} by just ${n(a.close.margin)}. Brutal.`,
    `${n(a.close.margin)} points separated ${T(a.close.w.rid)} and ${T(a.close.l.rid)}.`])]);
  if (a.pow) out.push(['Player of the week', `${P(a.pow.id)} scored ${n(a.pow.pts)} for ${T(a.pow.rid)}.`]);
  if (a.leftMost && a.leftMost.left >= 5) out.push(['Bench blunder', pick([
    `${T(a.leftMost.rid)} left ${n(a.leftMost.left)} points on the bench.`,
    `${T(a.leftMost.rid)} could have scored ${n(a.leftMost.best)} with the right lineup. They scored ${n(a.leftMost.pts)}.`])]);
  if (a.unlucky) out.push(['Hard luck', `${T(a.unlucky.l.rid)} scored ${n(a.unlucky.l.pts)}, above the league middle, and still lost.`]);
  if (a.dud && a.dud.pts <= 3) out.push(['Dud', `${P(a.dud.id)} gave ${T(a.dud.rid)} ${n(a.dud.pts)} points in a loss.`]);
  if (a.low && a.low !== a.top) out.push(['Basement', pick([
    `${T(a.low.rid)} brought up the rear with ${n(a.low.pts)}.`,
    `${T(a.low.rid)} scored ${n(a.low.pts)}, the lowest of the week. Better days ahead.`])]);
  return out;
}

const Core = { SLOTS, bestLineup, teamsFrom, weekRows, played, weekAwards, allPlay, wrapped, projPts, startSit, grade, recapLines, seeded, r1 };
if (typeof module !== 'undefined' && module.exports) { module.exports = Core; return; }

/* ---------- page ---------- */
const CFG = window.PP_RECAP || {};
const API = 'https://api.sleeper.app/v1';
const SEASON = String(CFG.season || new Date().getFullYear());
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}
const live = {
  user: n => getJSON(`${API}/user/${encodeURIComponent(n)}`),
  leagues: uid => getJSON(`${API}/user/${uid}/leagues/nfl/${SEASON}`),
  league: id => getJSON(`${API}/league/${id}`),
  users: id => getJSON(`${API}/league/${id}/users`),
  rosters: id => getJSON(`${API}/league/${id}/rosters`),
  matchups: (id, wk) => getJSON(`${API}/league/${id}/matchups/${wk}`),
  bracket: id => getJSON(`${API}/league/${id}/winners_bracket`).catch(() => []),
  state: () => getJSON(`${API}/state/nfl`),
  async players() {
    try { return (await getJSON(CFG.players)).p; } catch (e) {
      // our copy is missing: build the same slim list from Sleeper's full one (about 5 MB, once per visit)
      const raw = await getJSON(`${API}/players/nfl`), p = {};
      for (const [id, r] of Object.entries(raw)) if (r && r.position) p[id] = [r.position === 'DEF' ? `${r.first_name} ${r.last_name} D/ST` : (r.full_name || `${r.first_name} ${r.last_name}`), r.position, r.team || '', r.gsis_id || ''];
      return p;
    }
  },
  proj: () => getJSON(CFG.proj).catch(() => null),
};
function demoSource(D) {
  const ok = v => Promise.resolve(JSON.parse(JSON.stringify(v)));
  return {
    user: () => ok(D.user), leagues: () => ok(D.leagues), league: () => ok(D.leagues[0]), users: () => ok(D.users), rosters: () => ok(D.rosters),
    matchups: (id, wk) => ok(D.matchups[wk] || []), bracket: () => ok(D.bracket || []), state: () => ok(D.state), players: () => ok(D.players), proj: () => ok(D.proj),
  };
}

let S = {};   // the loaded league
let src = live;

function setStatus(msg, bad) {
  const el = $('#rc-status');
  el.hidden = !msg; el.textContent = msg || ''; el.classList.toggle('bad', !!bad);
}

async function findLeagues(name) {
  setStatus('Looking up ' + name + '…');
  const u = await src.user(name).catch(() => null);
  if (!u || !u.user_id) { setStatus(`Can't find a Sleeper user called "${name}". Check the spelling, it's the username on your Sleeper profile.`, true); return; }
  const leagues = (await src.leagues(u.user_id).catch(() => [])) || [];
  if (!leagues.length) { setStatus(`${u.display_name || name} has no Sleeper NFL leagues for ${SEASON}.`, true); return; }
  S.user = u;
  store.set('pp_recap_user', name);
  setStatus('');
  const list = $('#rc-leagues');
  list.innerHTML = leagues.map(l => `<button class="lg" data-id="${esc(l.league_id)}"><b>${esc(l.name)}</b><span class="muted small">${esc(l.total_rosters)} teams · ${esc(l.status === 'complete' ? 'season over' : l.status === 'in_season' ? 'in season' : l.status || '')}</span></button>`).join('');
  list.hidden = false;
  if (leagues.length === 1) loadLeague(leagues[0].league_id);
  else list.querySelector('.lg').focus();
}

async function loadLeague(id) {
  setStatus('Loading the league…');
  try {
    const [league, users, rosters, state, players, proj, bracket] = await Promise.all([src.league(id), src.users(id), src.rosters(id), src.state(), src.players(), src.proj(), src.bracket(id)]);
    // the NFL playoffs (season_type "post") or a later season mean every fantasy week is final
    const seasonOver = league.status === 'complete' || (state.season === SEASON && state.season_type === 'post') || +state.season > +SEASON;
    const curWk = seasonOver ? 19 : (state.season === SEASON && state.season_type === 'regular' ? state.week : 0);
    const lastWk = Math.min(18, Math.max(curWk, seasonOver ? (league.settings && league.settings.last_scored_leg) || 17 : curWk));
    const wkList = []; for (let w = 1; w <= lastWk; w++) wkList.push(w);
    setStatus(`Loading ${wkList.length} weeks of matchups…`);
    const ms = await Promise.all(wkList.map(w => src.matchups(id, w).catch(() => [])));
    const posOf = pid => (players[pid] && players[pid][1]) || (/^[A-Z]{2,3}$/.test(pid) ? 'DEF' : '?');
    const weeks = ms.map(m => weekRows(m, league.roster_positions, posOf));
    // weeks before the current one are final; the current week is "so far"
    const finalWeeks = weeks.map((w, i) => (seasonOver || i + 1 < curWk) && played(w));
    S = Object.assign(S, { id, league, users, players, proj, bracket, state, curWk, posOf, weeks, finalWeeks, teams: teamsFrom(users, rosters) });
    S.meRid = (S.teams.find(t => S.user && t.owner === S.user.user_id) || {}).rid;
    setStatus('');
    $('#rc-start').hidden = true;
    $('#rc-out').hidden = false;
    $('#rc-lname').textContent = league.name;
    $('#rc-lmeta').textContent = `${S.teams.length} teams · ${SEASON} season`;
    const u = new URL(location.href);
    if (!S.demo && u.protocol.startsWith('http')) { u.searchParams.set('u', S.user.username || ''); u.searchParams.set('l', id); history.replaceState(null, '', u); }
    fillWeeks();
    showTab(S.tab || 'recap');
  } catch (e) {
    setStatus('Sleeper didn\'t answer just now. Try again in a minute.', true);
    console.error(e);
  }
}

const nameOf = rid => { const t = S.teams.find(x => x.rid === rid); return t ? t.name : '?'; };
const pName = id => (S.players[id] && S.players[id][0]) || (/^[A-Z]{2,3}$/.test(id) ? id + ' D/ST' : 'Unknown player');
const pTag = id => { const p = S.players[id]; return p ? `${p[1]}${p[2] ? ' · ' + p[2] : ''}` : ''; };
const pos = id => `<span class="pos p-${esc(S.posOf(id))}">${esc(S.posOf(id))}</span>`;
const initials = s => esc(String(s).replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '?');
const hue = s => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
const av = name => `<span class="av" style="--h:${hue(name)}">${initials(name)}</span>`;
const f1 = x => (Math.round(x * 10) / 10).toFixed(1);

function fillWeeks() {
  const sel = $('#rc-week');
  const opts = [];
  S.weeks.forEach((w, i) => { if (played(w)) opts.push(`<option value="${i + 1}">Week ${i + 1}${S.finalWeeks[i] ? '' : ' (so far)'}</option>`); });
  sel.innerHTML = opts.join('');
  const lastFinal = S.finalWeeks.lastIndexOf(true) + 1;
  const want = +(new URLSearchParams(location.search).get('w')) || lastFinal || S.weeks.length;
  sel.value = String(want);
  if (!sel.value && sel.options.length) sel.value = sel.options[sel.options.length - 1].value;
}

function showTab(tab) {
  S.tab = tab;
  document.querySelectorAll('.rc-tabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
  document.querySelectorAll('.rc-pane').forEach(p => { p.hidden = p.id !== 'pane-' + tab; });
  $('#rc-weekrow').hidden = tab !== 'recap';
  ({ recap: renderRecap, team: renderTeam, power: renderPower, wrapped: renderWrapped })[tab]();
}

function renderRecap() {
  const wk = +$('#rc-week').value;
  const rows = S.weeks[wk - 1] || [];
  if (!played(rows)) { $('#pane-recap').innerHTML = '<p class="muted">No scores for this week yet.</p>'; return; }
  const a = weekAwards(rows);
  const lines = recapLines(a, nameOf, pName, S.id + ':' + wk);
  S.recapText = `${S.league.name}, Week ${wk}${S.finalWeeks[wk - 1] ? '' : ' (so far)'}\n` + lines.map(([k, v]) => `${k}: ${v}`).join('\n') + `\n\nFull recap: ${CFG.site}recap/`;
  const games = a.games.slice().sort((x, y) => y.w.pts - x.w.pts).map(g => `
    <div class="mu">
      <div class="side win">${av(nameOf(g.w.rid))}<span class="tn">${esc(nameOf(g.w.rid))}</span><b class="num">${f1(g.w.pts)}</b></div>
      <div class="side">${av(nameOf(g.l.rid))}<span class="tn">${esc(nameOf(g.l.rid))}</span><b class="num">${f1(g.l.pts)}</b></div>
    </div>`).join('');
  $('#pane-recap').innerHTML = `
    <div class="panel"><div class="panel-head"><h2>Week ${wk} recap</h2><button class="btn small" id="rc-copy">Copy for the group chat</button></div>
      <ul class="awards">${lines.map(([k, v]) => `<li><span class="label">${esc(k)}</span><p>${esc(v)}</p></li>`).join('')}</ul></div>
    <div class="panel"><h3>Scores</h3><div class="mus">${games}</div></div>`;
  $('#rc-copy').onclick = e => copy(S.recapText, e.target);
}

function renderTeam() {
  const el = $('#pane-team');
  const pick = S.meRid != null ? S.meRid : S.teams[0].rid;
  const sel = `<select id="rc-team" aria-label="Team">${S.teams.map(t => `<option value="${t.rid}"${t.rid === (S.teamRid || pick) ? ' selected' : ''}>${esc(t.name)}</option>`).join('')}</select>`;
  const team = S.teams.find(t => t.rid === (S.teamRid || pick));
  const wk = S.curWk;
  const proj = S.proj && S.proj.season === SEASON && S.proj.weeks && S.proj.weeks[wk];
  let body;
  if (!proj) {
    body = `<p class="muted">The model's projections for Week ${wk || ''} aren't out yet. They update Tuesday, Thursday and Saturday.</p>`;
  } else {
    const ss = startSit(team, S.league.roster_positions, S.league.scoring_settings || {}, proj, S.posOf);
    const all = S.teams.map(t => ({ rid: t.rid, pts: startSit(t, S.league.roster_positions, S.league.scoring_settings || {}, proj, S.posOf).best.pts })).sort((x, y) => y.pts - x.pts);
    const rank = 1 + all.findIndex(x => x.rid === team.rid);
    const row = p => `<tr><td>${pos(p.id)} ${esc(pName(p.id))} <span class="muted small">${esc((S.players[p.id] || [])[2] || '')}</span></td><td class="num">${p.pts == null ? '<span class="muted">no projection</span>' : f1(p.pts)}</td></tr>`;
    const li = (p, cls, word) => `<div class="move"><span class="${cls}">${word}</span> ${pos(p.id)} ${esc(pName(p.id))} <span class="num muted">${p.pts == null ? 'no projection' : f1(p.pts) + ' pts'}</span></div>`;
    const moves = ss.start.length ? `<div class="moves">${ss.start.map(p => li(p, 'in', 'Start')).join('')}${ss.sit.map(p => li(p, 'out', 'Sit')).join('')}<p class="muted small">Worth about ${f1(ss.gain)} projected points.</p></div>` : `<p class="good">This lineup already matches the model's best lineup.</p>`;
    body = `
      <div class="tiles"><div class="tile"><span class="label">Lineup grade</span><b>${grade(rank, all.length)}</b><span class="muted small">${rank} of ${all.length} by projected points</span></div>
      <div class="tile"><span class="label">Best lineup</span><b class="num">${f1(ss.best.pts)}</b><span class="muted small">projected points, offense</span></div></div>
      <div class="panel"><h3>Start/sit for Week ${wk}</h3>${moves}${ss.noProj.length ? `<p class="muted small">No projection for ${ss.noProj.map(id => esc(pName(id))).join(', ')}: out, on bye or not in the model.</p>` : ''}</div>
      <div class="panel"><h3>The model's lineup</h3><table><tbody>${ss.best.players.map(row).join('')}</tbody></table>
      <p class="muted small">Quarterbacks, running backs, receivers and tight ends, scored with your league's settings. Kickers and defenses aren't projected.</p></div>`;
  }
  el.innerHTML = `<div class="panel-head"><h2>Start/sit</h2>${sel}</div>${body}`;
  $('#rc-team').onchange = e => { S.teamRid = +e.target.value; renderTeam(); };
}

function renderPower() {
  const fin = S.weeks.filter((w, i) => S.finalWeeks[i]);
  const ap = allPlay(fin.filter(rows => rows.some(r => r.opp != null)));
  const recent = {};
  fin.slice(-3).forEach(rows => rows.forEach(r => { recent[r.rid] = (recent[r.rid] || 0) + r.pts / Math.min(3, fin.length); }));
  const rows = S.teams.map(t => {
    const a = ap[t.rid] || { w: 0, l: 0, t: 0 };
    const pct = a.w + a.l + a.t ? (a.w + a.t / 2) / (a.w + a.l + a.t) : 0;
    const g = t.wins + t.losses + t.ties;
    return Object.assign({}, t, { ap: a, pct, luck: Core.r1(t.wins + t.ties / 2 - pct * g), recent: recent[t.rid] || 0 });
  });
  const maxR = Math.max(1, ...rows.map(r => r.recent)), maxPf = Math.max(1, ...rows.map(r => r.pf));
  rows.forEach(r => { r.score = 0.5 * r.pct + 0.3 * (r.recent / maxR) + 0.2 * (r.pf / maxPf); });
  rows.sort((a, b) => b.score - a.score);
  $('#pane-power').innerHTML = `<div class="panel"><div class="panel-head"><h2>Power rankings</h2><span class="muted small">All-play record, last 3 weeks and season points</span></div>
    <table class="stack"><thead><tr><th>#</th><th>Team</th><th>Record</th><th>All-play</th><th>Luck</th></tr></thead><tbody>
    ${rows.map((r, i) => `<tr${r.rid === S.meRid ? ' class="me"' : ''}><td class="num">${i + 1}</td><td>${av(r.name)} ${esc(r.name)}</td><td class="num">${r.wins}-${r.losses}${r.ties ? '-' + r.ties : ''}</td><td class="num">${r.ap.w}-${r.ap.l}</td><td class="num ${r.luck >= 1 ? 'good' : r.luck <= -1 ? 'bad' : ''}">${r.luck > 0 ? '+' : ''}${f1(r.luck)}</td></tr>`).join('')}
    </tbody></table><p class="muted small">Luck is actual wins minus the wins your weekly scores would earn against an average schedule.</p></div>`;
}

function finishOf(rid) {
  const b = S.bracket || [];
  const fin = b.find(m => m.p === 1);
  if (!fin || fin.w == null) return null;
  if (fin.w === rid) return 1;
  if (fin.l === rid) return 2;
  const third = b.find(m => m.p === 3);
  if (third && third.w === rid) return 3;
  return null;
}

function renderWrapped() {
  const pick = S.wrapRid != null ? S.wrapRid : (S.meRid != null ? S.meRid : S.teams[0].rid);
  const fin = S.weeks.map((w, i) => (S.finalWeeks[i] ? w : []));
  const W = wrapped(pick, fin, S.teams, nameOf, { finish: finishOf(pick) });
  S.W = W;
  const sel = `<select id="rc-wteam" aria-label="Team">${S.teams.map(t => `<option value="${t.rid}"${t.rid === pick ? ' selected' : ''}>${esc(t.name)}</option>`).join('')}</select>`;
  const done = S.league.status === 'complete' || W.finish;
  $('#pane-wrapped').innerHTML = `<div class="panel-head"><h2>${SEASON} Fantasy Wrapped</h2>${sel}</div>
    ${done ? '' : `<p class="muted small">Season so far, through Week ${S.finalWeeks.lastIndexOf(true) + 1}. Come back after your final for the full card.</p>`}
    <div class="wrapbox"><canvas id="rc-card" width="1080" height="1350" aria-label="Season Wrapped card"></canvas></div>
    <div class="rc-actions"><button class="btn primary" id="rc-save">Save image</button><button class="btn" id="rc-share">Share</button><button class="btn" id="rc-link">Copy link</button></div>
    <p class="muted small" id="rc-note" hidden></p>`;
  drawCard($('#rc-card'), W);
  $('#rc-wteam').onchange = e => { S.wrapRid = +e.target.value; renderWrapped(); };
  $('#rc-save').onclick = () => {
    const a = document.createElement('a');
    a.href = $('#rc-card').toDataURL('image/png');
    a.download = `${W.team.replace(/[^\w]+/g, '-').toLowerCase()}-wrapped-${SEASON}.png`;
    document.body.appendChild(a); a.click(); a.remove();
  };
  const shareBtn = $('#rc-share');
  shareBtn.onclick = () => $('#rc-card').toBlob(async blob => {
    const file = new File([blob], 'wrapped.png', { type: 'image/png' });
    const text = `My ${SEASON} Fantasy Wrapped: ${W.persona[0]}. Get yours at ${CFG.site}recap/`;
    try {
      if (navigator.canShare && navigator.canShare({ files: [file] })) await navigator.share({ files: [file], text });
      else { await navigator.clipboard.writeText(text); note('Sharing pictures isn\'t supported here, so the caption is copied. Save the image and post it with it.'); }
    } catch (e) { if (e.name !== 'AbortError') note('Save the image instead and post it from your photos.'); }
  });
  $('#rc-link').onclick = e => copy(S.demo ? `${CFG.site}recap/` : location.href, e.target);
}
function note(t) { const n = $('#rc-note'); n.hidden = false; n.textContent = t; }

function copy(text, btn) {
  const done = () => { const o = btn.textContent; btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = o; }, 1600); };
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, () => fallback());
  else fallback();
  function fallback() { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); done(); } catch (e) {} t.remove(); }
}

const ord = k => k + (['th', 'st', 'nd', 'rd'][(k % 100 > 10 && k % 100 < 14) ? 0 : Math.min(k % 10, 4) % 4] || 'th');
function drawCard(c, W) {
  const x = c.getContext('2d'), w = c.width, h = c.height;
  const disp = '800 {s}px Rubik, "Trebuchet MS", sans-serif', body = '600 {s}px Manrope, system-ui, sans-serif';
  const font = (f, s) => f.replace('{s}', s);
  const fit = (t, f, s, max) => { x.font = font(f, s); while (x.measureText(t).width > max && s > 20) { s -= 2; x.font = font(f, s); } return s; };
  x.fillStyle = '#0D1120'; x.fillRect(0, 0, w, h);
  // the site's logo: three pens in a yellow pocket
  x.save(); x.translate(56, 52); x.scale(2.4, 2.4);
  x.fillStyle = '#FF5D8F'; roundRect(x, 8, 3.5, 3.4, 12, 1.7); x.fill();
  x.strokeStyle = '#3DDC97'; x.lineWidth = 2.2; x.lineCap = 'round'; x.stroke(new Path2D('M17 15.5V9.5M13.4 9.5h7.2M13.4 9.5V3M20.6 9.5V3'));
  x.fillStyle = '#4DA3FF'; roundRect(x, 22.4, 5.5, 3.4, 10, 1.7); x.fill();
  x.fillStyle = '#FFD23F'; x.fill(new Path2D('M5.5 13.5h21v11.5a4 4 0 0 1-4 4h-13a4 4 0 0 1-4-4z'));
  x.restore();
  x.fillStyle = '#F2F4FF'; x.font = font(disp, 42); x.fillText('Pocket', 150, 112); x.fillStyle = '#FFD23F'; x.fillText('Protector', 150 + x.measureText('Pocket ').width, 112);
  x.fillStyle = '#9098BC'; x.font = font(body, 30); x.fillText(`${SEASON} FANTASY WRAPPED`, 64, 210);
  x.fillStyle = '#F2F4FF'; fit(W.team, disp, 66, w - 128); x.fillText(W.team, 64, 284);
  // persona
  x.fillStyle = '#FFD23F'; roundRect(x, 64, 320, w - 128, 196, 28); x.fill();
  x.fillStyle = '#191304'; fit(W.persona[0], disp, 84, w - 200); x.fillText(W.persona[0], 100, 422);
  x.font = font(body, 32); wrapText(x, W.persona[1], 100, 474, w - 200, 38);
  // record, and a bar for every week (green won, pink lost)
  const rec = `${W.w}-${W.l}${W.t ? '-' + W.t : ''}`;
  x.fillStyle = '#F2F4FF'; x.font = font(disp, 140); x.fillText(rec, 64, 690);
  const recW = x.measureText(rec).width;
  x.fillStyle = '#B9C1DF'; x.font = font(body, 32);
  const fin = W.finish === 1 ? 'Champion' : W.finish === 2 ? 'Runner-up' : W.finish === 3 ? 'Third place' : `${W.ppg.toFixed(1)} points a game`;
  x.fillText(fin, 70, 740);
  const bx = Math.max(64 + recW + 50, 470), bw = w - 64 - bx, top = 572, bh = 150;
  if (W.series.length && bw > 200) {
    const max = Math.max(...W.series.map(g => g.pts), 1), gap = 6, cw0 = (bw - gap * (W.series.length - 1)) / W.series.length;
    W.series.forEach((g, i) => {
      const hh = Math.max(6, g.pts / max * bh);
      x.fillStyle = g.res === 'W' ? '#3DDC97' : g.res === 'L' ? '#FF5D8F' : '#9098BC';
      roundRect(x, bx + i * (cw0 + gap), top + bh - hh, cw0, hh, Math.min(8, cw0 / 2)); x.fill();
    });
    x.fillStyle = '#9098BC'; x.font = font(body, 22); x.fillText('Every week: green won, pink lost', bx, top + bh + 36);
  }
  const leftTxt = W.leftRank === 1 ? 'most in the league' : W.leftRank === W.n ? 'least in the league' : `${ord(W.leftRank)} most of ${W.n}`;
  const stats = [
    ['Points', `${W.pf.toFixed(1)}`, `${ord(W.pfRank)} of ${W.n}`],
    ['MVP', W.mvp ? pName(W.mvp.id) : '-', W.mvp ? `${W.mvp.pts.toFixed(1)} pts as a starter` : ''],
    ['Best week', W.best ? W.best.pts.toFixed(1) : '-', W.best ? `Week ${W.best.wk} vs ${W.best.opp}` : ''],
    ['Left on bench', W.left.toFixed(1), leftTxt],
    ['All-play', `${W.ap.w}-${W.ap.l}`, `luck ${W.luck > 0 ? '+' : ''}${W.luck.toFixed(1)} wins`],
    ['Nemesis', W.nemesis ? W.nemesis.name : 'None', W.nemesis ? `${W.nemesis.w}-${W.nemesis.l} against them` : 'Nobody had your number'],
  ];
  const cw = (w - 128 - 24) / 2, ch = 132;
  stats.forEach(([k, v, sub], i) => {
    const cx = 64 + (i % 2) * (cw + 24), cy = 800 + Math.floor(i / 2) * (ch + 16);
    x.fillStyle = '#161C34'; roundRect(x, cx, cy, cw, ch, 22); x.fill();
    x.fillStyle = '#9098BC'; x.font = font(body, 22); x.fillText(k.toUpperCase(), cx + 26, cy + 38);
    x.fillStyle = '#F2F4FF'; fit(v, disp, 42, cw - 52); x.fillText(v, cx + 26, cy + 86);
    x.fillStyle = '#B9C1DF'; fit(sub, body, 23, cw - 52); x.fillText(sub, cx + 26, cy + 118);
  });
  x.fillStyle = '#FFD23F'; x.font = font(disp, 30);
  x.fillText('pocketprotector.live/recap', 64, h - 44);
  x.fillStyle = '#9098BC'; x.font = font(body, 26); const tag = 'Get your league\'s Wrapped'; x.fillText(tag, w - 64 - x.measureText(tag).width, h - 44);
}
function roundRect(x, a, b, w, h, r) { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); }
function wrapText(x, t, a, b, max, lh) {
  let line = '';
  for (const word of t.split(' ')) {
    const test = line ? line + ' ' + word : word;
    if (x.measureText(test).width > max && line) { x.fillText(line, a, b); line = word; b += lh; } else line = test;
  }
  if (line) x.fillText(line, a, b);
}

async function demo() {
  S = { demo: true };
  src = demoSource(CFG.demoData || await getJSON(CFG.demo));
  S.user = (await src.user()) || {};
  loadLeague('demo');
}

function init() {
  $('#rc-form').addEventListener('submit', e => {
    e.preventDefault();
    const n = $('#rc-user').value.trim();
    if (!n) return;
    S = {}; src = live; findLeagues(n);
  });
  $('#rc-demo').addEventListener('click', demo);
  $('#rc-leagues').addEventListener('click', e => { const b = e.target.closest('.lg'); if (b) loadLeague(b.dataset.id); });
  document.querySelector('.rc-tabs').addEventListener('click', e => { const b = e.target.closest('button[data-tab]'); if (b) showTab(b.dataset.tab); });
  $('#rc-week').addEventListener('change', () => {
    const u = new URL(location.href);
    if (!S.demo && u.protocol.startsWith('http')) { u.searchParams.set('w', $('#rc-week').value); history.replaceState(null, '', u); }
    renderRecap();
  });
  $('#rc-back').addEventListener('click', () => { $('#rc-out').hidden = true; $('#rc-start').hidden = false; });
  const q = new URLSearchParams(location.search);
  const saved = q.get('u') || store.get('pp_recap_user');
  if (saved) $('#rc-user').value = saved;
  if (CFG.autoDemo) demo();
  else if (q.get('u') && q.get('l')) { S = {}; src.user(q.get('u')).then(u => { S.user = u || {}; loadLeague(q.get('l')); }).catch(() => setStatus('Sleeper didn\'t answer just now. Try again in a minute.', true)); }
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
