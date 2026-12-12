// Tests for the League Recap maths (src/recap.js). Run: node scripts/test_recap.js
// Uses docs/recap/demo.json when it exists (python3 recap.py writes it) plus small hand-made cases.
const assert = require('assert');
const path = require('path');
const fs = require('fs');
const C = require(path.join(__dirname, '..', 'src', 'recap.js'));
let n = 0;
const t = (name, fn) => { fn(); n++; console.log('ok', name); };

t('best lineup fills fixed slots before flex', () => {
  const pool = [
    { id: 'q1', pos: 'QB', pts: 20 }, { id: 'q2', pos: 'QB', pts: 18 },
    { id: 'r1', pos: 'RB', pts: 15 }, { id: 'r2', pos: 'RB', pts: 3 },
    { id: 'w1', pos: 'WR', pts: 14 }, { id: 't1', pos: 'TE', pts: 9 },
  ];
  const b = C.bestLineup(['QB', 'RB', 'WR', 'TE', 'SUPER_FLEX', 'BN'], pool);
  assert.deepStrictEqual(b.players.map(p => p.id).sort(), ['q1', 'q2', 'r1', 't1', 'w1']);
  assert.strictEqual(b.pts, 76);
});

t('flex goes to the best leftover player', () => {
  const pool = [{ id: 'r1', pos: 'RB', pts: 10 }, { id: 'r2', pos: 'RB', pts: 8 }, { id: 'w1', pos: 'WR', pts: 12 }, { id: 't1', pos: 'TE', pts: 2 }];
  const b = C.bestLineup(['RB', 'WR', 'FLEX'], pool);
  assert.strictEqual(b.pts, 30);
});

t('week rows pair opponents and count bench points', () => {
  const posOf = id => ({ a: 'QB', b: 'QB', c: 'RB', d: 'RB' }[id]);
  const rows = C.weekRows([
    { roster_id: 1, matchup_id: 1, starters: ['a'], players: ['a', 'c'], players_points: { a: 10, c: 25 }, points: 10 },
    { roster_id: 2, matchup_id: 1, starters: ['b'], players: ['b', 'd'], players_points: { b: 12, d: 1 }, points: 12 },
  ], ['QB', 'RB', 'BN'], posOf);
  assert.strictEqual(rows[0].opp, 2);
  assert.strictEqual(rows[0].oppPts, 12);
  assert.strictEqual(rows[0].best, 35);
  assert.strictEqual(rows[0].left, 25);
  const a = C.weekAwards(rows);
  assert.strictEqual(a.top.rid, 2);
  assert.strictEqual(a.close.margin, 2);
  assert.strictEqual(a.leftMost.rid, 1);
});

t('projected points use league scoring', () => {
  const s = { pass_yd: 0.04, pass_td: 4, pass_int: -2, rush_yd: 0.1, rush_td: 6, rec: 0.5, rec_yd: 0.1, rec_td: 6, bonus_rec_te: 0.5 };
  assert.strictEqual(C.projPts([250, 2, 1, 10, 0, 0, 0, 0], s, 'QB'), 17);
  assert.strictEqual(C.projPts([0, 0, 0, 0, 0, 6, 60, 0], s, 'TE'), 12);
  assert.strictEqual(C.projPts(undefined, s, 'WR'), null);
});

t('grades run from A+ to F', () => {
  assert.strictEqual(C.grade(1, 12), 'A+');
  assert.strictEqual(C.grade(12, 12), 'F');
});

const demoPath = path.join(__dirname, '..', 'docs', 'recap', 'demo.json');
if (fs.existsSync(demoPath)) {
  const D = JSON.parse(fs.readFileSync(demoPath, 'utf8'));
  const posOf = id => (D.players[id] || [])[1];
  const L = D.leagues[0];
  const weeks = Object.keys(D.matchups).sort((a, b) => a - b).map(w => C.weekRows(D.matchups[w], L.roster_positions, posOf));
  const teams = C.teamsFrom(D.users, D.rosters);
  const nameOf = rid => teams.find(x => x.rid === rid).name;
  const fin = weeks.map((w, i) => (i + 1 < D.state.week ? w : []));
  t('demo league: every final week has 5 games and a recap', () => {
    fin.filter(w => w.length).forEach((rows, i) => {
      const a = C.weekAwards(rows);
      assert.strictEqual(a.games.length, 5, `week ${i + 1}`);
      const lines = C.recapLines(a, nameOf, id => D.players[id][0], 'demo:' + (i + 1));
      assert.ok(lines.length >= 5);
      lines.forEach(([, s]) => assert.ok(!/undefined|NaN/.test(s), s));
    });
  });
  t('demo league: wrapped records match the roster records', () => {
    for (const tm of teams) {
      const W = C.wrapped(tm.rid, fin, teams, nameOf);
      assert.strictEqual(W.w, tm.wins, tm.name);
      assert.strictEqual(W.l, tm.losses, tm.name);
      assert.ok(Math.abs(W.pf - tm.pf) < 0.2, tm.name);
      assert.ok(W.persona[0] && W.mvp && W.best && W.worst);
    }
  });
  t('demo league: start/sit returns a full offensive lineup', () => {
    const proj = D.proj.weeks[String(D.state.week)];
    for (const tm of teams) {
      const ss = C.startSit(tm, L.roster_positions, L.scoring_settings, proj, posOf);
      assert.ok(ss.best.players.length >= 6, tm.name + ' ' + ss.best.players.length);
      assert.ok(ss.gain >= -0.05);
    }
  });
}
console.log(`${n} recap tests passed`);
