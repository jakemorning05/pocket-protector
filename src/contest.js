/* Beat the Model: pick every game, see the model's call, track who was right.
   Picks are kept in this browser (localStorage). If PP_CONTEST.api is set, they're also saved to the leaderboard service
   (contest_api/) and a public leaderboard shows. The pure scoring code (Core) is exported for node tests. */
const Core = (() => {
  const started = (g, now) => new Date(g.k).getTime() <= now;
  // your and the model's record in one week; a game you didn't pick counts as a miss once it's final, a tie counts for nobody
  function weekStats(games, picks, wk) {
    const gs = games.filter(g => g.wk === wk);
    const s = { wk, n: gs.length, picked: 0, final: 0, you: 0, model: 0, missed: 0, agree: 0, done: gs.length > 0 };
    for (const g of gs) {
      const p = picks[g.id];
      if (p) { s.picked++; if (p === g.mp) s.agree++; }
      if (!g.w) { s.done = false; continue; }
      s.final++;
      if (g.w === 'TIE') continue;
      if (!p) s.missed++;
      else if (p === g.w) s.you++;
      if (g.mp === g.w) s.model++;
    }
    s.verdict = !s.final ? '' : s.you > s.model ? 'you' : s.you < s.model ? 'model' : 'tie';
    return s;
  }
  // every week you made at least one pick in, added up
  function seasonStats(games, picks) {
    const wks = [...new Set(games.map(g => g.wk))].sort((a, b) => a - b);
    const rows = wks.map(w => weekStats(games, picks, w)).filter(s => s.picked > 0);
    const sum = k => rows.reduce((t, r) => t + r[k], 0);
    const t = { weeks: rows, final: sum('final'), you: sum('you'), model: sum('model'), won: 0, lost: 0, tied: 0 };
    for (const r of rows) if (r.done) { if (r.verdict === 'you') t.won++; else if (r.verdict === 'model') t.lost++; else t.tied++; }
    return t;
  }
  // the week to open on: the first one with a game still to start, otherwise the last week
  function defaultWeek(games, now) {
    const open = games.find(g => !started(g, now));
    return open ? open.wk : (games.length ? games[games.length - 1].wk : 0);
  }
  // the week's last game by kickoff: its total points break ties on the leaderboard
  const tbGame = (games, wk) => games.filter(g => g.wk === wk).slice(-1)[0] || null;
  return { started, weekStats, seasonStats, defaultWeek, tbGame };
})();
if (typeof module !== 'undefined') module.exports = Core;

