"""Data for the Play tab (collectible cards + the daily guess-the-player game) -> data/play.json.

bio   every player with an Impact Rating: [jersey number, birth date (YYYY-MM-DD), current team, 1 if the birth date is
      only an estimate]. Source: nflverse roster_<season>.csv. If that file is missing, jersey numbers fall back to
      play-by-play (offense only) and birth dates to draft-day age (approximate, so they're flagged).
pool  players the daily game can pick and accept as guesses: fantasy-relevant QBs, RBs, WRs and TEs this season.
stats card box scores, {week: {player id: numbers}}: QB [cmp, att, pass yds, pass TD, INT, rush yds, rush TD],
      RB [carries, rush yds, rush TD, rec, rec yds, rec TD], WR/TE [rec, targets, rec yds, rec TD],
      DL/LB/DB [tackles, sacks, TFL, INT, passes defensed, forced fumbles]. season_stats: the same, season totals, for the
      daily pool (the answer card).
daily date (New York) -> player id. Today and earlier are never changed, so everyone sees the same player on the same day
      even if the data refreshes mid-day; the next 30 days are (re)drawn on every run, never repeating a player within
      45 days.
"""
import json, os, random, datetime
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda *p: os.path.join(ROOT, 'data', *p)
SEASON = 2026
AHEAD, NO_REPEAT = 30, 45
TEAM_FIX = {'LAR': 'LA', 'WSH': 'WAS', 'JAC': 'JAX', 'LVR': 'LV', 'OAK': 'LV', 'SD': 'LAC', 'STL': 'LA'}


def roster():
    """gsis id -> (jersey, birth date, team) from the nflverse season roster, or {} if it isn't downloaded."""
    try:
        r = pd.read_csv(D(f'roster_{SEASON}.csv'), low_memory=False)
    except FileNotFoundError:
        return {}
    r = r.dropna(subset=['gsis_id'])
    if 'week' in r:
        r = r.sort_values('week')
    out = {}
    for x in r.itertuples(index=False):
        j = getattr(x, 'jersey_number', None)
        b = getattr(x, 'birth_date', None)
        out[x.gsis_id] = (int(j) if pd.notna(j) else None, str(b)[:10] if pd.notna(b) else None, TEAM_FIX.get(x.team, x.team))
    return out


def pbp_jerseys():
    try:
        p = pd.read_csv(D(f'play_by_play_{SEASON}.csv.gz'), low_memory=False, usecols=['game_id', 'passer_player_id', 'passer_jersey_number',
                        'rusher_player_id', 'rusher_jersey_number', 'receiver_player_id', 'receiver_jersey_number'])
    except (FileNotFoundError, ValueError):
        return {}
    out = {}
    for role in ('passer', 'rusher', 'receiver'):
        q = p[[f'{role}_player_id', f'{role}_jersey_number']].dropna()
        for pid, j in zip(q[f'{role}_player_id'], q[f'{role}_jersey_number']):
            out[pid] = int(j)   # file is in game order, so the latest number wins
    return out


def draft_births():
    try:
        d = pd.read_csv(D('draft_picks.csv'), usecols=['season', 'gsis_id', 'age']).dropna()
    except (FileNotFoundError, ValueError):
        return {}
    # drafted at <age> in late April of <season>: born about (season - age), mid-year
    return {g: f'{int(s - a)}-07-01' for g, s, a in zip(d.gsis_id, d.season, d.age)}


BOX = {'QB': ['completions', 'attempts', 'passing_yards', 'passing_tds', 'passing_interceptions', 'rushing_yards', 'rushing_tds'],
       'RB': ['carries', 'rushing_yards', 'rushing_tds', 'receptions', 'receiving_yards', 'receiving_tds'],
       'WR': ['receptions', 'targets', 'receiving_yards', 'receiving_tds'],
       'DEF': ['tackles', 'def_sacks', 'def_tackles_for_loss', 'def_interceptions', 'def_pass_defended', 'def_fumbles_forced']}


def num(v):
    v = 0 if v is None or pd.isna(v) else round(float(v), 1)
    return int(v) if v == int(v) else v


