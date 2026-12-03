"""Player Impact Ratings (0-100) from nflverse play-by-play.

How a rating is made (the same recipe for one game or a season to date):
  Offense (QB, RB, WR, TE): every pass, run and target the player was part of.
    EPA   expected points added on those plays (QBs: qb_epa, which doesn't charge them for a receiver's fumble)
    WPA   win probability added on those plays
    SR    success rate (share of those plays that nflfastR marks successful)
    VOL   share of his team's offensive plays that went through him
  Defense (DL, LB, DB): the big plays a defender made.
    IMP   impact plays: sack 1 (half sack 0.5), interception 1.5, forced fumble 1.25, tackle for loss 0.5, pass defensed 0.5
    EPA   expected points taken away on those plays (minus the offense's EPA, split between players credited on the play)
    WPA   win probability taken away on those plays
    STOP  share of his tackles that ended a failed play for the offense
    VOL   share of his team's defensive snaps he played (snap counts)
  Each part is turned into a z-score against qualified 2023-2025 regular-season games (or seasons) at the same position,
  combined with fixed weights, and the result is reported as a percentile of that 2023-2025 distribution:
  a 90 means better than 90% of qualified games at that position over the last three seasons.
  90+ Elite, 75-89 Strong, 50-74 Solid, under 50 Rough.
  Minimum usage keeps one-play flukes off the boards (see MIN_GAME / MIN_SEASON).
  A game's Top 3 (and each week's Top 5) are the qualified players who added the most value in points, EPA plus
  10 x WPA (a 10% swing in win chance counts like one expected point), so the rarest-at-his-position defender doesn't
  automatically outrank a four-touchdown quarterback. Each still shows his 0-100 rating.

Writes data/player_impact.json (per-game top 3 + biggest dud, weekly and season boards by position, buy/sell flags vs
fantasy points) and caches the 2023-2025 reference in data/impact_ref.json (rebuilt when missing or when REF_VERSION changes).
"""
import json, os, re, sys, datetime
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda *p: os.path.join(ROOT, 'data', *p)
SEASON = 2026
REF_SEASONS = (2023, 2024, 2025)
REF_VERSION = 3
GROUPS = ('QB', 'RB', 'WR', 'TE', 'DL', 'LB', 'DB')
OFF, DEF = ('QB', 'RB', 'WR', 'TE'), ('DL', 'LB', 'DB')
W_OFF = {'epa': 0.45, 'wpa': 0.25, 'sr': 0.15, 'vol': 0.15}
W_DEF = {'imp': 0.30, 'epa': 0.30, 'wpa': 0.15, 'stop': 0.10, 'vol': 0.15}
IMPACT_W = {'sack': 1.0, 'int': 1.5, 'ff': 1.25, 'tfl': 0.5, 'pd': 0.5}
# plays involved (offense) or defensive snaps / plays made (defense) needed to be rated
MIN_GAME = {'QB': 15, 'RB': 8, 'WR': 4, 'TE': 3, 'DL': 15, 'LB': 15, 'DB': 15}
MIN_SEASON = {'QB': 120, 'RB': 50, 'WR': 30, 'TE': 25, 'DL': 150, 'LB': 150, 'DB': 150}
TIERS = [[90, 'Elite'], [75, 'Strong'], [50, 'Solid'], [0, 'Rough']]
KEEP_WEEK = {'QB': 32, 'RB': 30, 'WR': 40, 'TE': 24, 'DEF': 45}   # rows per week kept for the site
POS_GROUP = {'QB': 'QB', 'RB': 'RB', 'HB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'DE': 'DL', 'DT': 'DL', 'NT': 'DL', 'DL': 'DL',
             'LB': 'LB', 'ILB': 'LB', 'MLB': 'LB', 'OLB': 'LB', 'CB': 'DB', 'S': 'DB', 'FS': 'DB', 'SS': 'DB', 'DB': 'DB', 'SAF': 'DB'}