if (typeof document !== 'undefined') (() => {
const CFG = window.PP_CONTEST || {};
const KEY = `pp_contest_${CFG.season}`;
const $ = s => document.querySelector(s);
const NAMES = {
  ARI: ['Arizona', 'Cardinals'], ATL: ['Atlanta', 'Falcons'], BAL: ['Baltimore', 'Ravens'], BUF: ['Buffalo', 'Bills'], CAR: ['Carolina', 'Panthers'],
  CHI: ['Chicago', 'Bears'], CIN: ['Cincinnati', 'Bengals'], CLE: ['Cleveland', 'Browns'], DAL: ['Dallas', 'Cowboys'], DEN: ['Denver', 'Broncos'],
  DET: ['Detroit', 'Lions'], GB: ['Green Bay', 'Packers'], HOU: ['Houston', 'Texans'], IND: ['Indianapolis', 'Colts'], JAX: ['Jacksonville', 'Jaguars'],
  KC: ['Kansas City', 'Chiefs'], LV: ['Las Vegas', 'Raiders'], LAC: ['Los Angeles', 'Chargers'], LA: ['Los Angeles', 'Rams'], MIA: ['Miami', 'Dolphins'],
  MIN: ['Minnesota', 'Vikings'], NE: ['New England', 'Patriots'], NO: ['New Orleans', 'Saints'], NYG: ['New York', 'Giants'], NYJ: ['New York', 'Jets'],
  PHI: ['Philadelphia', 'Eagles'], PIT: ['Pittsburgh', 'Steelers'], SF: ['San Francisco', '49ers'], SEA: ['Seattle', 'Seahawks'], TB: ['Tampa Bay', 'Buccaneers'],
  TEN: ['Tennessee', 'Titans'], WAS: ['Washington', 'Commanders'],
};
const nick = t => (NAMES[t] || [t, t])[1];
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const rec = (w, l) => `${w}-${l}`;

let D = null, wk = 0, st = load(), saveTimer = 0;
if (CFG.demoPicks && !Object.keys(st.picks).length) st.picks = { ...CFG.demoPicks };   // the preview's sample picks
function load() { try { return Object.assign({ picks: {}, tb: {}, name: '', token: '' }, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { return { picks: {}, tb: {}, name: '', token: '' }; } }
function store() { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) { /* private mode: picks last for this visit */ } }
const now = () => Date.now();

function when(g) {
  const d = new Date(g.k);
  return d.toLocaleString([], { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}

function renderScore() {
  const s = Core.seasonStats(D.games, st.picks), [mw, ml, mfirst] = D.model || [0, 0, 0];
  const mpct = mw + ml ? Math.round(mw / (mw + ml) * 100) : 0;
  const yours = s.final ? `<div><span class="muted small">You vs the model</span><b>${s.you} to ${s.model}</b><span class="muted small">${s.final} game${s.final === 1 ? '' : 's'} final${s.won + s.lost + s.tied ? ` · weeks won ${s.won}-${s.lost}${s.tied ? '-' + s.tied : ''}` : ''}</span></div>`
    : `<div><span class="muted small">Your picks</span><b>${Object.keys(st.picks).length ? Object.keys(st.picks).length + ' made' : 'None yet'}</b><span class="muted small">Scores show once games are final</span></div>`;
  $('#ct-score').innerHTML = yours + (mw + ml ? `<div><span class="muted small">The model${mfirst ? ' since Week ' + mfirst : ' this season'}</span><b>${rec(mw, ml)}</b><span class="muted small">${mpct}% of its picks right</span></div>` : '');
}

function renderWeeks() {
  const wks = [...new Set(D.games.map(g => g.wk))];
  $('#ct-weeks').innerHTML = wks.map(w => {
    const s = Core.weekStats(D.games, st.picks, w);
    const tag = s.done && s.picked ? (s.verdict === 'you' ? ' ✓' : s.verdict === 'model' ? ' ✗' : ' =') : '';
    return `<button role="tab" data-wk="${w}" aria-selected="${w === wk}">Week ${w}${tag}</button>`;
  }).join('');
}

function gameCard(g) {
  const p = st.picks[g.id], lock = Core.started(g, now()), show = p || lock;
  const side = t => {
    const cls = ['ct-team', p === t ? 'mine' : '', g.w && g.w === t ? 'won' : '', g.w && g.w !== t && g.w !== 'TIE' ? 'lost' : ''].join(' ');
    const sc = g.w ? `<b class="sc">${t === g.h ? g.hs : g.as}</b>` : '';
    return `<button class="${cls}" data-g="${g.id}" data-t="${t}" ${lock ? 'disabled' : ''} aria-pressed="${p === t}"><span class="ab">${t}</span><span class="nm">${nick(t)}</span>${sc}</button>`;
  };
  let foot = '';
  if (show) {
    const mine = p ? (g.w ? (g.w === 'TIE' ? 'Tie' : p === g.w ? '<span class="good">You got it</span>' : '<span class="bad">You missed</span>') : p === g.mp ? 'You agree with the model' : '<span class="hot">You’re fading the model</span>') : (lock ? '<span class="bad">No pick</span>' : '');
    const mres = g.w && g.w !== 'TIE' ? (g.mp === g.w ? ' <span class="good">✓</span>' : ' <span class="bad">✗</span>') : '';
    foot = `<div class="ct-foot"><span>Model: <b>${nick(g.mp)}</b> ${g.pp}%${mres}${!lock ? ' <span class="muted">(can change until kickoff)</span>' : ''}</span><span>${mine}</span></div>`;
  } else foot = '<div class="ct-foot muted"><span>Pick to see the model’s call</span></div>';
  const status = g.w ? 'Final' : lock ? 'Locked' : when(g);
  return `<div class="ct-game${lock ? ' locked' : ''}"><div class="ct-when muted small">${status}</div><div class="ct-sides">${side(g.a)}<span class="at">at</span>${side(g.h)}</div>${foot}</div>`;
}

function renderWeek() {
  const gs = D.games.filter(g => g.wk === wk), s = Core.weekStats(D.games, st.picks, wk);
  const left = gs.filter(g => !Core.started(g, now()) && !st.picks[g.id]).length;
  let note = '';
  if (s.final) note = `Week ${wk}${s.done ? '' : ' so far'}: you ${s.you}, model ${s.model}${s.missed ? ` · ${s.missed} missed` : ''}. ${s.done ? (s.verdict === 'you' ? 'You beat the model.' : s.verdict === 'model' ? 'The model won this one.' : 'Dead even.') : ''}`;
  else if (s.picked) note = `${s.picked} of ${s.n} picked${left ? `, ${left} to go` : ''}. You agree with the model on ${s.agree}.`;
  else note = `${s.n} games. Picks lock at each kickoff.`;
  $('#ct-weeknote').textContent = note;
  $('#ct-games').innerHTML = gs.map(gameCard).join('');
  const tg = Core.tbGame(D.games, wk);
  if (tg && CFG.api) {
    const lock = Core.started(tg, now());
    $('#ct-tb').innerHTML = `<label class="small">Tiebreaker: total points in ${nick(tg.a)} at ${nick(tg.h)} <input id="ct-tbin" type="number" min="0" max="150" inputmode="numeric" value="${st.tb[wk] ?? ''}" ${lock ? 'disabled' : ''}></label>`;
  } else $('#ct-tb').innerHTML = '';
  renderShare();
}

function render() { renderScore(); renderWeeks(); renderWeek(); renderBoard(); }

function pick(gid, team) {
  const g = D.games.find(x => x.id === gid);
  if (!g || Core.started(g, now())) return;
  if (st.picks[gid] === team) delete st.picks[gid]; else st.picks[gid] = team;
  store(); render(); queueSave();
}

// ---- the share card ----
function cardData() {
  const s = Core.weekStats(D.games, st.picks, wk);
  return { s, gs: D.games.filter(g => g.wk === wk) };
}
function renderShare() {
  const { s } = cardData();
  $('#ct-share').hidden = !s.picked;
  if (s.picked) drawCard($('#ct-card'));
}
function drawCard(c) {
  const { s, gs } = cardData(), x = c.getContext('2d'), w = c.width, h = c.height;
  const disp = '800 {s}px Rubik, "Trebuchet MS", sans-serif', body = '600 {s}px Manrope, system-ui, sans-serif', font = (f, z) => f.replace('{s}', z);
  x.fillStyle = '#0D1120'; x.fillRect(0, 0, w, h);
  x.save(); x.translate(56, 52); x.scale(2.4, 2.4);
  x.fillStyle = '#FF5D8F'; rr(x, 8, 3.5, 3.4, 12, 1.7); x.fill();
  x.strokeStyle = '#3DDC97'; x.lineWidth = 2.2; x.lineCap = 'round';
  x.beginPath(); x.moveTo(17, 15.5); x.lineTo(17, 9.5); x.moveTo(13.4, 9.5); x.lineTo(20.6, 9.5); x.moveTo(13.4, 9.5); x.lineTo(13.4, 3); x.moveTo(20.6, 9.5); x.lineTo(20.6, 3); x.stroke();
  x.fillStyle = '#4DA3FF'; rr(x, 22.4, 5.5, 3.4, 10, 1.7); x.fill();
  x.fillStyle = '#FFD23F'; x.beginPath(); x.moveTo(5.5, 13.5); x.lineTo(26.5, 13.5); x.lineTo(26.5, 25); x.arcTo(26.5, 29, 22.5, 29, 4); x.lineTo(9.5, 29); x.arcTo(5.5, 29, 5.5, 25, 4); x.closePath(); x.fill();
  x.restore();
  x.fillStyle = '#F2F4FF'; x.font = font(disp, 42); x.fillText('Pocket', 150, 112); x.fillStyle = '#FFD23F'; x.fillText('Protector', 150 + x.measureText('Pocket ').width, 112);
  x.fillStyle = '#9098BC'; x.font = font(body, 30); x.fillText(`BEAT THE MODEL · WEEK ${wk}`, 64, 210);
  // headline box
  let head, sub;
  if (s.final) {
    head = s.done ? (s.verdict === 'you' ? 'I beat the model' : s.verdict === 'model' ? 'The model got me' : 'Dead even') : (s.you > s.model ? 'Beating the model' : s.you < s.model ? 'Chasing the model' : 'Neck and neck');
    sub = `Me ${s.you}, model ${s.model}${s.done ? '' : ` with ${s.n - s.final} to play`}`;
  } else {
    head = 'My picks are in';
    sub = s.agree === s.picked ? `I agree with the model on all ${s.picked}` : `Fading the model on ${s.picked - s.agree} of ${s.picked}`;
  }
  x.fillStyle = '#FFD23F'; rr(x, 64, 250, w - 128, 210, 28); x.fill();
  x.fillStyle = '#191304'; let z = 92; x.font = font(disp, z); while (x.measureText(head).width > w - 200 && z > 40) { z -= 4; x.font = font(disp, z); }
  x.fillText(head, 100, 360); x.font = font(body, 36); x.fillText(sub, 100, 420);
  // a tile per game: your pick, green right, pink wrong, outlined when you faded the model
  const cols = 4, gap = 16, tw = (w - 128 - gap * (cols - 1)) / cols, th = 104, top = 500;
  gs.slice(0, 16).forEach((g, i) => {
    const p = st.picks[g.id], cx = 64 + (i % cols) * (tw + gap), cy = top + Math.floor(i / cols) * (th + gap);
    const ok = p && g.w && g.w !== 'TIE' ? p === g.w : null;
    x.fillStyle = ok === true ? '#1E5E46' : ok === false ? '#6A2340' : '#161C34'; rr(x, cx, cy, tw, th, 18); x.fill();
    if (p && p !== g.mp) { x.strokeStyle = '#FFD23F'; x.lineWidth = 4; rr(x, cx + 2, cy + 2, tw - 4, th - 4, 16); x.stroke(); }
    x.fillStyle = '#F2F4FF'; x.font = font(disp, 40); x.fillText(p || '–', cx + 22, cy + 56);
    x.fillStyle = '#B9C1DF'; x.font = font(body, 21); x.fillText(p ? `over ${p === g.h ? g.a : g.h}` : `${g.a} at ${g.h}`, cx + 22, cy + 88);
  });
  const rows = Math.ceil(Math.min(gs.length, 16) / cols), ly = top + rows * (th + gap) + 30;
  x.fillStyle = '#9098BC'; x.font = font(body, 24);
  x.fillText(s.final ? 'Green right, pink wrong, yellow outline = faded the model' : 'Yellow outline = I faded the model', 64, ly);
  x.fillStyle = '#FFD23F'; x.font = font(disp, 30); x.fillText('pocketprotector.live/contest', 64, h - 44);
  x.fillStyle = '#9098BC'; x.font = font(body, 26); const tag = 'Can you beat it?'; x.fillText(tag, w - 64 - x.measureText(tag).width, h - 44);
}
function rr(x, a, b, w, h, r) { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); }
const pageUrl = () => (CFG.site || '') + 'contest/';
function copy(text, btn) {
  const done = () => { const o = btn.textContent; btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = o; }, 1600); };
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, () => {}); else done();
}

// ---- the leaderboard (only with the leaderboard service) ----
let board = null, boardWk = 'all';
function renderBoard() {
  const el = $('#ct-board-wrap');
  if (!CFG.api) { el.hidden = true; return; }
  el.hidden = false;
  const me = st.name ? `<p class="small">Playing as <b>${esc(st.name)}</b>. Picks save to the leaderboard as you make them. <button class="linkbtn" id="ct-rename" type="button">Change</button></p>`
    : `<form class="rc-form" id="ct-join"><input id="ct-name" maxlength="20" autocomplete="nickname" placeholder="Pick a leaderboard name" aria-label="Leaderboard name"><button class="btn primary" type="submit">Join</button></form><p class="muted small">No email or password. Your name is saved on this device; use the same device all season.</p>`;
  const wks = [...new Set(D.games.map(g => g.wk))];
  const tabs = `<div class="ct-weeks small">${['all', ...wks].map(w => `<button data-bwk="${w}" aria-selected="${String(w) === String(boardWk)}">${w === 'all' ? 'Season' : 'Week ' + w}</button>`).join('')}</div>`;
  let table = '<p class="muted small">Loading…</p>';
  if (board && board.error) table = `<p class="muted small">${esc(board.error)}</p>`;
  else if (board) {
    const m = board.model || { c: 0, n: 0 };
    table = board.rows.length ? `<table><thead><tr><th>#</th><th>Name</th><th class="num">Right</th></tr></thead><tbody>${board.rows.map((r, i) => `<tr class="${r.name === st.name ? 'me' : ''}"><td>${i + 1}</td><td>${esc(r.name)}${r.c > m.c ? ' <span class="tag">beat the model</span>' : ''}</td><td class="num">${r.c} of ${r.n}</td></tr>`).join('')}<tr class="model"><td></td><td>The model</td><td class="num">${m.c} of ${m.n}</td></tr></tbody></table>`
      : '<p class="muted small">No scores yet. They show once games are final.</p>';
  }
  el.innerHTML = `<h2>Leaderboard</h2>${me}${tabs}${table}`;
}
async function api(path, body) {
  const r = await fetch(CFG.api + path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || 'The leaderboard is having trouble. Your picks are still saved here.');
  return j;
}
async function loadBoard() {
  if (!CFG.api) return;
  try { board = await api(`/board?wk=${boardWk}`); } catch (e) { board = { error: e.message }; }
  renderBoard();
}
function queueSave() { if (CFG.api && st.name) { clearTimeout(saveTimer); saveTimer = setTimeout(saveRemote, 800); } }
async function saveRemote() {
  try {
    const j = await api('/entry', { name: st.name, token: st.token, picks: st.picks, tb: st.tb });
    if (j.token) { st.token = j.token; store(); }
    if (j.locked) { for (const [gid, t] of Object.entries(j.locked)) { if (t) st.picks[gid] = t; else delete st.picks[gid]; } store(); render(); }
  } catch (e) { board = { ...(board || { rows: [] }), error: e.message }; renderBoard(); }
}
async function join(name) {
  try {
    const j = await api('/entry', { name, token: '', picks: st.picks, tb: st.tb });
    st.name = j.name || name; st.token = j.token; store(); loadBoard();
  } catch (e) { board = { ...(board || { rows: [] }), error: e.message }; renderBoard(); }
}

function wire() {
  $('#ct-weeks').addEventListener('click', e => { const b = e.target.closest('button[data-wk]'); if (b) { wk = +b.dataset.wk; renderWeeks(); renderWeek(); } });
  $('#ct-games').addEventListener('click', e => { const b = e.target.closest('button[data-g]'); if (b) pick(b.dataset.g, b.dataset.t); });
  $('#ct-tb').addEventListener('change', e => { if (e.target.id === 'ct-tbin') { const v = parseInt(e.target.value, 10); if (v >= 0) st.tb[wk] = v; else delete st.tb[wk]; store(); queueSave(); } });
  $('#ct-board-wrap').addEventListener('submit', e => { e.preventDefault(); const n = ($('#ct-name').value || '').trim(); if (n) join(n); });
  $('#ct-board-wrap').addEventListener('click', e => {
    const b = e.target.closest('button[data-bwk]'); if (b) { boardWk = b.dataset.bwk; board = null; renderBoard(); loadBoard(); }
    if (e.target.id === 'ct-rename') { st.name = ''; st.token = ''; store(); renderBoard(); }
  });
  $('#ct-save').addEventListener('click', () => { const a = document.createElement('a'); a.download = `beat-the-model-week-${wk}.png`; a.href = $('#ct-card').toDataURL('image/png'); a.click(); });
  $('#ct-sharebtn').addEventListener('click', () => {
    const c = $('#ct-card'), text = 'Can you beat the Pocket Protector model?';
    if (!navigator.share) { copy(pageUrl(), $('#ct-sharebtn')); return; }
    c.toBlob(b => {
      const f = b && new File([b], `beat-the-model-week-${wk}.png`, { type: 'image/png' });
      const d = f && navigator.canShare && navigator.canShare({ files: [f] }) ? { files: [f], text, url: pageUrl() } : { text, url: pageUrl() };
      navigator.share(d).catch(() => {});
    });
  });
  $('#ct-copy').addEventListener('click', () => copy(pageUrl(), $('#ct-copy')));
}

async function start() {
  try { D = CFG.gamesData || await (await fetch(CFG.games, { cache: 'no-cache' })).json(); }
  catch (e) { $('#ct-games').innerHTML = '<p class="muted">The games didn’t load. Try refreshing.</p>'; return; }
  if (!D.games.length) { $('#ct-games').innerHTML = '<p class="muted">No games right now. Check back next season.</p>'; return; }
  const q = new URLSearchParams(location.search).get('w');
  wk = D.games.some(g => g.wk === +q) ? +q : CFG.startWeek || Core.defaultWeek(D.games, now());
  wire(); render(); loadBoard();
  if (st.name) queueSave();
  // games lock at kickoff, so refresh the cards every minute
  setInterval(() => renderWeek(), 60000);
}
start();
})();
