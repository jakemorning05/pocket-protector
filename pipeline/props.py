"""Forward test: model player projections vs. posted prop markets. Log picks before games, grade after.

usage: python3 props.py close     (refresh prices of logged props before kickoff: the last refresh is the close)
       python3 props.py fetch     (pull Kalshi prices for the coming week -> data/kalshi_props.json)
       python3 props.py log       (log picks for the lines in data/kalshi_props.json)
       python3 props.py saturday  (fetch, then log; never fails the update; --dry fetches without logging)
       python3 props.py grade     (fill in results from nflverse weekly player stats)
"""
import json, os, sys, math
import numpy as np, pandas as pd
from scipy.stats import norm
import players as P

D = os.path.join(os.path.dirname(__file__), '..', 'data')
LOG = f'{D}/prop_log.json'
STAT_COL = {'pass_yds': 'passing_yards', 'rush_yds': 'rushing_yards', 'rec_yds': 'receiving_yards'}

# Pricing rules from Nov 25, 2026 ("v2"), after the first 152 graded props went 74-78:
# - P(over) comes from how often similar projections actually cleared the line in 2024-25 (data/prop_hist.csv), not a
#   bell curve: yardage is skewed, and the bell curve made the model too confident, mostly on NO picks.
# - The model's probability is blended 50/50 with Kalshi's price: on those 152 props the market's price was better
#   calibrated than the model, and the blend roughly matched it.
# - A pick is logged only if the blended probability beats the price paid (YES at the ask, NO at 1 - bid) by 5 cents,
#   and at most 4 per game (the biggest edges), so one game script can't swing a whole week. The rest are logged as PASS.
BLEND, MIN_EDGE, MAX_PER_GAME, RULES = 0.5, 0.05, 4, 'v2'
_HIST = None


def p_emp(stat, proj, thr, band=0.15, min_n=150):
    """P(stat >= thr) from historical games whose projection was within +/-15% of this one (widened until 150+ games),
    each scaled to this projection."""
    global _HIST
    if _HIST is None:
        _HIST = pd.read_csv(f'{D}/prop_hist.csv')
    h = _HIST[_HIST.stat == stat]
    x = h[(h.proj >= proj * (1 - band)) & (h.proj <= proj * (1 + band))]
    while len(x) < min_n and band < 0.6:
        band += 0.05
        x = h[(h.proj >= proj * (1 - band)) & (h.proj <= proj * (1 + band))]
    adj = x.act * (proj / x.proj.clip(lower=1))
    return float(((adj >= thr - 0.5).sum() + 1) / (len(adj) + 2))

# Prices come from Kalshi's public API (pipeline/kalshi.py writes data/kalshi_props.json). Weeks 10-12 were typed in by hand
# from the same API; those entries keep their own "source" in prop_log.json.


def calibration():
    """From Weeks 4-9: actual = c + d*projection, and spread (sd) as a function of projection, per stat."""
    rows = []
    for wk in range(4, 10):
        H, lg, opp = P.build_context(wk)
        for p in P.W[P.W.week == wk].itertuples():
            hist = H[H.player_id == p.player_id]
            if len(hist) < 2: continue
            pr = P.project(p.player_id, p.team, p.opponent_team, H, lg, opp)
            if pr is None: continue
            if p.grp == 'QB' and hist.attempts.mean() >= 15 and p.attempts >= 10: rows.append(('pass_yds', pr['pass_yds'], p.passing_yards))
            if p.carries >= 1 or hist.carries.mean() >= 3: rows.append(('rush_yds', pr['rush_yds'], p.rushing_yards))
            if p.grp != 'QB' and hist.targets.mean() >= 2: rows.append(('rec_yds', pr['rec_yds'], p.receiving_yards))
    R = pd.DataFrame(rows, columns=['stat', 'proj', 'act'])
    cal = {}
    for st, g in R.groupby('stat'):
        d, c = np.polyfit(g.proj, g.act, 1)
        resid = g.act - (c + d * g.proj)
        g = g.assign(fit=c + d * g.proj, ares=resid.abs())
        s1, s0 = np.polyfit(g.fit, g.ares * math.sqrt(math.pi / 2), 1)  # mean abs residual -> sd
        cal[st] = {'c': float(c), 'd': float(d), 's0': float(s0), 's1': float(s1), 'n': int(len(g))}
    return cal


