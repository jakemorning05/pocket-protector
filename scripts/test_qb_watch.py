"""Checks for pipeline/qb_watch.py (run by scripts/update.sh; prints ALL PASS or the failures).

Two real misses from Week 14 of 2026 are the cases here: the watcher skipped Atlanta (Penix ruled out for the week,
Dalton named the starter) and proposed Malik Willis for Miami from an expired note that said Kyle McCord *starts*
while Willis is on IR.
"""
import json, os, sys, tempfile
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
import qb_watch as Q

fails = []


def check(name, ok, got=None):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else f'  -> {got}'))
    if not ok: fails.append(name)


# ---------- reading one note ----------
cases = [
    ('a note that he starts is not an out, even if it mentions IR', 'Starts at QB through Week 13 while Malik Willis is on IR', (False, False)),
    ('out for this week, by number', 'Out for Week 14 at Cleveland with his left throwing shoulder. Andy Dalton starts.', (True, False)),
    ('out for a week that is over', 'Out for Week 12 (ankle).', (False, False)),
    ('out indefinitely is long-term', 'Fractured fibula; out indefinitely.', (True, True)),
    ('IR is long-term', 'Placed on injured reserve Dec 9; out at least four weeks. Andy Dalton starts.', (True, True)),
    ('questionable is not out', 'Questionable: Did not travel (personal).', (False, False)),
    ('returning from IR is left to a person', '21-day window: Opening his 21-day practice window off IR (groin).', (False, False)),
    ('out with no week named is not enough', 'Left Sunday with an ankle; out for the rest of the game.', (False, False)),
    ('out this week, in words', 'Ruled out this week (concussion).', (True, False)),
    ('empty note', '', (False, False)),
]
for name, note, want in cases:
    got = Q.note_says_out(note, 14)
    check(f'note_says_out: {name}', got == want, got)

# ---------- the whole watcher on a small Week 14 ----------
tmp = tempfile.mkdtemp()
games = [
    {'id': '2026_14_ATL_CLE', 'wk': 14, 'a': 'ATL', 'h': 'CLE', 'hs': None, 'qa': 'Michael Penix Jr.', 'qh': 'Shedeur Sanders'},
    {'id': '2026_14_CHI_MIA', 'wk': 14, 'a': 'CHI', 'h': 'MIA', 'hs': None, 'qa': 'Caleb Williams', 'qh': 'Kyle McCord'},
    {'id': '2026_14_NYG_SEA', 'wk': 14, 'a': 'NYG', 'h': 'SEA', 'hs': None, 'qa': 'J.J. McCarthy', 'qh': 'Sam Darnold'},
]
news = {'outs': ['Michael Penix Jr.'], 'items': [{'team': 'ATL', 'text': 'Falcons QB Michael Penix Jr. is out for Week 14. Andy Dalton starts.', 'src': 'X, Dec 7'}],
        'watch': [{'team': 'MIA', 'player': 'Malik Willis', 'status': '21-day window', 'note': 'Opening his practice window off IR.', 'src': 'X, Dec 7'}],
        'flags': {'Kyle McCord': 'Starts at QB through Week 13 while Malik Willis is on IR',
                  'Michael Penix Jr.': 'Out for Week 14 at Cleveland with his left throwing shoulder. Andy Dalton starts.',
                  'Andy Dalton': 'Starts Week 14 at Cleveland with Michael Penix Jr. out.',
                  'Sam Darnold': 'Out for Week 12 (ankle).'}}
ov = {'qb_starters': [{'team': 'CLE', 'qb': 'S.Sanders', 'name': 'Shedeur Sanders', 'through_week': 18}]}
stats = pd.DataFrame([
    # Tua has the second-most attempts in ATL's stats, so only the news naming Dalton picks him
    ('QB', 'ATL', 'Michael Penix Jr.', 'M.Penix', 264), ('QB', 'ATL', 'Tua Tagovailoa', 'T.Tagovailoa', 90),
    ('QB', 'ATL', 'Andy Dalton', 'A.Dalton', 40), ('QB', 'MIA', 'Malik Willis', 'M.Willis', 208),
    ('QB', 'MIA', 'Kyle McCord', 'K.McCord', 130), ('QB', 'SEA', 'Sam Darnold', 'S.Darnold', 300),
    ('QB', 'SEA', 'Jalen Milroe', 'J.Milroe', 20)], columns=['position', 'team', 'player_display_name', 'player_name', 'attempts'])
