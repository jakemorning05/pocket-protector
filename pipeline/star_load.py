"""Star player factor: how much a team loses when the players ruled out are good ones, not just how much they played.

The model's injury feature counts snap share: a WR3 who plays 80% of snaps counts about as much as a WR1 who plays 90%.
This adds, for every Out/Doubtful non-QB player, what he actually did before the game (play-by-play, walk-forward: only
games before the one predicted, plus last season at a discount):

  vol   offense: his share of the team's targets + carries per game played (stars get the ball)
  epa   offense: expected points he added per game above an average target or carry on the same volume
  imp   defense: his impact plays per game (sack 1, half sack 0.5, interception 1.5, forced fumble 1.25, tackle for loss 0.5,
        pass defensed 0.5; the same weights as the Player Impact Ratings)

Each team-week sums its out players. features.py adds home-minus-away differences (d_star_vol, d_star_epa, d_star_imp).
Quarterbacks are left out: they go through the QB rating.
"""
import os, re
import numpy as np, pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
FIX = {'SD': 'LAC', 'OAK': 'LV', 'STL': 'LA', 'LAR': 'LA'}
LAST_SEASON_W = 0.5      # last season's games count half
PRIOR_GAMES = 3.0        # shrink each player's per-game numbers toward zero by this many empty games
COLS = ['season', 'week', 'season_type', 'posteam', 'defteam', 'play_type', 'epa', 'rusher_player_id', 'receiver_player_id',
        'two_point_attempt', 'sack_player_id', 'half_sack_1_player_id', 'half_sack_2_player_id', 'interception_player_id',
        'forced_fumble_player_1_player_id', 'forced_fumble_player_2_player_id', 'tackle_for_loss_1_player_id',
        'tackle_for_loss_2_player_id', 'pass_defense_1_player_id', 'pass_defense_2_player_id']
IMP_W = {'sack_player_id': 1.0, 'half_sack_1_player_id': 0.5, 'half_sack_2_player_id': 0.5, 'interception_player_id': 1.5,
         'forced_fumble_player_1_player_id': 1.25, 'forced_fumble_player_2_player_id': 1.25, 'tackle_for_loss_1_player_id': 0.5,
         'tackle_for_loss_2_player_id': 0.5, 'pass_defense_1_player_id': 0.5, 'pass_defense_2_player_id': 0.5}


def player_weeks(seasons):
    """One row per (season, week, team, player): opportunities, EPA on them, impact plays."""
    off, dfn = [], []
    for s in seasons:
        f = f'{D}/play_by_play_{s}.csv.gz'
        if not os.path.exists(f):
            continue
        p = pd.read_csv(f, usecols=lambda c: c in COLS, low_memory=False)
        p = p[(p.season_type == 'REG')]
        p['posteam'] = p.posteam.replace(FIX); p['defteam'] = p.defteam.replace(FIX)
        plays = p[p.play_type.isin(['pass', 'run']) & (p.two_point_attempt != 1)]
        tgt = plays[plays.receiver_player_id.notna()][['season', 'week', 'posteam', 'receiver_player_id', 'epa']].rename(columns={'receiver_player_id': 'pid'})
        car = plays[(plays.play_type == 'run') & plays.rusher_player_id.notna()][['season', 'week', 'posteam', 'rusher_player_id', 'epa']].rename(columns={'rusher_player_id': 'pid'})
        # EPA above an average target / an average carry that season (carries average far less EPA than targets, so
        # a running back isn't marked below average just for running)
        tgt['above'] = tgt.epa - tgt.epa.mean(); car['above'] = car.epa - car.epa.mean()
        o = pd.concat([tgt, car]).groupby(['season', 'week', 'posteam', 'pid']).agg(opps=('epa', 'count'), above=('above', 'sum')).reset_index()
        o = o.rename(columns={'posteam': 'team'})
        team_opps = o.groupby(['season', 'week', 'team']).opps.transform('sum')
        o['share'] = o.opps / team_opps
        off.append(o)
        rows = []
        for c, w in IMP_W.items():
            x = p[p[c].notna()][['season', 'week', 'defteam', c]].rename(columns={c: 'pid', 'defteam': 'team'})
            x['imp'] = w; rows.append(x)
        d = pd.concat(rows).groupby(['season', 'week', 'team', 'pid']).imp.sum().reset_index()
        dfn.append(d)
    return pd.concat(off, ignore_index=True), pd.concat(dfn, ignore_index=True)


