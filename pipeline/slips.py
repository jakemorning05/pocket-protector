"""Grade the 2x-challenge slips in data/parlays.json from final scores and nflverse player stats.

Each leg is graded from its text ("Jaguars beat the Titans", "Bills to win", "James Cook 70+ rushing yards",
"Tre' Harris 3+ catches", "Jaxon Smith-Njigba 75+ receiving yards"), or from optional fields when the text is unusual:
kind (win / yds / rec), team, player, stat (pass_yds / rush_yds / rec_yds / rec), thr. A leg is graded once its game is
final (and, for player legs, once nflverse has his stat line), and the result is added to the text, the same way the
hand-graded slips read. The slip is lost as soon as one leg loses and won once every leg wins. `payout` (what Kalshi
really paid) stays a hand entry; until then the Parlays tab estimates it from the stake and leg prices.
"""
import json, os, re, sys, datetime
import pandas as pd

D = os.path.join(os.path.dirname(__file__), '..', 'data')
SEASON = 2026
FULL = {'ARI': 'Arizona Cardinals', 'ATL': 'Atlanta Falcons', 'BAL': 'Baltimore Ravens', 'BUF': 'Buffalo Bills', 'CAR': 'Carolina Panthers',
        'CHI': 'Chicago Bears', 'CIN': 'Cincinnati Bengals', 'CLE': 'Cleveland Browns', 'DAL': 'Dallas Cowboys', 'DEN': 'Denver Broncos',
        'DET': 'Detroit Lions', 'GB': 'Green Bay Packers', 'HOU': 'Houston Texans', 'IND': 'Indianapolis Colts', 'JAX': 'Jacksonville Jaguars',
        'KC': 'Kansas City Chiefs', 'LA': 'Los Angeles Rams', 'LAC': 'Los Angeles Chargers', 'LV': 'Las Vegas Raiders', 'MIA': 'Miami Dolphins',
        'MIN': 'Minnesota Vikings', 'NE': 'New England Patriots', 'NO': 'New Orleans Saints', 'NYG': 'New York Giants', 'NYJ': 'New York Jets',
        'PHI': 'Philadelphia Eagles', 'PIT': 'Pittsburgh Steelers', 'SEA': 'Seattle Seahawks', 'SF': 'San Francisco 49ers',
        'TB': 'Tampa Bay Buccaneers', 'TEN': 'Tennessee Titans', 'WAS': 'Washington Commanders'}
TEAM = {}
for code, full in FULL.items():
    TEAM[full.lower()] = code; TEAM[full.split()[-1].lower()] = code; TEAM[code.lower()] = code
    TEAM[' '.join(full.split()[:-1]).lower()] = code   # city ("new york" is ambiguous and gets overwritten; nicknames cover it)
TEAM.update({'niners': 'SF', 'bucs': 'TB', 'pats': 'NE', 'jags': 'JAX', 'commies': 'WAS'})
STAT = {'passing yards': 'passing_yards', 'pass yds': 'passing_yards', 'rushing yards': 'rushing_yards', 'rush yds': 'rushing_yards',
        'receiving yards': 'receiving_yards', 'rec yds': 'receiving_yards', 'catches': 'receptions', 'receptions': 'receptions'}
