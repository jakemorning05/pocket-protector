// Beat the Model leaderboard (Cloudflare Worker + D1).
//   POST /entry  {name, token, picks: {gameId: team}, tb: {week: points}}  -> {name, token, locked}
//   GET  /board?wk=all|15                                                    -> {rows: [{name, c, n}], model: {c, n}}
// The games and results come from the site's own docs/contest/games.json, so the Worker never trusts the browser on
// kickoff times or scores: a pick for a game that has started keeps whatever was saved before kickoff.
const NAME_OK = /^[A-Za-z0-9][A-Za-z0-9 _.-]{1,18}[A-Za-z0-9]$/;
const BLOCK = /(fuck|shit|cunt|nigg|fag|bitch|rape|nazi|hitler)/i;
let cache = { at: 0, data: null };

async function games(env) {
  if (cache.data && Date.now() - cache.at < 120000) return cache.data;
  const r = await fetch(`${env.SITE}/contest/games.json`, { cf: { cacheTtl: 60 } });
  if (!r.ok) throw new Error('games');
  cache = { at: Date.now(), data: await r.json() };
  return cache.data;
}
const json = (o, status, env) => new Response(JSON.stringify(o), { status: status || 200, headers: {
  'content-type': 'application/json', 'access-control-allow-origin': env.SITE, 'access-control-allow-methods': 'GET, POST', 'access-control-allow-headers': 'content-type' } });
const token = () => [...crypto.getRandomValues(new Uint8Array(18))].map(b => b.toString(16).padStart(2, '0')).join('');

async function entry(req, env) {
  const b = await req.json().catch(() => null);
  if (!b || typeof b.name !== 'string') return json({ error: 'Bad request.' }, 400, env);
  const name = b.name.trim().replace(/\s+/g, ' ');
  if (!NAME_OK.test(name) || BLOCK.test(name)) return json({ error: 'Pick a name of 3 to 20 letters or numbers.' }, 400, env);
  const G = await games(env), byId = new Map(G.games.map(g => [g.id, g])), now = Date.now();
  const row = await env.DB.prepare('SELECT * FROM players WHERE name = ?').bind(name).first();
  if (row && row.token !== b.token) return json({ error: 'That name is taken. Try another.' }, 409, env);
  const old = row ? JSON.parse(row.picks) : {}, picks = {}, locked = {};
  const sent = b.picks && typeof b.picks === 'object' ? b.picks : {};
  for (const [id, g] of byId) {
    const started = Date.parse(g.k) <= now;
    const want = sent[id];
    if (started) { if (old[id]) picks[id] = old[id]; if ((want || null) !== (old[id] || null)) locked[id] = old[id] || null; }
    else if (want === g.a || want === g.h) picks[id] = want;
  }
  const oldTb = row ? JSON.parse(row.tb) : {}, tb = {};
  for (const wk of new Set(G.games.map(g => g.wk))) {
    const last = G.games.filter(g => g.wk === wk).slice(-1)[0];
    const v = b.tb && Number.isInteger(b.tb[wk]) && b.tb[wk] >= 0 && b.tb[wk] <= 150 ? b.tb[wk] : null;
    if (last && Date.parse(last.k) <= now) { if (oldTb[wk] != null) tb[wk] = oldTb[wk]; }
    else if (v != null) tb[wk] = v;
  }
  const t = row ? row.token : token(), stamp = new Date().toISOString();
  await env.DB.prepare('INSERT INTO players (name, token, picks, tb, created, updated) VALUES (?1, ?2, ?3, ?4, ?5, ?5) ' +
    'ON CONFLICT(name) DO UPDATE SET picks = ?3, tb = ?4, updated = ?5').bind(name, t, JSON.stringify(picks), JSON.stringify(tb), stamp).run();
  return json({ name: row ? row.name : name, token: t, locked: Object.keys(locked).length ? locked : undefined }, 200, env);
}

async function board(url, env) {
  const G = await games(env), q = url.searchParams.get('wk') || 'all';
  const fin = G.games.filter(g => g.w && g.w !== 'TIE' && (q === 'all' || String(g.wk) === q));
  const model = { c: fin.filter(g => g.mp === g.w).length, n: fin.length };
  const { results } = await env.DB.prepare('SELECT name, picks, tb FROM players').all();
  const rows = [];
  for (const r of results) {
    const p = JSON.parse(r.picks), tb = JSON.parse(r.tb);
    if (!fin.some(g => p[g.id])) continue;   // only players with a pick in a final game
    let c = 0, off = 0;
    for (const g of fin) if (p[g.id] === g.w) c++;
    // tiebreaker: how far off the total points guess was in each week's last game
    for (const wk of new Set(fin.map(g => g.wk))) {
      const last = G.games.filter(g => g.wk === wk).slice(-1)[0];
      off += last && last.w && tb[wk] != null ? Math.abs(tb[wk] - (last.as + last.hs)) : 999;
    }
    rows.push({ name: r.name, c, n: fin.length, off });
  }
  rows.sort((a, b) => b.c - a.c || a.off - b.off || a.name.localeCompare(b.name));
  return json({ rows: rows.slice(0, 100).map(({ name, c, n }) => ({ name, c, n })), model, players: rows.length }, 200, env);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === 'OPTIONS') return json({}, 204, env);
    try {
      if (req.method === 'POST' && url.pathname === '/entry') return await entry(req, env);
      if (req.method === 'GET' && url.pathname === '/board') return await board(url, env);
      return json({ error: 'Not found.' }, 404, env);
    } catch (e) {
      return json({ error: 'The leaderboard is having trouble. Your picks are still saved on your device.' }, 500, env);
    }
  },
};