PBP_COLS = ['game_id', 'season_type', 'week', 'posteam', 'defteam', 'play_type', 'qb_kneel', 'qb_spike', 'two_point_attempt',
            'epa', 'qb_epa', 'wpa', 'success', 'passer_player_id', 'passer_player_name', 'rusher_player_id', 'rusher_player_name',
            'receiver_player_id', 'receiver_player_name', 'sack_player_id', 'sack_player_name', 'half_sack_1_player_id', 'half_sack_1_player_name',
            'half_sack_2_player_id', 'half_sack_2_player_name', 'interception_player_id', 'interception_player_name',
            'tackle_for_loss_1_player_id', 'tackle_for_loss_1_player_name', 'tackle_for_loss_2_player_id', 'tackle_for_loss_2_player_name',
            'pass_defense_1_player_id', 'pass_defense_1_player_name', 'pass_defense_2_player_id', 'pass_defense_2_player_name',
            'forced_fumble_player_1_player_id', 'forced_fumble_player_1_player_name', 'forced_fumble_player_1_team',
            'forced_fumble_player_2_player_id', 'forced_fumble_player_2_player_name', 'forced_fumble_player_2_team',
            'solo_tackle_1_player_id', 'solo_tackle_1_player_name', 'solo_tackle_1_team', 'solo_tackle_2_player_id', 'solo_tackle_2_player_name', 'solo_tackle_2_team',
            'assist_tackle_1_player_id', 'assist_tackle_1_player_name', 'assist_tackle_1_team', 'assist_tackle_2_player_id', 'assist_tackle_2_player_name', 'assist_tackle_2_team',
            'assist_tackle_3_player_id', 'assist_tackle_3_player_name', 'assist_tackle_3_team', 'assist_tackle_4_player_id', 'assist_tackle_4_player_name', 'assist_tackle_4_team',
            'tackle_with_assist_1_player_id', 'tackle_with_assist_1_player_name', 'tackle_with_assist_1_team',
            'tackle_with_assist_2_player_id', 'tackle_with_assist_2_player_name', 'tackle_with_assist_2_team']


# ---------------------------------------------------------------- names: play-by-play "Mi.Wilson" <-> snap counts "Michael Wilson"
SUFFIX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
_n = lambda s: re.sub(r'[^a-z]', '', str(s).lower())


def split_full(name):
    toks = [t for t in str(name).replace(',', ' ').split() if _n(t) not in SUFFIX]
    return (_n(toks[0]), _n(''.join(toks[1:]))) if len(toks) >= 2 else (_n(name), '')


def split_abbr(name):
    s = str(name)
    if '.' not in s or ' ' in s.split('.', 1)[0]:
        return split_full(s)
    a, b = s.split('.', 1)
    return _n(a), _n(''.join(t for t in b.split() if _n(t) not in SUFFIX))


def snap_index(season):
    """(game_id, team, last name) -> [(first name, group, offense %, defense %, defense snaps)] from snap counts."""
    try:
        s = pd.read_csv(D(f'snap_counts_{season}.csv'), usecols=['game_id', 'game_type', 'player', 'position', 'team', 'offense_pct', 'defense_pct', 'defense_snaps'])
    except FileNotFoundError:
        return {}
    s = s[s.game_type == 'REG']
    idx = {}
    for r in s.itertuples(index=False):
        f, l = split_full(r.player)
        idx.setdefault((r.game_id, r.team, l), []).append((f, POS_GROUP.get(r.position), r.offense_pct, r.defense_pct, r.defense_snaps))
    return idx


def snap_lookup(idx, game, team, abbr):
    f, l = split_abbr(abbr)
    c = [x for x in idx.get((game, team, l), []) if x[0].startswith(f) or f.startswith(x[0])]
    return c[0] if len(c) == 1 else None


# ---------------------------------------------------------------- play-by-play -> per player-game parts
def load_pbp(season):
    p = pd.read_csv(D(f'play_by_play_{season}.csv.gz'), usecols=lambda c: c in PBP_COLS, low_memory=False)
    p = p[(p.season_type == 'REG') & p.play_type.isin(['pass', 'run']) & (p.qb_kneel.fillna(0) == 0) & (p.qb_spike.fillna(0) == 0)
          & (p.two_point_attempt.fillna(0) == 0) & p.epa.notna()].copy()
    p['wpa'] = p.wpa.fillna(0.0)
    return p