class StarValues:
    """Walk-forward per-player values: value(pid, season, week) uses only games before that week (and last season)."""

    def __init__(self, seasons):
        self.off, self.dfn = player_weeks(seasons)
        self.off_by = {k: g.sort_values('week') for k, g in self.off.groupby('pid')}
        self.def_by = {k: g.sort_values('week') for k, g in self.dfn.groupby('pid')}

    def _prior_rows(self, g, s, w):
        cur = g[(g.season == s) & (g.week < w)]
        last = g[g.season == s - 1]
        return cur, last

    def value(self, pid, s, w):
        vol = epa = imp = 0.0
        g = self.off_by.get(pid)
        if g is not None:
            cur, last = self._prior_rows(g, s, w)
            n = len(cur) + LAST_SEASON_W * len(last) + PRIOR_GAMES
            if len(cur) or len(last):
                vol = (cur.share.sum() + LAST_SEASON_W * last.share.sum()) / n
                epa = (cur.above.sum() + LAST_SEASON_W * last.above.sum()) / n
        g = self.def_by.get(pid)
        if g is not None:
            cur, last = self._prior_rows(g, s, w)
            n = len(cur) + LAST_SEASON_W * len(last) + PRIOR_GAMES
            if len(cur) or len(last):
                imp = (cur.imp.sum() + LAST_SEASON_W * last.imp.sum()) / n
        return vol, epa, imp


GROUP = {'RB': 'RB', 'HB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'DE': 'DL', 'DT': 'DL', 'NT': 'DL', 'DL': 'DL', 'EDGE': 'DL',
         'LB': 'LB', 'ILB': 'LB', 'MLB': 'LB', 'OLB': 'LB', 'CB': 'DB', 'S': 'DB', 'FS': 'DB', 'SS': 'DB', 'DB': 'DB', 'SAF': 'DB'}


def history_by_group(sv, seasons):
    """(season, week, team) -> {(group, part): value} for that week's Out/Doubtful non-QB players, part in vol/epa/imp."""
    out = {}
    for s in seasons:
        f = f'{D}/injuries_{s}.csv'
        if not os.path.exists(f):
            continue
        inj = pd.read_csv(f, low_memory=False)
        inj = inj[(inj.game_type == 'REG') & inj.report_status.isin(['Out', 'Doubtful']) & (inj.position != 'QB') & inj.gsis_id.notna()]
        inj['team'] = inj.team.replace(FIX)
        for (team, wk), grp in inj.groupby(['team', 'week']):
            d = {}
            for pid, pos in grp.drop_duplicates('gsis_id')[['gsis_id', 'position']].itertuples(index=False):
                g = GROUP.get(pos, 'OTHER')
                for part, v in zip(('vol', 'epa', 'imp'), sv.value(pid, s, int(wk))):
                    d[(g, part)] = d.get((g, part), 0.0) + float(v)
            out[(s, int(wk), team)] = d
    return out


def history_loads(sv, seasons):
    """(season, week, team) -> (vol, epa, imp) summed over that week's Out/Doubtful non-QB players on the official report."""
    out = {}
    for s in seasons:
        f = f'{D}/injuries_{s}.csv'
        if not os.path.exists(f):
            continue
        inj = pd.read_csv(f, low_memory=False)
        inj = inj[(inj.game_type == 'REG') & inj.report_status.isin(['Out', 'Doubtful']) & (inj.position != 'QB') & inj.gsis_id.notna()]
        inj['team'] = inj.team.replace(FIX)
        for (team, wk), grp in inj.groupby(['team', 'week']):
            tot = np.zeros(3)
            for pid in grp.gsis_id.unique():
                tot += sv.value(pid, s, int(wk))
            out[(s, int(wk), team)] = tuple(float(x) for x in tot)
    return out


def norm(n):
    n = re.sub(r"[^a-z ]", "", str(n).lower())
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n).strip()


def name_to_gsis(season):
    """Normalized full name -> gsis id, by team, from that season's roster (for the news-based outs of upcoming games)."""
    f = f'{D}/roster_{season}.csv'
    if not os.path.exists(f):
        return {}
    r = pd.read_csv(f, low_memory=False)
    r = r[r.gsis_id.notna()]
    r['team'] = r.team.replace(FIX)
    return {(t, norm(n)): g for t, n, g in zip(r.team, r.full_name, r.gsis_id)}