def prob_over(proj, thr, st, cal):
    k = cal[st]
    mu = k['c'] + k['d'] * proj
    sd = max(6.0, k['s0'] + k['s1'] * mu)
    return mu, sd, 1 - norm.cdf((thr - 0.5 - mu) / sd)


def log(props=None, source=None, now=None):
    """Log a pick (or PASS) for each new line. props: dicts with game, player, pid, stat, thr, price, bid, ask."""
    import datetime
    from zoneinfo import ZoneInfo
    if props is None:
        snap = json.load(open(f'{D}/kalshi_props.json'))
        if not snap.get('ok'): raise SystemExit(f"kalshi_props.json is from a failed fetch ({snap.get('error')}); nothing logged")
        props, source = snap['selected'], f"Kalshi API (auto), {snap['asof']}"
    now = now or datetime.datetime.now(ZoneInfo('America/New_York'))
    proj = {(p['game'], p['id']): p for p in json.load(open(f'{D}/players.json'))['players']}
    byname = {(p['game'], p['name']): p for p in proj.values()}
    entries = json.load(open(LOG)) if os.path.exists(LOG) else []
    have = {(e['game'], e['player'], e['stat'], e['thr']) for e in entries} | {(e['game'], e.get('pid'), e['stat']) for e in entries}
    started = set()
    try:
        g = pd.read_csv(f'{D}/games.csv')
        kick = pd.to_datetime(g.gameday + ' ' + g.gametime.fillna('13:00')).dt.tz_localize('America/New_York')
        started = set(g.game_id[(kick <= now) | g.home_score.notna()])
    except Exception:
        pass
    added = 0
    for pr in props:
        if pr['game'] in started: continue                     # never log a line after kickoff
        if (pr['game'], pr['player'], pr['stat'], pr['thr']) in have or (pr['game'], pr.get('pid'), pr['stat']) in have: continue
        p = proj.get((pr['game'], pr.get('pid'))) or byname.get((pr['game'], pr['player'])) or next(
            (v for (gm, n), v in byname.items() if gm == pr['game'] and n.startswith(pr['player'])), None)
        raw = p.get(pr['stat']) if p else None
        if raw is None: print('no projection for', pr); continue
        pov = p_emp(pr['stat'], raw, pr['thr'])
        bid, ask = pr.get('bid', pr['price']), pr.get('ask', pr['price'])   # buy YES at the ask; buy NO at 1 - bid
        mid = (bid + ask) / 2
        conf_yes = BLEND * pov + (1 - BLEND) * mid
        side = 'YES' if conf_yes - ask > bid - conf_yes else 'NO'
        edge = (conf_yes - ask) if side == 'YES' else (bid - conf_yes)
        keep = {k: pr[k] for k in ('game', 'player', 'stat', 'thr', 'price', 'bid', 'ask', 'ticker') if k in pr}
        entries.append({**keep, 'source': pr.get('source') or source, 'raw_proj': round(raw, 1), 'proj': round(raw, 1), 'sd': None,
                        'p_over': round(pov, 3), 'conf': round(conf_yes if side == 'YES' else 1 - conf_yes, 3), 'side': side, 'pick': side,
                        'edge': round(edge, 3), 'rules': RULES, 'actual': None, 'won': None, 'profit': None, 'pid': p['id']})
        added += 1
    # only real edges, at most MAX_PER_GAME per game
    new = [e for e in entries if e.get('rules') == RULES and e['actual'] is None and e['pick'] != 'PASS']
    for g in {e['game'] for e in new}:
        ranked = sorted([e for e in new if e['game'] == g], key=lambda e: -e['edge'])
        for i, e in enumerate(ranked):
            if e['edge'] < MIN_EDGE or i >= MAX_PER_GAME:
                e['pick'] = 'PASS'
    json.dump(entries, open(LOG, 'w'), indent=1)
    print(f'logged {added} new props')
    return entries, {}


