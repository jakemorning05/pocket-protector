"""Checks pipeline/availability.py on a small made-up week: python3 scripts/test_availability.py"""
import json, os, sys, tempfile
import pandas as pd
d = tempfile.mkdtemp()
os.environ['PP_DATA'] = d
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
import availability as A

# Week 12 official report is the latest in the data; the teams' next games are Week 13
pd.DataFrame([
    dict(season=2026, game_type='REG', team='KC', week=12, full_name='Kenneth Walker III', report_status='Out', position='RB'),
    dict(season=2026, game_type='REG', team='KC', week=12, full_name='Jaylon Moore', report_status='Out', position='T'),
    dict(season=2026, game_type='REG', team='LA', week=12, full_name='Steve Avila', report_status='Doubtful', position='G'),
    dict(season=2026, game_type='REG', team='LA', week=13, full_name='Kyren Williams', report_status=None, position='RB'),
    dict(season=2026, game_type='REG', team='LA', week=13, full_name='Davante Adams', report_status='Out', position='WR'),
]).to_csv(f'{d}/injuries_2026.csv', index=False)
json.dump({'outs': [], 'injuries': [{'team': 'KC', 'name': 'Trey Smith', 'status': 'Out'}],
           'watch': [{'player': 'Kenneth Walker III', 'team': 'KC', 'game': 'G13', 'status': 'Good to go'},
                     {'player': 'Jaylon Moore', 'team': 'KC', 'game': 'G13', 'status': 'Ruled out'},
                     {'player': 'Rashee Rice', 'team': 'KC', 'game': 'G12', 'status': 'Ruled out'},   # last week's game: ignored
                     {'player': 'Travis Kelce', 'team': 'KC', 'game': 'G13', 'status': 'Limited'}]},  # practice note: neutral
          open(f'{d}/news.json', 'w'))
json.dump({'players_out': [{'team': 'KC', 'name': 'Tyquan Thornton'}], 'returning': [{'team': 'LA', 'name': 'Puka Nacua', 'through_week': 12}]},
          open(f'{d}/overrides.json', 'w'))

AV = A.Availability({'KC': ('G13', 13), 'LA': ('G13', 13)})
fails = []
def check(name, cond):
    print(('ok   ' if cond else 'FAIL ') + name)
    if not cond: fails.append(name)

check('KC report is stale (no Week 13 rows)', AV.stale('KC'))
check('LA report is current (Week 13 rows)', not AV.stale('LA'))
check('Walker: out last week, good to go now -> back, not out', 'kenneth walker' in AV.back('KC') and 'kenneth walker' not in AV.out('KC'))
check('Moore: ruled out in the news -> out', 'jaylon moore' in AV.out('KC'))
check('Trey Smith: late-news injury -> out', 'trey smith' in AV.out('KC'))
check('Thornton: overrides players_out -> out', 'tyquan thornton' in AV.out('KC'))
check("Rice: last week's news doesn't carry", 'rashee rice' not in AV.out('KC'))
check('Kelce: practice note is neutral', 'travis kelce' not in AV.out('KC') and 'travis kelce' not in AV.back('KC'))
check("Avila: Week 12 Doubtful isn't carried once Week 13 is in", 'steve avila' not in AV.out('LA'))
check('Adams: Week 13 official Out', 'davante adams' in AV.out('LA'))
check('Kyren Williams: on Week 13 report with no status -> back', 'kyren williams' in AV.back('LA'))
check('Nacua: returning override expired after Week 12', 'puka nacua' not in AV.back('LA'))
for s, want in (('Good to go', 'playing'), ('Activated', 'playing'), ('Expected to start', 'playing'), ('IR-DFR, out Sunday', 'out'),
                ('Weeks, not months', 'out'), ('Out, no IR', 'out'), ('Limited', None), ('Questionable', None), ('Back at practice', None)):
    check(f'status {s!r} -> {want}', A.watch_kind(s) == want)

# returning_regulars: a regular who missed the last two games and is back gets added; a backup doesn't
H = pd.DataFrame([dict(player_id=pid, player_display_name=n, team='KC', week=w, carries=c, targets=t, attempts=0)
                  for pid, n, c, t in (('w', 'Kenneth Walker III', 17, 3), ('j', 'Emmett Johnson', 6, 2))
                  for w in (6, 7, 8, 9)] +
                 [dict(player_id='j', player_display_name='Emmett Johnson', team='KC', week=w, carries=18, targets=3, attempts=0) for w in (10, 11, 12)])
check('returning_regulars adds Walker', A.returning_regulars(H, 'KC', AV) == ['Kenneth Walker III'])
print('ALL PASS' if not fails else f'{len(fails)} FAILED'); sys.exit(1 if fails else 0)
