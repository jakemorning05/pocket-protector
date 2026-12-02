// Playoff Machine tiebreakers on hand-built seasons, one NFL rule per case. Run: node scripts/test_machine_engine.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const DIVS = {
  'AFC East': ['BUF', 'MIA', 'NE', 'NYJ'], 'AFC North': ['BAL', 'CIN', 'CLE', 'PIT'], 'AFC South': ['HOU', 'IND', 'JAX', 'TEN'], 'AFC West': ['DEN', 'KC', 'LV', 'LAC'],
  'NFC East': ['DAL', 'NYG', 'PHI', 'WAS'], 'NFC North': ['CHI', 'DET', 'GB', 'MIN'], 'NFC South': ['ATL', 'CAR', 'NO', 'TB'], 'NFC West': ['ARI', 'LA', 'SF', 'SEA'],
};
const ctx = { games: [], prefs: { get: () => ({}), set() {} }, gameById: () => null, window: {}, console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.resolve(__dirname, '../src/machine.js'), 'utf8'), ctx);
const { standings } = ctx.window.PP_MACHINE;
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; process.exitCode = 1; } console.log((c ? 'PASS ' : 'FAIL ') + m); };
const W = (w, l) => ({ a: w, h: l, r: 'a' });   // w beat l (w listed as the away side)
const coinTo = (t) => ({ [t]: 1 });
const note = (R, f) => R.notes.find(f) || {};
// four AFC division winners at 3-0 over NFC teams nobody else plays, so wild-card cases stand alone
const winners = (skip = []) => [['BUF', ['GB', 'CHI', 'DET']], ['KC', ['ARI', 'ATL', 'CAR']], ['PIT', ['LA', 'SF', 'NO']], ['HOU', ['TB', 'MIN', 'GB']]]
  .filter(([t]) => !skip.includes(t)).flatMap(([t, os]) => os.map((o) => W(t, o)));

let R = standings([W('BUF', 'NYJ'), W('BUF', 'NE'), W('MIA', 'BUF'), W('NYJ', 'MIA'), W('MIA', 'NE')], DIVS, {});
ok(R.divOrder['AFC East'][0] === 'MIA' && note(R, (x) => x.d === 'AFC East').step === 'h2h', 'division, 2 teams at 2-1: head-to-head (MIA beat BUF) → ' + R.divOrder['AFC East'][0]);

R = standings([W('BUF', 'MIA'), W('MIA', 'BUF'), W('BUF', 'NYJ'), W('KC', 'BUF'), W('MIA', 'KC'), W('NE', 'MIA'), W('KC', 'NE'), W('PIT', 'NE'), W('HOU', 'NE')], DIVS, {});
ok(R.divOrder['AFC East'][0] === 'BUF' && note(R, (x) => x.d === 'AFC East').step === 'div', 'division, split head-to-head: division record (BUF 2-1 vs MIA 1-2) → ' + R.divOrder['AFC East'][0]);

R = standings([W('BUF', 'MIA'), W('BUF', 'NYJ'), W('KC', 'BUF'), W('PIT', 'BUF'), W('NYJ', 'MIA'), W('MIA', 'KC'), W('MIA', 'PIT'), W('NYJ', 'KC'), W('PIT', 'NYJ')], DIVS, {});
ok(['BUF', 'MIA', 'NYJ'].every((t) => R.pct(t) === 0.5) && R.divOrder['AFC East'][0] === 'BUF' && note(R, (x) => x.d === 'AFC East').step === 'h2h',
  'division, 3 teams at 2-2: head-to-head among the three (BUF 2-0) → ' + R.divOrder['AFC East'].join(' '));
ok(R.divOrder['AFC East'][1] === 'NYJ', 'after BUF drops out, the two left start over at head-to-head (NYJ beat MIA) → 2nd ' + R.divOrder['AFC East'][1]);

R = standings([W('BUF', 'MIA'), W('MIA', 'NYJ'), W('NYJ', 'BUF'), W('BUF', 'NE'), W('MIA', 'NE'), W('NYJ', 'NE')], DIVS, { NYJ: 5, BUF: 1, MIA: 2 });
ok(R.divOrder['AFC East'][0] === 'NYJ' && note(R, (x) => x.d === 'AFC East').step === 'coin', 'division, 3-way cycle with identical records all the way down: coin toss (rating stands in) → ' + R.divOrder['AFC East'][0]);