def offense_games(p):
    """One row per (game, player): EPA, WPA, plays, successes, team plays (all plays he was the passer, rusher or target on)."""
    parts = []
    for col, ecol in (('passer_player_id', 'qb_epa'), ('rusher_player_id', 'epa'), ('receiver_player_id', 'epa')):
        q = p[p[col].notna()]
        role = col.split('_')[0]
        parts.append(pd.DataFrame({'play': q.index, 'game_id': q.game_id, 'week': q.week, 'team': q.posteam, 'pid': q[col], 'name': q[col.replace('_id', '_name')],
                                   'epa': q[ecol].fillna(q.epa), 'wpa': q.wpa, 'succ': q.success.fillna(0), 'role': role}))
    # one row per play per player (if a QB shows up as passer and rusher on the same play, the passer row wins)
    x = pd.concat(parts).drop_duplicates(subset=['play', 'pid'], keep='first')
    g = x.groupby(['game_id', 'week', 'team', 'pid'], as_index=False).agg(name=('name', 'first'), epa=('epa', 'sum'), wpa=('wpa', 'sum'),
                                                                         plays=('epa', 'size'), succ=('succ', 'sum'),
                                                                         passes=('role', lambda r: (r == 'passer').sum()))
    tp = p.groupby(['game_id', 'posteam']).size().rename('team_plays').reset_index().rename(columns={'posteam': 'team'})
    g = g.merge(tp, on=['game_id', 'team'], how='left')
    g['sr'] = g.succ / g.plays
    g['vol'] = g.plays / g.team_plays
    return g


def defense_games(p):
    """One row per (game, defender): impact score, EPA and WPA taken away, tackles, stops, counts of each impact play."""
    credits = []
    def add(id_col, name_col, kind, share, team_col=None):
        q = p[p[id_col].notna()]
        if team_col:
            q = q[q[team_col] == q.defteam]
        credits.append(pd.DataFrame({'play': q.index, 'game_id': q.game_id, 'week': q.week, 'team': q.defteam, 'pid': q[id_col], 'name': q[name_col],
                                     'kind': kind, 'share': share, 'epa': q.epa, 'wpa': q.wpa, 'succ': q.success.fillna(0)}))
    add('sack_player_id', 'sack_player_name', 'sack', 1.0)
    add('half_sack_1_player_id', 'half_sack_1_player_name', 'sack', 0.5)
    add('half_sack_2_player_id', 'half_sack_2_player_name', 'sack', 0.5)
    add('interception_player_id', 'interception_player_name', 'int', 1.0)
    for i in (1, 2):
        add(f'tackle_for_loss_{i}_player_id', f'tackle_for_loss_{i}_player_name', 'tfl', 1.0)
        add(f'pass_defense_{i}_player_id', f'pass_defense_{i}_player_name', 'pd', 1.0)
        add(f'forced_fumble_player_{i}_player_id', f'forced_fumble_player_{i}_player_name', 'ff', 1.0, f'forced_fumble_player_{i}_team')
    imp = pd.concat(credits, ignore_index=True)
    # a sack that is also logged as a tackle for loss counts once, as the sack
    sk = set(zip(imp.play[imp.kind == 'sack'], imp.pid[imp.kind == 'sack']))
    imp = imp[~((imp.kind == 'tfl') & pd.Series(list(zip(imp.play, imp.pid))).isin(sk).values)].copy()
    # two players on one tackle for loss (or two pass defenses) share it
    m = imp.kind.isin(['tfl', 'pd'])
    imp.loc[m, 'share'] = 1.0 / imp[m].groupby(['play', 'kind']).pid.transform('size')
    imp['w'] = imp.kind.map(IMPACT_W) * imp.share
    # EPA / WPA taken away on a play are split across everyone credited with an impact play on it
    n_on_play = imp.groupby('play').pid.transform('nunique')
    imp['epa_s'] = -imp.epa / n_on_play
    imp['wpa_s'] = -imp.wpa / n_on_play
    per_play = imp.groupby(['game_id', 'week', 'team', 'pid', 'play'], as_index=False).agg(name=('name', 'first'), w=('w', 'sum'), epa_s=('epa_s', 'first'), wpa_s=('wpa_s', 'first'))
    g = per_play.groupby(['game_id', 'week', 'team', 'pid'], as_index=False).agg(name=('name', 'first'), imp=('w', 'sum'), epa=('epa_s', 'sum'), wpa=('wpa_s', 'sum'), n_imp=('play', 'size'))
    cnt = imp.pivot_table(index=['game_id', 'pid'], columns='kind', values='share', aggfunc='sum', fill_value=0).reset_index()
    g = g.merge(cnt, on=['game_id', 'pid'], how='left')
    # tackles and stops
    tk = []
    for c in ['solo_tackle_1', 'solo_tackle_2', 'assist_tackle_1', 'assist_tackle_2', 'assist_tackle_3', 'assist_tackle_4', 'tackle_with_assist_1', 'tackle_with_assist_2']:
        q = p[p[c + '_player_id'].notna() & (p[c + '_team'] == p.defteam)]
        tk.append(pd.DataFrame({'game_id': q.game_id, 'week': q.week, 'team': q.defteam, 'pid': q[c + '_player_id'], 'name': q[c + '_player_name'], 'stop': (q.success.fillna(1) == 0).astype(int)}))
    tk = pd.concat(tk).groupby(['game_id', 'week', 'team', 'pid'], as_index=False).agg(name2=('name', 'first'), tkl=('stop', 'size'), stops=('stop', 'sum'))
    g = g.merge(tk, on=['game_id', 'week', 'team', 'pid'], how='outer')
    g['name'] = g.name.fillna(g.name2)
    for c in ['imp', 'epa', 'wpa', 'n_imp', 'tkl', 'stops', 'sack', 'int', 'tfl', 'pd', 'ff']:
        if c not in g:
            g[c] = 0.0
        g[c] = g[c].fillna(0.0)
    g['stop'] = np.where(g.tkl > 0, g.stops / g.tkl.clip(lower=1), np.nan)
    return g.drop(columns=['name2'])