json.dump({'games': games}, open(f'{tmp}/site_data.json', 'w'))
json.dump(news, open(f'{tmp}/news.json', 'w'))
json.dump(ov, open(f'{tmp}/overrides.json', 'w'))
stats.to_csv(f'{tmp}/stats_player_week_{Q.SEASON}.csv', index=False)
Q.D = tmp
props = {p['team']: p for p in Q.main(write=False)}
check('ATL is proposed when the news has Penix out for this week', 'ATL' in props, sorted(props))
check('ATL replacement is the QB the news names (Dalton), not the one with more attempts', props.get('ATL', {}).get('name') == 'Andy Dalton', props.get('ATL'))
check('a one-week out is proposed for this week only', props.get('ATL', {}).get('through_week') == 14, props.get('ATL'))
check('MIA is not proposed from a note that McCord starts', 'MIA' not in props, props.get('MIA'))
check('SEA is not proposed from a note about a week that is over', 'SEA' not in props, props.get('SEA'))
ov['qb_starters'].append({'team': 'ATL', 'qb': 'A.Dalton', 'name': 'Andy Dalton', 'through_week': 17})
json.dump(ov, open(f'{tmp}/overrides.json', 'w'))
games[0]['qa'] = 'Andy Dalton'   # the site's starter once the override is in
json.dump({'games': games}, open(f'{tmp}/site_data.json', 'w'))
check('a team whose qb_starters entry is healthy is not proposed again', 'ATL' not in {p['team'] for p in Q.main(write=False)})

# Week 16 of 2026: PIT's override starter (Rudolph) went out and nothing was proposed; his replacement had no NFL passes
games.append({'id': '2026_14_CAR_PIT', 'wk': 14, 'a': 'CAR', 'h': 'PIT', 'hs': None, 'qa': 'Bryce Young', 'qh': 'Mason Rudolph'})
json.dump({'games': games}, open(f'{tmp}/site_data.json', 'w'))
ov['qb_starters'].append({'team': 'PIT', 'qb': 'M.Rudolph', 'name': 'Mason Rudolph', 'through_week': 18})
json.dump(ov, open(f'{tmp}/overrides.json', 'w'))
news['outs'].append('Mason Rudolph')
news['items'].append({'team': 'PIT', 'text': 'Steelers coach Mike McCarthy said QB Mason Rudolph has a multi-week hamstring injury, so QB Will Howard will start moving forward.', 'src': 'X, Dec 21'})
news['flags']['Shedeur Sanders'] = 'Browns starting QB with Deshaun Watson out for the season (knee).'
json.dump(news, open(f'{tmp}/news.json', 'w'))
pd.concat([stats, pd.DataFrame([('QB', 'PIT', 'Mason Rudolph', 'M.Rudolph', 140), ('QB', 'CLE', 'Shedeur Sanders', 'S.Sanders', 300),
                                ('QB', 'CLE', 'Deshaun Watson', 'D.Watson', 326)], columns=stats.columns)]).to_csv(f'{tmp}/stats_player_week_{Q.SEASON}.csv', index=False)
props = {p['team']: p for p in Q.main(write=False)}
check('an override starter listed out is proposed', 'PIT' in props, sorted(props))
check('the named replacement can be a QB with no passes yet', props.get('PIT', {}).get('name') == 'Will Howard' and props.get('PIT', {}).get('qb') == 'W.Howard', props.get('PIT'))
check('"multi-week" in the news makes it long-term', props.get('PIT', {}).get('through_week') == 18, props.get('PIT'))
check('"Browns starting QB with Watson out" is about Watson, not the starter', 'CLE' not in props, props.get('CLE'))

