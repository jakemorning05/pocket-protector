"""Offline end-to-end run of the Edge Finder on tests/fixtures/edges (no network), used by scripts/test_edges.py.
Steps: fetch (recorded payloads) + compute; compute again (nothing logs twice); the game goes final (grading); every
source fails (the last data stays, marked stale). Prints the first run's edges.json plus counters as one JSON line."""
import gzip, json, os, shutil, subprocess, sys, tempfile
import pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FX = os.path.join(ROOT, 'tests', 'fixtures', 'edges')
PIPE = os.path.join(ROOT, 'pipeline')
tmp = tempfile.mkdtemp()
for f in os.listdir(os.path.join(FX, 'data')):
    shutil.copy(os.path.join(FX, 'data', f), tmp)
BEFORE, AFTER = '2026-12-07T13:17:00-05:00', '2026-12-11T09:00:00-05:00'


def step(code, now, **extra):
    env = dict(os.environ, PP_DATA=tmp, PP_EDGE_FIXTURES=FX, PP_EDGE_NOW=now, **extra)
    env.pop('ODDS_API_KEY', None)
    r = subprocess.run([sys.executable, '-c', code], cwd=PIPE, env=env, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr); sys.exit(1)
    return r.stdout


RUN = "import edge_sources, edges, json; edge_sources.run(edges.config()); o = edges.run(); print(json.dumps({'new': o['_log_new'], 'graded': o['_graded']}))"
EDGES_ONLY = "import edges, json; o = edges.run(); print(json.dumps({'new': o['_log_new'], 'graded': o['_graded'], 'stale': o['stale'], 'games': len(o['games'])}))"
first = json.loads(step(RUN, BEFORE).strip().splitlines()[-1])
out = json.load(open(os.path.join(tmp, 'edges.json')))
second = json.loads(step(EDGES_ONLY, BEFORE).strip().splitlines()[-1])
# every source fails before kickoff: last data kept, marked stale
failed = json.loads(step(RUN.replace("print(json.dumps({'new': o['_log_new'], 'graded': o['_graded']}))",
                                     "print(json.dumps({'stale': o['stale'], 'games': len(o['games']), 'kalshi_ok': o['sources']['kalshi']['ok']}))"),
                         BEFORE, PP_EDGE_FAIL_ALL='1').strip().splitlines()[-1])
# the game goes final: MIN 24, NE 17; Jefferson 65 yds, Henry 31, Cousins 1 TD
S = json.load(open(os.path.join(tmp, 'site_data.json')))
for g in S['games']:
    if g['id'] == '2026_14_MIN_NE': g['hs'], g['as'] = 17, 24
json.dump(S, open(os.path.join(tmp, 'site_data.json'), 'w'))
W = pd.read_csv(os.path.join(tmp, 'stats_player_week_2026.csv.gz'), low_memory=False)
add = []
for pid, team, opp, vals in (('00-0036322', 'MIN', 'NE', dict(receiving_yards=65, targets=8)), ('00-0033090', 'NE', 'MIN', dict(receiving_yards=31, targets=4)),
                             ('00-0029604', 'MIN', 'NE', dict(passing_yards=240, passing_tds=1))):
    r = {c: 0 for c in W.columns}; r.update(player_id=pid, week=14, season_type='REG', game_id='2026_14_MIN_NE', team=team, opponent_team=opp,
                                          player_display_name=W[W.player_id == pid].player_display_name.iloc[0], position=W[W.player_id == pid].position.iloc[0]); r.update(vals)
    add.append(r)
pd.concat([W, pd.DataFrame(add)]).to_csv(os.path.join(tmp, 'stats_player_week_2026.csv.gz'), index=False, compression='gzip')
third = json.loads(step(EDGES_ONLY, AFTER).strip().splitlines()[-1])
log = json.load(open(os.path.join(tmp, 'edge_log.json')))
out['_log_new'], out['_log_new_second_run'], out['_graded'] = first['new'], second['new'], third['graded']
out['_all_fail_stale'] = failed['stale'] is True and failed['games'] >= 1 and failed['kalshi_ok'] is False
out['_log'] = [{k: e.get(k) for k in ('id', 'result', 'clv', 'actual')} for e in log]
shutil.rmtree(tmp, ignore_errors=True)
print(json.dumps(out))