def attach_snaps(g, idx, side):
    """Group (position) and snap share from snap counts, by name within the game and team."""
    looks = [snap_lookup(idx, r.game_id, r.team, r.name) for r in g[['game_id', 'team', 'name']].itertuples(index=False)]
    g['grp_snap'] = [x[1] if x else None for x in looks]
    g['snap'] = [(x[2] if side == 'off' else x[3]) if x else np.nan for x in looks]
    g['dsnaps'] = [x[4] if x else np.nan for x in looks]
    return g


def season_frames(season, positions=None):
    p = load_pbp(season)
    idx = snap_index(season)
    off = attach_snaps(offense_games(p), idx, 'off')
    de = attach_snaps(defense_games(p), idx, 'def')
    if positions is not None:   # this season: exact positions from the weekly stats file
        off['grp'] = off.pid.map(positions).fillna(off.grp_snap)
        de['grp'] = de.pid.map(positions).fillna(de.grp_snap)
    else:                       # past seasons: a player's most common snap-count position that year
        for g in (off, de):
            mode = g.dropna(subset=['grp_snap']).groupby('pid').grp_snap.agg(lambda s: s.value_counts().index[0])
            g['grp'] = g.pid.map(mode)
    off = off[off.grp.isin(OFF)].copy()
    de = de[de.grp.isin(DEF)].copy()
    # a QB's passing plays make him a QB on that day even if listed elsewhere (and vice versa for trick plays)
    off.loc[(off.passes >= 10), 'grp'] = 'QB'
    off = off[~((off.grp == 'QB') & (off.passes < 5) & (off.plays < MIN_GAME['QB']))]
    de['vol'] = de.snap
    for f in (off, de):
        f['name'] = f.name.fillna('')
    return off, de


def qualifies_game(grp, r):
    if grp in OFF:
        return r.plays >= MIN_GAME[grp]
    if not np.isnan(r.dsnaps):
        return r.dsnaps >= MIN_GAME[grp]
    return (r.tkl + r.n_imp) >= 4


