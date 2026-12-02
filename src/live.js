// ---------- Live scores on the Games tab: ESPN's public scoreboard, read straight from the visitor's browser ----------
// No server and no GitHub Action involved. The page asks ESPN only while the Games tab is on screen, the browser tab is
// visible and a game is in progress (plus one check at each kickoff). Anything going wrong (offline, CORS, rate limit,
// odd data) is swallowed: the normal model cards stay exactly as they are.
const LIVE_SB = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard';
const LIVE_SUM = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=';
const LIVE_EVERY = 25000;          // between scoreboard checks while a game is live
const LIVE_SUM_EVERY = 20000;      // between play-by-play checks for an opened live card
const LIVE_TIMEOUT = 8000, LIVE_MAX_FAILS = 4;
const ESPN_ABBR = { LAR: 'LA', WSH: 'WAS', JAC: 'JAX', LVR: 'LV', OAK: 'LV', SD: 'LAC', STL: 'LA' };   // ESPN code -> ours
const live = { games: {}, at: 0, timer: 0, ago: 0, fails: 0, off: false, busy: false, sum: {}, sumAt: {}, sumBusy: {} };

async function liveGet(url) {
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), LIVE_TIMEOUT);
  try {
    // a plain GET with no custom headers, so the browser never needs a CORS preflight
    const r = await fetch(url, { signal: ctl.signal, credentials: 'omit' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return await r.json();
  } finally { clearTimeout(t); }
}

// ESPN scoreboard -> { our game id: live state } for games on our schedule (teams + kickoff within 36 h)
function liveParse(data) {
  const evs = (data && (Array.isArray(data.events) ? data.events : data.leagues && data.leagues[0] && data.leagues[0].events)) || [];
  const num = (v) => { if (v && typeof v === 'object') v = v.value != null ? v.value : v.displayValue; const n = parseInt(v, 10); return Number.isFinite(n) ? n : null; };
  const ab = (t) => { const a = String((t && t.abbreviation) || '').toUpperCase(); return ESPN_ABBR[a] || a; };
  const out = {};
  for (const ev of Array.isArray(evs) ? evs : []) {
    const c = ev && Array.isArray(ev.competitions) && ev.competitions[0];
    if (!c || !Array.isArray(c.competitors)) continue;
    const H = c.competitors.find((x) => x && x.homeAway === 'home'), A = c.competitors.find((x) => x && x.homeAway === 'away');
    if (!H || !A || !H.team || !A.team) continue;
    const h = ab(H.team), a = ab(A.team), when = Date.parse(ev.date || c.date);
    const g = games.find((x) => x.a === a && x.h === h && Number.isFinite(when) && Math.abs(kickDate(x).getTime() - when) < 36 * 3600e3);
    if (!g) continue;
    const st = c.status || ev.status || {}, ty = st.type || {};
    if (!['pre', 'in', 'post'].includes(ty.state)) continue;
    const sit = (ty.state === 'in' && c.situation) || {}, lp = sit.lastPlay || {}, pr = lp.probability || {};
    const pid = sit.possession == null ? '' : String(sit.possession);
    out[g.id] = {
      ev: String(ev.id || c.id || ''), state: ty.state, name: String(ty.name || ''), detail: String(ty.shortDetail || ty.detail || ''),
      period: num(st.period), clock: String(st.displayClock || ''), hs: num(H.score), as: num(A.score),
      poss: pid && pid === String(H.team.id || H.id) ? g.h : pid && pid === String(A.team.id || A.id) ? g.a : '',
      dd: String(sit.downDistanceText || ''), red: !!sit.isRedZone, last: typeof lp.text === 'string' ? lp.text : '',
      wp: typeof pr.homeWinPercentage === 'number' && pr.homeWinPercentage >= 0 && pr.homeWinPercentage <= 1 ? pr.homeWinPercentage : null,
    };
  }
  return out;
}

function liveClock(x) {
  if (x.state === 'post') return /OT/i.test(x.detail) ? 'Final/OT' : 'Final';
  if (/HALFTIME/.test(x.name) || /^half/i.test(x.detail)) return 'Halftime';
  if (/END_PERIOD|END_OF_PERIOD/.test(x.name) || /^end of/i.test(x.detail)) return x.detail || 'End of quarter';
  if (/DELAY/.test(x.name)) return 'Delayed';
  if (!x.period) return x.detail || 'Live';
  return (x.period > 4 ? (x.period > 5 ? x.period - 4 + 'OT' : 'OT') : 'Q' + x.period) + (x.clock ? ' ' + x.clock : '');
}
function liveAgoText() {
  const s = Math.max(0, Math.round((Date.now() - live.at) / 1000));
  return s < 10 ? 'Updated just now' : s < 60 ? 'Updated ' + s + 's ago' : 'Updated ' + Math.floor(s / 60) + 'm ago';
}

// ESPN play-by-play for one game -> last 5 plays (newest first) + ESPN's live win chance for the home team
function liveSumParse(d) {
  const ps = [];
  if (d && Array.isArray(d.plays)) ps.push(...d.plays);
  const dr = (d && d.drives) || {};
  (Array.isArray(dr.previous) ? dr.previous : []).forEach((x) => (x && Array.isArray(x.plays) ? x.plays : []).forEach((p) => ps.push(p)));
  ((dr.current && Array.isArray(dr.current.plays)) ? dr.current.plays : []).forEach((p) => ps.push(p));
  const seen = new Set(), plays = [];
  for (const p of ps) {
    if (!p || typeof p.text !== 'string' || !p.text) continue;
    const k = p.id || p.sequenceNumber || p.text; if (seen.has(k)) continue; seen.add(k); plays.push(p);
  }
  const per = (p) => { const n = p.period && p.period.number; return n ? (n > 4 ? 'OT' : 'Q' + n) : ''; };
  const wpa = d && Array.isArray(d.winprobability) ? d.winprobability : [], w = wpa.length && wpa[wpa.length - 1] ? wpa[wpa.length - 1].homeWinPercentage : null;
  return {
    plays: plays.slice(-5).reverse().map((p) => ({ text: p.text, when: [per(p), (p.clock && p.clock.displayValue) || ''].filter(Boolean).join(' '),
      dd: (p.start && (p.start.shortDownDistanceText || p.start.downDistanceText)) || '', score: !!p.scoringPlay })),
    wp: typeof w === 'number' && w >= 0 && w <= 1 ? w : null,
  };
}

// paint live state onto whatever game cards are on screen (called after every poll and every Games render)
function liveApply() {
  for (const [id, x] of Object.entries(live.games)) {
    const g = gameById(id), card = document.getElementById('g-' + id);
    if (!g || !card || g.done || x.state === 'pre') continue;   // our own final result always wins
    const rows = card.querySelectorAll('.team-row');
    if (rows.length === 2) {
      [[rows[0], g.a, x.as, x.hs], [rows[1], g.h, x.hs, x.as]].forEach(([row, t, mine, other]) => {
        const sc = row.querySelector('.tscore');
        if (sc) { sc.textContent = mine == null ? '' : mine; sc.classList.toggle('lost', x.state === 'post' && mine != null && other != null && mine < other); }
        row.classList.toggle('has-ball', x.state === 'in' && x.poss === t);
      });
    }
    card.classList.add(x.state === 'in' ? 'is-live' : 'is-final'); card.classList.remove(x.state === 'in' ? 'is-final' : 'is-live');
    let bar = card.querySelector('.livebar');
    if (!bar) { bar = document.createElement('div'); bar.className = 'livebar'; card.querySelector('.teams').after(bar); }
    const sit = x.state === 'in' ? [x.poss ? x.poss + ' ball' : '', x.dd].filter(Boolean).join(' · ') : '';
    bar.innerHTML = '<div class="lb-top"><span class="livebadge' + (x.state === 'post' ? ' fin' : '') + '">' + (x.state === 'in' ? 'Live' : 'Final') + '</span>' +
      '<b class="lb-clock num">' + esc(liveClock(x)) + '</b>' + (sit ? '<span class="lb-dd' + (x.red ? ' red' : '') + '">' + esc(sit) + (x.red ? ' · red zone' : '') + '</span>' : '') +
      '<span class="lb-upd">' + liveAgoText() + '</span></div>' +
      (x.state === 'in' && x.last ? '<p class="lb-play">' + esc(x.last) + '</p>' : x.state === 'post' ? '<p class="lb-play muted">Final from ESPN. The official result and pick grade post on the next site update.</p>' : '');
    // play-by-play slot inside Details (filled when the card is opened)
    const det = card.querySelector('details.gmore');
    if (det && !det.querySelector('.lsum')) { const s = document.createElement('div'); s.className = 'lsum'; s.hidden = true; det.querySelector('summary').after(s); }
    if (det && det.open) liveSummary(id, false);
  }
}
function liveAgo() { document.querySelectorAll('#view-week .lb-upd').forEach((e) => { e.textContent = liveAgoText(); }); }

function liveSumHtml(g, s, x) {
  const wp = s.wp != null ? s.wp : x && x.wp;
  return (wp != null ? '<div class="lwp"><span class="label">Live win chance (ESPN)</span><span class="num">' + esc(g.a) + ' ' + pct(1 - wp) + ' · ' + esc(g.h) + ' ' + pct(wp) + '</span>' +
      '<div class="probbar slim" role="img" aria-label="ESPN live win chance: ' + esc(g.a) + ' ' + pct(1 - wp) + ', ' + esc(g.h) + ' ' + pct(wp) + '"><span class="a" style="width:' + ((1 - wp) * 100).toFixed(1) + '%"></span><span class="h" style="width:' + (wp * 100).toFixed(1) + '%"></span></div></div>' : '') +
    (s.plays.length ? '<p class="label" style="margin:8px 0 4px">Last ' + s.plays.length + ' plays</p><ol class="lplays">' + s.plays.map((p) => '<li' + (p.score ? ' class="score"' : '') + '><span class="muted small">' + esc([p.when, p.dd].filter(Boolean).join(' · ')) + '</span>' + esc(p.text) + '</li>').join('') + '</ol>' : '');
}
async function liveSummary(id, force) {
  const x = live.games[id], g = gameById(id);
  if (!x || !x.ev || !g || live.off || live.sumBusy[id]) return;
  const paint = () => { const box = document.querySelector('#g-' + id + ' .lsum'); if (box && live.sum[id]) { const h = liveSumHtml(g, live.sum[id], x); box.innerHTML = h; box.hidden = !h; } };
  if (!force && live.sum[id] && (x.state !== 'in' || Date.now() - live.sumAt[id] < LIVE_SUM_EVERY)) return paint();
  live.sumBusy[id] = true;
  try { live.sum[id] = liveSumParse(await liveGet(LIVE_SUM + encodeURIComponent(x.ev))); live.sumAt[id] = Date.now(); } catch (e) { /* keep whatever we had; the card stays as it is */ }
  live.sumBusy[id] = false;
  paint();
}
document.addEventListener('toggle', (e) => {
  const d = e.target; if (!d || !d.matches || !d.matches('#view-week details.gmore') || !d.open) return;
  const id = (d.closest('.game') || {}).id; if (id && live.games[id.slice(2)]) liveSummary(id.slice(2), false);
}, true);

// ---------- when to ask ESPN ----------
const liveActive = () => curView === 'week' && document.visibilityState !== 'hidden' && !live.off;
function liveStop() { clearTimeout(live.timer); live.timer = 0; clearInterval(live.ago); live.ago = 0; }
function liveNext(ms) { clearTimeout(live.timer); live.timer = ms == null ? 0 : setTimeout(livePoll, Math.max(0, ms)); }
// our not-final games that are on, about to start, or should have finished in the last few hours
const kt = (g) => kickDate(g).getTime();   // ms (a Date plus a number would concatenate strings)
const liveWindow = (now) => games.filter((g) => !g.done && now >= kt(g) - 10 * 60e3 && now <= kt(g) + 6 * 3600e3);
function livePlan() {
  if (!liveActive()) return liveStop();
  const now = Date.now(), known = Object.values(live.games);
  if (known.some((x) => x.state === 'in')) {
    if (!live.ago) live.ago = setInterval(liveAgo, 5000);
    return liveNext(live.at + LIVE_EVERY - now);
  }
  clearInterval(live.ago); live.ago = 0;
  const open = games.filter((g) => !g.done && !(live.games[g.id] && live.games[g.id].state === 'post'));
  // never asked yet, and something is on (or just ended): ask now
  if (!live.at && liveWindow(now).length) return liveNext(0);
  // a game should have kicked off but ESPN still says it hasn't: look again in a minute (for up to 30 min)
  if (live.at && open.some((g) => now >= kt(g) && now <= kt(g) + 30 * 60e3)) return liveNext(Math.max(60000 - (now - live.at), 0));
  // otherwise: one check right after the next kickoff today, nothing before that
  const nk = open.map(kt).filter((t) => t > now).sort((a, b) => a - b)[0];
  liveNext(nk && nk - now < 8 * 3600e3 ? nk - now + 15000 : null);
}
async function livePoll() {
  live.timer = 0;
  if (!liveActive() || live.busy) return;
  live.busy = true;
  try {
    const got = liveParse(await liveGet(LIVE_SB));
    Object.assign(live.games, got); live.at = Date.now(); live.fails = 0;
    if (curView === 'week') liveApply();
  } catch (e) {
    // offline, blocked by CORS, rate-limited or unreadable: back off, and after a few tries stay quiet for this visit
    live.fails++;
    if (live.fails >= LIVE_MAX_FAILS) { live.off = true; live.busy = false; return liveStop(); }
    live.busy = false;
    return liveNext(LIVE_EVERY * 2 ** live.fails);
  }
  live.busy = false;
  livePlan();
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden') return liveStop();
  if (liveActive() && Object.values(live.games).some((x) => x.state === 'in') && Date.now() - live.at > LIVE_EVERY) return liveNext(0);   // back mid-game: refresh now
  livePlan();
});