KEY = {'pass_yds': 'passing_yards', 'rush_yds': 'rushing_yards', 'rec_yds': 'receiving_yards', 'rec': 'receptions'}
SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')
norm = lambda s: ' '.join(SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', str(s or '').lower().replace("'", '').replace('.', ''))).split())


def parse(leg):
    """-> dict(kind, team?, opp?, player?, col?, thr?) or None."""
    t = re.sub(r'\s*\([^)]*\)\s*$', '', leg.get('t', '')).strip()
    if leg.get('kind') == 'win' or (leg.get('team') and not leg.get('player')):
        return {'kind': 'win', 'team': leg['team']}
    if leg.get('player'):
        return {'kind': 'stat', 'player': leg['player'], 'col': KEY.get(leg.get('stat'), leg.get('stat')), 'thr': float(leg['thr'])}
    m = re.match(r"^(?:the )?(.+?) (?:to win|win|beat|beats|over)(?: (?:the )?(.+?))?$", t, re.I)
    if m and TEAM.get(m.group(1).lower()):
        return {'kind': 'win', 'team': TEAM[m.group(1).lower()], 'opp': TEAM.get((m.group(2) or '').lower())}
    m = re.match(r"^(.+?) (\d+(?:\.\d+)?)\+ (passing yards|rushing yards|receiving yards|pass yds|rush yds|rec yds|catches|receptions)$", t, re.I)
    if m:
        return {'kind': 'stat', 'player': m.group(1), 'col': STAT[m.group(3).lower()], 'thr': float(m.group(2))}
    return None


def main(write=True):
    p = json.load(open(f'{D}/parlays.json'))
    g = pd.read_csv(f'{D}/games.csv', low_memory=False)
    g = g[(g.season == SEASON)].copy()
    g['date'] = pd.to_datetime(g.gameday).dt.date
    W = pd.read_csv(f'{D}/stats_player_week_{SEASON}.csv', low_memory=False).copy()
    W['n'] = W.player_display_name.map(norm)
    changed, notes = 0, []
    for s in p.get('slips', []):
        if s.get('status') in ('won', 'lost') and all(l.get('r') for l in s['legs']): continue
        try:
            day = datetime.date.fromisoformat(s['date'])
        except (KeyError, ValueError):
            continue
        near = g[(g.date >= day - datetime.timedelta(days=1)) & (g.date <= day + datetime.timedelta(days=1))]
        for leg in s['legs']:
            if leg.get('r'): continue
            q = parse(leg)
            if not q:
                notes.append(f"{s['date']} {s.get('by')}: can't read leg '{leg.get('t')}'"); continue
            if q['kind'] == 'win':
                gm = near[(near.home_team == q['team']) | (near.away_team == q['team'])]
                if gm.empty or gm.home_score.isna().all(): continue
                r = gm.iloc[0]
                us, them = (r.home_score, r.away_score) if r.home_team == q['team'] else (r.away_score, r.home_score)
                leg['r'] = 'won' if us > them else 'lost'
                if not re.search(r'\([^)]*\)\s*$', leg['t']):
                    leg['t'] += f" ({'won' if us > them else 'lost' if us < them else 'tied'} {int(max(us, them))}-{int(min(us, them))})"
            else:
                rows = W[(W.n == norm(q['player'])) | W.n.str.startswith(norm(q['player']) + ' ')]
                rows = rows[rows.week.isin(near.week.unique())]
                if rows.empty:
                    # no stat line: wait until his game is final and the week's stats are in, then flag it for a person
                    if not near.empty and near.home_score.notna().all() and W.week.max() >= near.week.max():
                        notes.append(f"{s['date']} {s.get('by')}: no stat line for {q['player']} (didn't play?); grade by hand")
                    continue
                r = rows.sort_values('week').iloc[-1]
                gm = near[((near.home_team == r.team) | (near.away_team == r.team)) & (near.week == r.week)]
                if gm.empty or gm.home_score.isna().any(): continue
                a = float(r[q['col']] or 0)
                leg['r'] = 'won' if a >= q['thr'] else 'lost'
                if not re.search(r'\([^)]*\)\s*$', leg['t']):
                    leg['t'] += f' ({a:g})'
            changed += 1
        rs = [l.get('r') for l in s['legs']]
        new = 'lost' if 'lost' in rs else 'won' if rs and all(x == 'won' for x in rs) else s.get('status', 'pending')
        if new != s.get('status'):
            s['status'] = new; changed += 1
    if changed and write:
        open(f'{D}/parlays.json', 'w').write(json.dumps(p, indent=1, ensure_ascii=False) + '\n')
    print(f'slips: {changed} updates' + (' | ' + ' | '.join(notes) if notes else ''))
    return p


if __name__ == '__main__':
    try:
        main(write='--dry' not in sys.argv)
    except Exception as e:   # grading slips must never stop the update
        print('slips failed:', type(e).__name__, e)