def season_rows(off, de):
    """Season-to-date per-game rates for each player (rated by his most common position)."""
    o = off.groupby('pid').agg(name=('name', 'last'), team=('team', 'last'), grp=('grp', lambda s: s.value_counts().index[0]), gp=('game_id', 'nunique'),
                               epa=('epa', 'sum'), wpa=('wpa', 'sum'), plays=('plays', 'sum'), succ=('succ', 'sum'), vol=('vol', 'mean'))
    o['sr'] = o.succ / o.plays
    o['epa'] /= o.gp; o['wpa'] /= o.gp
    o['ok'] = o.plays >= o.grp.map(MIN_SEASON)
    d = de.groupby('pid').agg(name=('name', 'last'), team=('team', 'last'), grp=('grp', lambda s: s.value_counts().index[0]), gp=('game_id', 'nunique'),
                              imp=('imp', 'sum'), epa=('epa', 'sum'), wpa=('wpa', 'sum'), tkl=('tkl', 'sum'), stops=('stops', 'sum'), vol=('snap', 'mean'),
                              dsnaps=('dsnaps', 'sum'), n_imp=('n_imp', 'sum'), sack=('sack', 'sum'), int_=('int', 'sum'), tfl=('tfl', 'sum'), pd_=('pd', 'sum'), ff=('ff', 'sum'))
    d['stop'] = np.where(d.tkl > 0, d.stops / d.tkl.clip(lower=1), np.nan)
    for c in ('imp', 'epa', 'wpa'):
        d[c] /= d.gp
    d['ok'] = (d.dsnaps >= d.grp.map(MIN_SEASON)) | (d.dsnaps.isna() & ((d.tkl + d.n_imp) >= 30))
    return o.reset_index(), d.reset_index()


# ---------------------------------------------------------------- reference (2023-2025) and scoring
PARTS = {'off': list(W_OFF), 'def': list(W_DEF)}


def fit(frame, side):
    """Means, standard deviations and composite quantiles for one position group."""
    st = {}
    for c in PARTS[side]:
        v = frame[c].astype(float)
        st[c] = [float(v.mean()), float(v.std(ddof=0) or 1.0)]
    raw = composite(frame, side, st)
    qs = np.linspace(0, 1, 201)
    return {'n': int(len(frame)), 'parts': st, 'q': [round(float(x), 4) for x in np.quantile(raw, qs)]}


def composite(frame, side, st):
    w = W_OFF if side == 'off' else W_DEF
    tot = 0
    for c, wt in w.items():
        m, s = st[c]
        z = ((frame[c].astype(float) - m) / s).fillna(0.0).clip(-4, 4)   # missing (e.g. no snap count): average
        tot = tot + wt * z
    return np.asarray(tot, dtype=float)


def rate(frame, side, ref):
    raw = composite(frame, side, ref['parts'])
    q = np.asarray(ref['q']); probs = np.linspace(0, 1, len(q))
    return np.clip(np.round(np.interp(raw, q, probs) * 100), 0, 100).astype(int), raw


def build_reference():
    games, seasons = {g: [] for g in GROUPS}, {g: [] for g in GROUPS}
    for y in REF_SEASONS:
        print(f'  reference season {y}')
        off, de = season_frames(y)
        for grp in OFF:
            f = off[off.grp == grp]
            games[grp].append(f[[qualifies_game(grp, r) for r in f.itertuples(index=False)]])
        for grp in DEF:
            f = de[de.grp == grp]
            games[grp].append(f[[qualifies_game(grp, r) for r in f.itertuples(index=False)]])
        so, sd = season_rows(off, de)
        for grp in OFF:
            seasons[grp].append(so[(so.grp == grp) & so.ok])
        for grp in DEF:
            seasons[grp].append(sd[(sd.grp == grp) & sd.ok])
    ref = {'version': REF_VERSION, 'seasons': list(REF_SEASONS), 'weights': {'off': W_OFF, 'def': W_DEF, 'impact_plays': IMPACT_W},
           'game': {}, 'season': {}}
    for grp in GROUPS:
        side = 'off' if grp in OFF else 'def'
        ref['game'][grp] = fit(pd.concat(games[grp]), side)
        ref['season'][grp] = fit(pd.concat(seasons[grp]), side)
    return ref


