// node scripts/test_contest.js : checks Beat the Model's scoring (src/contest.js Core)
const assert = require('assert');
const C = require('../src/contest.js');
const G = (id, wk, k, a, h, mp, w) => ({ id, wk, k, a, h, mp, pp: 60, w: w || null, as: w ? 1 : null, hs: w ? 2 : null });
const games = [
  G('a', 15, '2026-12-17T20:15:00-05:00', 'NE', 'KC', 'KC', 'KC'),
  G('b', 15, '2026-12-20T13:00:00-05:00', 'BUF', 'MIA', 'BUF', 'MIA'),
  G('c', 15, '2026-12-20T16:25:00-05:00', 'DAL', 'PHI', 'PHI', 'TIE'),
  G('d', 15, '2026-12-21T20:15:00-05:00', 'DET', 'GB', 'DET'),
  G('e', 16, '2026-12-27T13:00:00-05:00', 'SF', 'SEA', 'SF'),
];
let n = 0; const t = (name, f) => { f(); n++; console.log('ok', name); };
t('week stats so far', () => {
  const s = C.weekStats(games, { a: 'KC', b: 'MIA', c: 'DAL', d: 'GB' }, 15);
  assert.deepStrictEqual([s.n, s.picked, s.final, s.you, s.model, s.missed, s.agree, s.done], [4, 4, 3, 2, 1, 0, 1, false]);
  assert.strictEqual(s.verdict, 'you');
});
t('unpicked final game is a miss, ties count for nobody', () => {
  const s = C.weekStats(games, { a: 'NE' }, 15);
  assert.deepStrictEqual([s.you, s.model, s.missed], [0, 1, 1]);
  assert.strictEqual(s.verdict, 'model');
});
t('done week verdict and season totals', () => {
  const g2 = games.map(g => g.id === 'd' ? { ...g, w: 'DET', as: 30, hs: 20 } : g);
  const s = C.weekStats(g2, { a: 'KC', b: 'MIA', d: 'GB' }, 15);
  assert.strictEqual(s.done, true); assert.strictEqual(s.verdict, 'tie');
  const ss = C.seasonStats(g2, { a: 'KC', b: 'MIA', d: 'GB' });
  assert.deepStrictEqual([ss.weeks.length, ss.you, ss.model, ss.won, ss.lost, ss.tied], [1, 2, 2, 0, 0, 1]);
});
t('default week and lock', () => {
  assert.strictEqual(C.defaultWeek(games, Date.parse('2026-12-15T00:00:00Z')), 15);
  assert.strictEqual(C.defaultWeek(games, Date.parse('2026-12-22T12:00:00Z')), 16);
  assert.strictEqual(C.defaultWeek(games, Date.parse('2027-01-10T12:00:00Z')), 16);
  assert.strictEqual(C.started(games[0], Date.parse('2026-12-18T01:15:00Z')), true);
  assert.strictEqual(C.started(games[0], Date.parse('2026-12-18T01:14:00Z')), false);
  assert.strictEqual(C.tbGame(games, 15).id, 'd');
});
console.log(`${n} contest tests passed`);