def box_scores(imp, pool):
    """Per-card and season box scores from nflverse stats_player_week (None if the file is missing)."""
    try:
        st = pd.read_csv(D(f'stats_player_week_{SEASON}.csv'), low_memory=False)
    except FileNotFoundError:
        return None, None
    st = st[st.season_type == 'REG'].copy()
    st['tackles'] = st[['def_tackles_solo', 'def_tackle_assists', 'def_tackles_with_assist']].fillna(0).sum(axis=1)   # as in the card's text line
    cols = sorted({c for v in BOX.values() for c in v})
    key = lambda pid: {'TE': 'WR', 'DL': 'DEF', 'LB': 'DEF', 'DB': 'DEF'}.get(imp['players'][pid][1], imp['players'][pid][1])
    by = {(r['player_id'], int(r['week'])): r for r in st[['player_id', 'week'] + cols].to_dict('records')}
    weeks = {}
    for wk, rows in imp['weeks'].items():
        weeks[wk] = {}
        for r in rows:
            s = by.get((r[0], int(wk)))
            if s is not None:
                weeks[wk][r[0]] = [num(s[c]) for c in BOX[key(r[0])]]
    tot = st.groupby('player_id')[cols].sum()
    season = {pid: [num(tot.at[pid, c]) for c in BOX[key(pid)]] for pid in pool if pid in tot.index}
    return weeks, season


def main():
    imp = json.load(open(D('player_impact.json')))
    try:
        old = json.load(open(D('play.json')))
    except (FileNotFoundError, ValueError):
        old = {}
    ros, jer, dob = roster(), pbp_jerseys(), draft_births()
    # roster download failed: keep the jersey numbers and birth dates from the last run that had it
    prev = old.get('bio', {}) if old.get('roster') and not ros else {}
    latest_team = {}
    for wk in sorted(imp['weeks'], key=int):
        for r in imp['weeks'][wk]:
            latest_team[r[0]] = r[1]
    for r in imp['season_rows']:
        latest_team.setdefault(r[0], r[1])
    bio = {}
    for pid in imp['players']:
        j, b, t = ros.get(pid, (None, None, None))
        approx = 0
        if pid in prev and not prev[pid][3]:
            j, b, t = prev[pid][0], prev[pid][1], prev[pid][2] or t
        if j is None:
            j = jer.get(pid)
        if b is None and pid in dob:
            b, approx = dob[pid], 1
        bio[pid] = [j, b, t or latest_team.get(pid, ''), approx]

    # the daily game's pool: fantasy-relevant offense with a known number and birth date
    pool = sorted({r[0] for r in imp['season_rows'] if imp['players'][r[0]][1] in ('QB', 'RB', 'WR', 'TE')
                   and ((r[8] or 0) >= 9 or (imp['players'][r[0]][1] == 'QB' and r[2] >= 4))
                   and bio[r[0]][0] is not None and bio[r[0]][1]})

    today = datetime.datetime.now(ZoneInfo('America/New_York')).date()
    start = old.get('start') or today.isoformat()
    daily = {d: p for d, p in (old.get('daily') or {}).items() if d <= today.isoformat()}   # frozen
    day = today if today.isoformat() not in daily else today + datetime.timedelta(days=1)
    while day <= today + datetime.timedelta(days=AHEAD):
        recent = {daily.get((day - datetime.timedelta(days=k)).isoformat()) for k in range(1, NO_REPEAT + 1)}
        options = [p for p in pool if p not in recent] or pool
        daily[day.isoformat()] = random.Random('pp-daily-' + day.isoformat()).choice(options)
        day += datetime.timedelta(days=1)
    for p in daily.values():   # make sure every scheduled answer can be shown, even if he later drops out of the pool
        if p not in bio and p in ros:
            j, b, t = ros[p]
            bio[p] = [j, b, t, 0]
    stats, season_stats = box_scores(imp, pool)
    if stats is None:
        stats, season_stats = old.get('stats', {}), old.get('season_stats', {})
    out = {'season': SEASON, 'start': start, 'roster': bool(ros) or bool(prev), 'bio': bio, 'pool': pool, 'daily': dict(sorted(daily.items())),
           'stats': stats, 'season_stats': season_stats}
    json.dump(out, open(D('play.json'), 'w'), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    known = sum(1 for v in bio.values() if v[0] is not None)
    print(f"play.json: {len(bio)} players ({known} with jersey numbers, roster file {'used' if ros else 'missing: kept the last run’s details' if prev else 'missing: using play-by-play/draft fallbacks'}), "
          f"{len(pool)} in the daily pool, puzzles {min(out['daily'])} to {max(out['daily'])}")


if __name__ == '__main__':
    main()