def load_reference():
    try:
        ref = json.load(open(D('impact_ref.json')))
        if ref.get('version') == REF_VERSION:
            return ref
    except (FileNotFoundError, ValueError):
        pass
    print('Building the 2023-2025 reference (once)')
    ref = build_reference()
    json.dump(ref, open(D('impact_ref.json'), 'w'), separators=(',', ':'), allow_nan=False)
    return ref


# ---------------------------------------------------------------- stat lines and output
def fmt_int(v):
    return f'{int(round(v)):,}'


def line_week(grp, s):
    """Box-score line from the weekly stats file (s: one row) or None."""
    if s is None:
        return ''
    g = lambda k: float(s.get(k) or 0)
    if grp == 'QB':
        out = f"{g('completions'):.0f}/{g('attempts'):.0f}, {fmt_int(g('passing_yards'))} yds, {g('passing_tds'):.0f} TD"
        out += f", {g('passing_interceptions'):.0f} INT" if g('passing_interceptions') else ''
        out += f", {fmt_int(g('rushing_yards'))} rush" if g('rushing_yards') >= 15 or g('rushing_tds') else ''
        return out + (f" ({g('rushing_tds'):.0f} rush TD)" if g('rushing_tds') else '')
    if grp == 'RB':
        td = g('rushing_tds') + g('receiving_tds')
        return f"{g('carries'):.0f}-{fmt_int(g('rushing_yards'))}" + (f", {td:.0f} TD" if td else '') + (f" · {g('receptions'):.0f}-{fmt_int(g('receiving_yards'))} rec" if g('receptions') else '')
    if grp in ('WR', 'TE'):
        td = g('receiving_tds') + g('rushing_tds')
        return f"{g('receptions'):.0f}-{fmt_int(g('receiving_yards'))}" + (f", {td:.0f} TD" if td else '') + f" on {g('targets'):.0f} tgt"
    bits = []
    for k, one, many in (('def_sacks', 'sack', 'sacks'), ('def_interceptions', 'INT', 'INT'), ('def_fumbles_forced', 'FF', 'FF'), ('def_tackles_for_loss', 'TFL', 'TFL'), ('def_pass_defended', 'PD', 'PD')):
        v = g(k)
        if v:
            bits.append(f"{v:g} {one if v == 1 else many}")
    tk = g('def_tackles_solo') + g('def_tackle_assists') + g('def_tackles_with_assist')
    if tk:
        bits.append(f'{tk:.0f} tkl')
    return ' · '.join(bits)


def line_season(grp, s):
    g = lambda k: float(s.get(k) or 0)
    if grp == 'QB':
        return f"{fmt_int(g('passing_yards'))} yds, {g('passing_tds'):.0f} TD, {g('passing_interceptions'):.0f} INT" + (f", {fmt_int(g('rushing_yards'))} rush" if g('rushing_yards') >= 100 else '')
    if grp == 'RB':
        return f"{fmt_int(g('rushing_yards'))} rush, {g('rushing_tds') + g('receiving_tds'):.0f} TD · {g('receptions'):.0f}-{fmt_int(g('receiving_yards'))} rec"
    if grp in ('WR', 'TE'):
        return f"{g('receptions'):.0f}-{fmt_int(g('receiving_yards'))}, {g('receiving_tds'):.0f} TD on {g('targets'):.0f} tgt"
    return line_week(grp, s)


def tier(r):
    return next(name for lo, name in TIERS if r >= lo)