def close(now=None):
    """Closing prices: on every run, refresh the Kalshi price of each logged prop whose game hasn't kicked off. The last
    refresh before kickoff stands as the close, and grade() turns it into closing-line value."""
    import datetime, kalshi
    from zoneinfo import ZoneInfo
    now = now or datetime.datetime.now(ZoneInfo('America/New_York'))
    entries = json.load(open(LOG))
    g = pd.read_csv(f'{D}/games.csv')
    kick = dict(zip(g.game_id, pd.to_datetime(g.gameday + ' ' + g.gametime.fillna('13:00')).dt.tz_localize('America/New_York')))
    todo = [e for e in entries if e.get('ticker') and e['actual'] is None and e['game'] in kick and kick[e['game']] > now]
    if not todo:
        print('closing prices: nothing before kickoff'); return entries
    ms = kalshi.markets_by_ticker([e['ticker'] for e in todo])
    n = 0
    for e in todo:
        m = ms.get(e['ticker'])
        if not m: continue
        bid, ask = kalshi.price(m, 'yes_bid'), kalshi.price(m, 'yes_ask')
        if bid is None or ask is None or ask <= bid: continue
        e['close_bid'], e['close_ask'], e['close'] = round(bid, 3), round(ask, 3), round((bid + ask) / 2, 3)
        e['close_at'] = now.strftime('%Y-%m-%d %H:%M')
        n += 1
    json.dump(entries, open(LOG, 'w'), indent=1)
    print(f'closing prices: {n} of {len(todo)} props before kickoff updated')
    return entries


def saturday(dry=False):
    """The Saturday run: fetch Kalshi prices and log them. Any failure is reported and skipped (the early leans stay up)."""
    import kalshi
    snap = kalshi.fetch()
    print('Kalshi:', 'ok' if snap['ok'] else 'FAILED ' + str(snap.get('error')), '| selected', len(snap['selected']),
          '| per series', {s: (v['events_this_week'], v['markets']) for s, v in snap['series'].items()}, '| skipped', snap['skipped'])
    if not snap['ok'] or dry or not snap['selected']:
        return []
    es, _ = log(snap['selected'], f"Kalshi API (auto), {snap['asof']}")
    return es


def grade(stats_csv=f'{D}/stats_player_week_2026.csv'):
    W = pd.read_csv(stats_csv, low_memory=False)
    entries = json.load(open(LOG))
    for e in entries:
        if e.get('close') is not None and e.get('clv') is None and e['pick'] != 'PASS':
            # closing-line value in cents: how far Kalshi's midpoint moved toward our side between logging and kickoff
            e['clv'] = round((e['close'] - e['price']) if e['pick'] == 'YES' else (e['price'] - e['close']), 3)
        if e['actual'] is not None: continue
        wk = int(e['game'].split('_')[1])
        r = W[(W.player_id == e['pid']) & (W.week == wk)]
        if r.empty: continue
        a = float(r[STAT_COL[e['stat']]].iloc[0])
        over = a >= e['thr']
        e['actual'] = a
        if e['pick'] == 'PASS':   # tracked, not bet
            continue
        e['won'] = (over and e['pick'] == 'YES') or (not over and e['pick'] == 'NO')
        cost = e.get('ask', e['price']) if e['pick'] == 'YES' else 1 - e.get('bid', e['price'])
        e['profit'] = round((1 - cost) if e['won'] else -cost, 3)
    json.dump(entries, open(LOG, 'w'), indent=1)
    return entries


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'log'
    if cmd == 'grade':
        es = grade()
    elif cmd == 'close':
        try:
            close()
        except Exception as ex:   # never break the site update over props
            print('closing prices failed:', type(ex).__name__, ex)
        sys.exit(0)
    elif cmd == 'fetch':
        import kalshi
        s = kalshi.fetch()
        print('ok' if s['ok'] else 'FAILED ' + str(s.get('error')), '| selected', len(s['selected']), '| skipped', s['skipped'])
        sys.exit(0)
    elif cmd == 'saturday':
        try:
            saturday(dry='--dry' in sys.argv)
        except Exception as ex:   # never break the site update over props
            print('props saturday step failed:', type(ex).__name__, ex)
        sys.exit(0)
    else:
        es, cal = log()
    for e in es[-60:]:
        print(f"{e['player']:18s} {e['stat']:8s} {e['thr']:>4}+  market {e['price']:.0%}  proj {e['proj']:6.1f}  P(over) {e['p_over']:.0%}  "
              f"pick {e['pick']:4s} conf {e.get('conf') or 0:.0%} edge {e['edge']:+.0%}  result {e['actual']}")
