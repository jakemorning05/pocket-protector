// Playoff seeds from the site's own engine (src/machine.js), for the social pack's Playoff Machine card and newsletters.
// Usage: node social/seeds.js [now|model]   now = finished games only (if the season ended today); model = favorites win out.
// Prints JSON: { AFC: {seeds, hunt}, NFC: {...}, rec: {team: 'W-L[-T]'}, notes: [...], thru: last week with a final }
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.resolve(__dirname, '..');
const S = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/site_data.json'), 'utf8'));
const DIVS = {
  'AFC East': ['BUF', 'MIA', 'NE', 'NYJ'], 'AFC North': ['BAL', 'CIN', 'CLE', 'PIT'], 'AFC South': ['HOU', 'IND', 'JAX', 'TEN'], 'AFC West': ['DEN', 'KC', 'LV', 'LAC'],
  'NFC East': ['DAL', 'NYG', 'PHI', 'WAS'], 'NFC North': ['CHI', 'DET', 'GB', 'MIN'], 'NFC South': ['ATL', 'CAR', 'NO', 'TB'], 'NFC West': ['ARI', 'LA', 'SF', 'SEA'],
};
const ctx = { games: [], prefs: { get: () => ({}), set() {} }, gameById: () => null, window: {}, console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(ROOT, 'src/machine.js'), 'utf8'), ctx);
const mode = process.argv[2] || 'now';
const res = [];
for (const g of S.games) {
  if (g.hs != null) res.push({ a: g.a, h: g.h, r: g.hs > g.as ? 'h' : g.as > g.hs ? 'a' : 't' });
  else if (mode === 'model') res.push({ a: g.a, h: g.h, r: g.p >= 0.5 ? 'h' : 'a' });
}
const coin = Object.fromEntries(Object.entries(S.teams).map(([t, x]) => [t, x.r || 0]));   // a coin toss falls to the better-rated team, as on the site
const R = ctx.window.PP_MACHINE.standings(res, DIVS, coin);
const rec = (t) => { const r = R.S[t].all; return r.w + '-' + r.l + (r.t ? '-' + r.t : ''); };
const conf = (c) => ({ seeds: R.conf[c].seeds, hunt: R.conf[c].hunt.slice(0, 3) });
const thru = Math.max(0, ...S.games.filter((g) => g.hs != null).map((g) => g.wk));
console.log(JSON.stringify({ mode, thru, AFC: conf('AFC'), NFC: conf('NFC'), rec: Object.fromEntries(Object.keys(R.S).map((t) => [t, rec(t)])),
  notes: R.notes.filter((x) => x.kind === 'div' || x.seed <= 8) }));