# Week 16 of 2026: two changes with nobody hurt were missed. ATL benched a healthy Andy Dalton for Daniel Jones (no ATL
# passes yet), and MIA's Malik Willis took the job back from Kyle McCord ("Hafley said Willis will start").
import datetime
from zoneinfo import ZoneInfo
tmp2 = tempfile.mkdtemp()
now = datetime.datetime(2026, 12, 25, 11, 0, tzinfo=ZoneInfo('America/New_York'))
games2 = [
    {'id': '2026_16_TB_ATL', 'wk': 16, 'a': 'TB', 'h': 'ATL', 'hs': None, 'qa': 'Baker Mayfield', 'qh': 'Andy Dalton'},
    {'id': '2026_16_LAC_MIA', 'wk': 16, 'a': 'LAC', 'h': 'MIA', 'hs': None, 'qa': 'Justin Herbert', 'qh': 'Kyle McCord'},
    {'id': '2026_16_ARI_NO', 'wk': 16, 'a': 'ARI', 'h': 'NO', 'hs': None, 'qa': 'Carson Beck', 'qh': 'Spencer Rattler'},
]
news2 = {'outs': [], 'watch': [], 'flags': {}, 'items': [
    {'team': 'ATL', 'text': 'The Falcons are planning to start QB Daniel Jones on Sunday vs Tampa Bay, with Andy Dalton returning to the bench, per Adam Schefter.', 'src': 'Adam Schefter, Dec 22'},
    {'team': 'MIA', 'text': 'Dolphins QB Malik Willis is dealing with a core injury affecting his groin, but coach Jeff Hafley said Willis will start Sunday vs the Chargers.', 'src': 'Omar Kelly, Dec 23'},
    {'team': 'MIA', 'text': 'The Dolphins will start Kyle McCord at QB against Chicago, per Ian Rapoport.', 'src': 'Ian Rapoport, Dec 12'},
    {'team': 'ARI', 'text': 'Cardinals coach Mike LaFleur made it official that QB Carson Beck will start Sunday at New Orleans.', 'src': 'Ian Rapoport, Dec 23'},
    {'team': 'NO', 'text': 'Saints QB Tyler Shough could return this week; Spencer Rattler starts if Shough is not cleared.', 'src': 'Nick Underhill, Dec 23'},
]}
stats2 = pd.DataFrame([
    ('QB', 'ATL', 'Andy Dalton', 'A.Dalton', 60), ('QB', 'ATL', 'Michael Penix Jr.', 'M.Penix', 300), ('QB', 'IND', 'Daniel Jones', 'D.Jones', 280),
    ('QB', 'MIA', 'Malik Willis', 'M.Willis', 200), ('QB', 'MIA', 'Kyle McCord', 'K.McCord', 150),
    ('QB', 'ARI', 'Carson Beck', 'C.Beck', 120), ('QB', 'NO', 'Spencer Rattler', 'S.Rattler', 100), ('QB', 'NO', 'Tyler Shough', 'T.Shough', 250)],
    columns=['position', 'team', 'player_display_name', 'player_name', 'attempts'])
json.dump({'games': games2}, open(f'{tmp2}/site_data.json', 'w'))
json.dump(news2, open(f'{tmp2}/news.json', 'w'))
json.dump({'qb_starters': [{'team': 'ATL', 'qb': 'A.Dalton', 'name': 'Andy Dalton', 'through_week': 17}]}, open(f'{tmp2}/overrides.json', 'w'))
stats2.to_csv(f'{tmp2}/stats_player_week_{Q.SEASON}.csv', index=False)
Q.D = tmp2
props = {p['team']: p for p in Q.main(now=now, write=False)}
check('a benching is proposed from the news (healthy starter, new QB named after "QB")', props.get('ATL', {}).get('name') == 'Daniel Jones' and props.get('ATL', {}).get('qb') == 'D.Jones', props.get('ATL'))
check('a starter named by last name only is found among the team\'s QBs', props.get('MIA', {}).get('name') == 'Malik Willis' and props.get('MIA', {}).get('qb') == 'M.Willis', props.get('MIA'))
check('a one-week news start is proposed for this week only', props.get('MIA', {}).get('through_week') == 16, props.get('MIA'))
check('news naming the model\'s own starter proposes nothing', 'ARI' not in props, props.get('ARI'))
check('"starts if ..." is not a decision', 'NO' not in props, props.get('NO'))
news2['items'] = news2['items'][2:]   # only the stale McCord item is left for MIA
games2[1]['qh'] = 'Malik Willis'
json.dump(news2, open(f'{tmp2}/news.json', 'w')); json.dump({'games': games2}, open(f'{tmp2}/site_data.json', 'w'))
check('an item from before the team\'s last game is ignored', 'MIA' not in {p['team'] for p in Q.main(now=now, write=False)})
check('named_starter: trailing day words are dropped', Q.named_starter('The team is set to start QB Brandon Allen Sunday.', []) is not None and
      Q.named_starter('The team is set to start QB Brandon Allen Sunday.', [])[0] == 'Brandon Allen')

print('ALL PASS' if not fails else f'{len(fails)} FAILED: ' + '; '.join(fails))
sys.exit(1 if fails else 0)