R = standings([...winners(), W('MIA', 'NYJ'), W('MIA', 'NE'), W('DAL', 'MIA'), W('DEN', 'LV'), W('DEN', 'DAL'), W('LAC', 'DEN'), W('ARI', 'LAC'), W('ATL', 'LAC')], DIVS, {});
const afc = R.conf.AFC.seeds;
ok(afc.slice(0, 4).sort().join() === 'BUF,HOU,KC,PIT', 'division winners take seeds 1-4: ' + afc.slice(0, 4).join(' '));
ok(afc[4] === 'MIA' && afc[5] === 'DEN' && note(R, (x) => x.seed === 5).step === 'conf', 'wild card, 2 teams at 2-1 who didn’t meet: conference record (MIA 2-0 vs DEN 1-1) → 5 ' + afc[4] + ', 6 ' + afc[5]);

R = standings([...winners(), W('MIA', 'DEN'), W('MIA', 'CIN'), W('DAL', 'MIA'), W('DEN', 'NYG'), W('DEN', 'PHI'), W('CIN', 'WAS'), W('CIN', 'SEA')], DIVS, {});
ok(R.conf.AFC.seeds[4] === 'MIA' && note(R, (x) => x.seed === 5).step === 'sweep', 'wild card, 3 teams at 2-1: head-to-head sweep (MIA beat DEN and CIN) → 5 ' + R.conf.AFC.seeds[4]);

// same-division teams in a wild-card tie: only the higher-ranked one (by division tiebreakers) is compared first.
// NYJ has the best conference record of the three, so without that rule NYJ would jump MIA, who beat NYJ twice.
R = standings([...winners(), W('MIA', 'NYJ'), W('MIA', 'NYJ'), W('NE', 'MIA'), W('PIT', 'MIA'), W('MIA', 'DAL'),
  W('NYJ', 'NE'), W('NYJ', 'KC'), W('NYJ', 'BAL'), W('DEN', 'LV'), W('LV', 'DEN'), W('KC', 'DEN'), W('DEN', 'DAL'), W('DEN', 'NYG')], DIVS, {});
const s = R.conf.AFC.seeds, P = (t) => R.pct(t).toFixed(3);
ok(P('MIA') === P('NYJ') && P('NYJ') === P('DEN') && R.conf.AFC.seeds.slice(0, 4).sort().join() === 'BUF,HOU,KC,PIT', 'setup: MIA, NYJ and DEN tied at ' + P('MIA') + ' behind the four division winners');
ok(R.divOrder['AFC East'].indexOf('MIA') < R.divOrder['AFC East'].indexOf('NYJ'), 'division order puts MIA above NYJ (head-to-head 2-0)');
ok(s[4] === 'MIA' && s[5] === 'NYJ' && s[6] === 'DEN', 'wild card: MIA first (beats DEN on conference record), then NYJ, then DEN → ' + s.slice(4).join(' '));

// strength of victory decides when everything before it is even
R = standings([...winners(), W('DEN', 'PHI'), W('DEN', 'WAS'), W('CLE', 'DAL'), W('CLE', 'NYG'), W('PHI', 'ARI'), W('PHI', 'SF'), W('LA', 'DEN'), W('SEA', 'CLE')], DIVS, {});
ok(R.conf.AFC.seeds[4] === 'DEN' && ['sov', 'common'].includes(note(R, (x) => x.seed === 5).step), 'wild card: strength of victory (DEN beat the better teams) → 5 ' + R.conf.AFC.seeds[4] + ' on ' + note(R, (x) => x.seed === 5).step);

// ties count half
R = standings([...winners(), { a: 'MIA', h: 'NE', r: 't' }, W('MIA', 'NYJ'), W('DEN', 'LV'), W('ATL', 'DEN')], DIVS, {});
ok(Math.abs(R.pct('MIA') - 0.75) < 1e-9 && R.conf.AFC.seeds[4] === 'MIA', 'a tie counts as half a win (MIA 1-0-1 = .750) → 5 ' + R.conf.AFC.seeds[4]);
console.log('\n' + pass + ' passed, ' + fail + ' failed');
