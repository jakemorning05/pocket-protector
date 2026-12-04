"""Who is out and who is back for each team's next game: one answer for the team model, fantasy and player props.

Sources, combined in this order:
  1. The official injury report (data/injuries_2026.csv, nflverse): Out / Doubtful. When the report for the team's next game
     isn't in the data yet (nflverse lags a day or two), the previous week's report carries forward, EXCEPT players the
     news says are playing (they were out last week and are back now).
  2. data/news.json (curated during the week): the watch list's status for that game (Ruled out, IR, Week to week ... count
     as out; Good to go, Activated, Expected to play, Full ... count as playing) and the late-news injuries list (Out /
     Doubtful).
  3. data/overrides.json: players_out (always out for that team) and returning (always back).
A player the news marks as playing is never counted out from a carried-forward report, and a player who is out by any
source is never counted as back.

    AV = Availability(next_games)            # {team: (game_id, week)}
    AV.out(team)    -> {normalized name: reason}
    AV.back(team)   -> {normalized name: reason}   (news says playing, or overrides 'returning')
    AV.stale(team)  -> True when the official report for the next game isn't in the data yet
"""
import json, os, re
import pandas as pd

D = os.environ.get('PP_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')   # PP_DATA: tests
FIX = {'SD': 'LAC', 'OAK': 'LV', 'STL': 'LA', 'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS', 'LVR': 'LV'}

# news.json watch statuses are free text written during the week; anything not matched is neutral (practice notes etc.)
PLAYING = re.compile(r'^\s*(good to go|activated|active\b|expected to (play|start|suit up)|starter|starting|will (play|start)|playing|'
                     r'full\b|full participant|cleared|probable|off the injury report|returning|returns|back in the lineup)', re.I)
OUT = re.compile(r'\b(out|ruled out|ir|ir-dfr|pup|nfi|doubtful|week to week|weeks|months|rest of|season|inactive|suspended|'
                 r'expected back soon|will not play|won.t play|not expected to play)\b', re.I)


def norm(n):
    n = re.sub(r"[^a-z ]", "", str(n).lower().replace('-', ' '))
    return re.sub(r"\s+", " ", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)).strip()


def watch_kind(status):
    """'out', 'playing' or None for a news.json watch status."""
    s = str(status or '')
    if PLAYING.search(s): return 'playing'
    if OUT.search(s): return 'out'
    return None


class Availability:
    def __init__(self, next_games, season=2026):
        self.next = next_games
        try:
            inj = pd.read_csv(f'{D}/injuries_{season}.csv')
            inj['team'] = inj.team.replace(FIX)
            inj = inj[inj.game_type == 'REG'] if 'game_type' in inj.columns else inj
        except FileNotFoundError:
            inj = pd.DataFrame(columns=['team', 'week', 'full_name', 'report_status', 'position'])
        self.inj = inj
        self.weeks = {(t, int(w)) for t, w in zip(inj.team, inj.week)}
        news = json.load(open(f'{D}/news.json'))
        ov = json.load(open(f'{D}/overrides.json'))
        self._out, self._back, self._stale = {}, {}, {}
        for team, (gid, wk) in next_games.items():
            out, back = {}, {}
            have = (team, wk) in self.weeks
            self._stale[team] = not have
            rep_wk = wk if have else (wk - 1 if (team, wk - 1) in self.weeks else None)
            # news watch for this team's next game (entries without a game id count for the next game)
            playing = {}
            for w in news.get('watch', []):
                if w.get('team') != team or (w.get('game') and w.get('game') != gid): continue
                k = watch_kind(w.get('status'))
                if k == 'playing': playing[norm(w['player'])] = f"news: {w.get('status')} ({w.get('src', '')})".strip()
                elif k == 'out': out.setdefault(norm(w['player']), f"news: {w.get('status')} ({w.get('src', '')})".strip())
            for r in news.get('injuries', []):
                if r.get('team') == team and str(r.get('status', '')).lower() in ('out', 'doubtful', 'ir'):
                    out.setdefault(norm(r['name']), f"news injuries: {r['status']}")
            for o in ov.get('players_out', []):
                if isinstance(o, dict) and o.get('team') == team:
                    out.setdefault(norm(o['name']), 'overrides players_out')
            if rep_wk is not None:
                rep = inj[(inj.team == team) & (inj.week == rep_wk) & inj.report_status.isin(['Out', 'Doubtful'])]
                for name, st in zip(rep.full_name, rep.report_status):
                    k = norm(name)
                    if not have and k in playing: continue   # out last week, playing now
                    out.setdefault(k, f"official Week {rep_wk} report: {st}" + ('' if have else ' (carried forward)'))
            if have:   # on this week's official report with no game status: practicing and playing
                rep = inj[(inj.team == team) & (inj.week == wk) & inj.report_status.isna()]
                for name in rep.full_name:
                    back.setdefault(norm(name), f'official Week {wk} report: no game status')
            for o in ov.get('returning', []):
                if isinstance(o, dict) and o.get('team') == team and wk <= int(o.get('through_week', 99)):
                    back[norm(o['name'])] = 'overrides returning'
            for k, why in playing.items():
                back.setdefault(k, why)
            for k in list(back):
                if k in out: back.pop(k)
            self._out[team], self._back[team] = out, back

    def out(self, team): return self._out.get(team, {})
    def back(self, team): return self._back.get(team, {})
    def stale(self, team): return self._stale.get(team, True)


def next_games_from_site(site):
    """{team: (game_id, week)} for each team's next unplayed game in site_data.json."""
    nxt = {}
    for g in sorted((g for g in site['games'] if g['hs'] is None), key=lambda g: (g['wk'], g.get('day') or '', g.get('time') or '')):
        for t in (g['a'], g['h']):
            nxt.setdefault(t, (g['id'], g['wk']))
    return nxt


def returning_regulars(H, team, AV, recent_weeks=2, min_games=2):
    """Regulars who missed the team's last `recent_weeks` games and are back per AV: names to add to a projection pool.
    A regular averaged 8+ carries, 4+ targets or 15+ pass attempts over his last 4 games for this team."""
    back = AV.back(team)
    if not back: return []
    tp = H[H.team == team]
    if tp.empty: return []
    last = sorted(tp.week.unique())[-recent_weeks:]
    recent_ids = set(tp[tp.week.isin(last)].player_id)
    latest_team = H.sort_values('week').groupby('player_id').team.last()
    out = []
    for pid, x in tp[~tp.player_id.isin(recent_ids)].groupby('player_id'):
        if latest_team.get(pid) != team: continue   # traded or released since
        x = x.sort_values('week').tail(4)
        if len(x) < min_games: continue
        name = x.player_display_name.iloc[-1]
        if norm(name) not in back: continue
        att = x['attempts'].mean() if 'attempts' in x.columns else 0
        if x.carries.mean() >= 8 or x.targets.mean() >= 4 or att >= 15:
            out.append(name)
    return out