def main():
    t0 = datetime.datetime.now()
    ref = load_reference()
    st = pd.read_csv(D(f'stats_player_week_{SEASON}.csv'), low_memory=False)
    st = st[st.season_type == 'REG']
    st = st.copy()
    pos = st.assign(grp=np.where(st.position_group.isin(['DL', 'LB', 'DB']), st.position_group, st.position.map(POS_GROUP))) \
            .dropna(subset=['grp']).groupby('player_id').grp.agg(lambda s: s.value_counts().index[0]).to_dict()
    names = st.groupby('player_id').player_display_name.last().to_dict()
    sweek = {(r['player_id'], int(r['week'])): r for r in st.to_dict('records')}
    off, de = season_frames(SEASON, pos)
    off['name'] = off.pid.map(names).fillna(off.name); de['name'] = de.pid.map(names).fillna(de.name)

    rows = []   # every qualified player-game this season
    for side, frame, grps in (('off', off, OFF), ('def', de, DEF)):
        for grp in grps:
            f = frame[frame.grp == grp].copy()
            if f.empty:
                continue
            f = f[[qualifies_game(grp, r) for r in f.itertuples(index=False)]].copy()
            if f.empty:
                continue
            f['rating'], f['raw'] = rate(f, side, ref['game'][grp])
            f['side'] = side
            rows.append(f)
    allg = pd.concat(rows, ignore_index=True)
    allg['ppr'] = [float((sweek.get((p, int(w))) or {}).get('fantasy_points_ppr') or 0) for p, w in zip(allg.pid, allg.week)]
    allg['line'] = [line_week(g, sweek.get((p, int(w)))) for p, w, g in zip(allg.pid, allg.week, allg.grp)]
    allg['opp'] = [gid.split('_')[2] if gid.split('_')[3] == t else gid.split('_')[3] for gid, t in zip(allg.game_id, allg.team)]

    # buy low / sell high: impact well above (or below) where his fantasy points rank at his position
    def flags(frame, ppr_col, gap, min_ppr):
        # b = buy low (impact well above his fantasy-points rank at his position), s = sell high (the reverse);
        # buy flags need real fantasy volume so deep backups with two good touches don't show up
        out = pd.Series('', index=frame.index)
        for grp in OFF:
            m = frame.grp == grp
            if m.sum() < 5:
                continue
            fpct = frame.loc[m, ppr_col].rank(pct=True) * 100
            d = frame.loc[m, 'rating'] - fpct
            out.loc[d[(d >= gap) & (frame.loc[m, 'rating'] >= 60) & (frame.loc[m, ppr_col] >= min_ppr)].index] = 'b'
            out.loc[d[(d <= -gap) & (fpct >= 50)].index] = 's'
        return out
    allg['flag'] = ''
    for wk, idx in allg.groupby('week').groups.items():
        allg.loc[idx, 'flag'] = flags(allg.loc[idx], 'ppr', 30, 5)
    allg['mvp'] = allg.epa + 10 * allg.wpa   # value added in points: what orders a game's Top 3 and the weekly Top 5

    players = {}
    def pl(pid, name, grp):
        players.setdefault(pid, [name, grp])
        return pid
    r1 = lambda v: round(float(v), 1)
    pctp = lambda v: int(round(float(v) * 100))

    weeks = {}
    for wk, f in allg.groupby('week'):
        keep = []
        for grp in OFF:
            keep.append(f[f.grp == grp].sort_values(['rating', 'raw'], ascending=False).head(KEEP_WEEK[grp]))
        keep.append(f[f.side == 'def'].sort_values(['rating', 'raw'], ascending=False).head(KEEP_WEEK['DEF']))
        k = pd.concat(keep).sort_values(['rating', 'mvp'], ascending=False)
        weeks[str(int(wk))] = [[pl(r.pid, r.name, r.grp), r.team, r.opp, int(r.rating), r1(r.epa), pctp(r.wpa),
                               pctp(r.sr) if r.side == 'off' else (pctp(r.stop) if not np.isnan(r.stop) else None), r.line,
                               r1(r.ppr) if r.side == 'off' else None, r.flag] for r in k.itertuples(index=False)]

    # per-game top 3 and the biggest dud (a featured offensive player who had a rough day)
    games = {}
    for gid, f in allg.groupby('game_id'):
        top = f.sort_values('mvp', ascending=False).head(3)
        feat = f[(f.side == 'off') & ((f.grp == 'QB') | (f.vol >= 0.18))]
        dud = feat.sort_values(['rating', 'mvp']).head(1)
        dud = dud[dud.rating <= 20]
        ent = lambda r: [r.pid, r.name, r.grp, r.team, int(r.rating), r.line, r1(r.epa), pctp(r.wpa)]
        games[gid] = {'top': [ent(r) for r in top.itertuples(index=False)], 'dud': ent(next(dud.itertuples(index=False))) if len(dud) else None}

    # each week's 8 roughest days by featured offensive players (QBs, or 18%+ of the team's plays), lowest rating first:
    # the social pack's weekly Bottom 5 (social/pack.py). Same entry format as a game's dud. Not shipped to the site.
    bottom = {}
    for wk, f in allg.groupby('week'):
        feat = f[(f.side == 'off') & ((f.grp == 'QB') | (f.vol >= 0.18))]
        bottom[str(int(wk))] = [[r.pid, r.name, r.grp, r.team, int(r.rating), r.line, r1(r.epa), pctp(r.wpa)]
                                for r in feat.sort_values(['rating', 'mvp']).head(8).itertuples(index=False)]

    # season to date
    so, sd = season_rows(off, de)
    srows = []
    for side, frame, grps in (('off', so, OFF), ('def', sd, DEF)):
        for grp in grps:
            f = frame[(frame.grp == grp) & frame.ok].copy()
            if f.empty:
                continue
            f['rating'], f['raw'] = rate(f, side, ref['season'][grp])
            f['side'] = side
            srows.append(f)
    sea = pd.concat(srows, ignore_index=True)
    stsum = st.groupby('player_id').sum(numeric_only=True)
    gp = st.groupby('player_id').week.nunique()
    sea['ppr_pg'] = [float(stsum.at[p, 'fantasy_points_ppr'] / gp[p]) if p in stsum.index else 0.0 for p in sea.pid]
    sea['line'] = [line_season(g, stsum.loc[p]) if p in stsum.index else '' for p, g in zip(sea.pid, sea.grp)]
    sea['name'] = sea.pid.map(names).fillna(sea.name).fillna('')
    sea['flag'] = flags(sea, 'ppr_pg', 20, 8)
    sea['mvp'] = sea.epa + 10 * sea.wpa
    sea = sea.sort_values(['rating', 'mvp'], ascending=False)
    season = [[pl(r.pid, r.name, r.grp), r.team, int(r.gp), int(r.rating), r1(r.epa), pctp(r.wpa),
               pctp(r.sr) if r.side == 'off' else (pctp(r.stop) if not np.isnan(r.stop) else None), r.line,
               r1(r.ppr_pg) if r.side == 'off' else None, r.flag] for r in sea.itertuples(index=False)]

    thru = int(allg.week.max())
    # dated by the last game rated (not the clock), so a refresh with no new games leaves the file byte-identical
    days = {g['id']: g['day'] for g in json.load(open(D('site_data.json')))['games']}
    last = max((days[g] for g in allg.game_id.unique() if g in days), default='')
    asof = 'games through ' + datetime.date.fromisoformat(last).strftime('%a, %b %-d') if last else ''
    out = {'season': SEASON, 'thru': thru, 'asof': asof,
           'ref': f'{REF_SEASONS[0]}–{REF_SEASONS[-1]}', 'tiers': TIERS, 'weights': {'off': W_OFF, 'def': W_DEF, 'impact_plays': IMPACT_W},
           'min_game': MIN_GAME, 'min_season': MIN_SEASON,
           'cols': ['pid', 'team', 'opp|gp', 'rating', 'epa', 'wpa%', 'success%|stop%', 'line', 'ppr', 'flag'],
           'players': players, 'weeks': weeks, 'season_rows': season, 'games': games, 'bottom': bottom}
    json.dump(out, open(D('player_impact.json'), 'w'), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    n_elite = int((allg.rating >= 90).sum())
    print(f'player_impact.json: weeks 1-{thru}, {len(allg):,} rated player-games ({n_elite} elite), {len(sea)} season rows, '
          f'{len(games)} games · {(datetime.datetime.now() - t0).seconds}s')


if __name__ == '__main__':
    main()
