"""Edge Finder: joins the prices in data/edge_raw.json (edge_sources.py) with the model, nflverse game logs and context, and
writes data/edges.json (the page) and data/edge_log.json (every flagged edge, its closing price and its result).

Every number is a hypothesis, not a tip: the model has not beaten point spreads, and Kalshi's price scored as well as the
site's blends. That is why every flagged edge is logged once, given a closing price and graded after the game.
    python3 edges.py            # compute, log, grade, write
    PP_EDGES_DRY=1 python3 edges.py   # compute and print a summary; the Action doesn't commit in this mode
"""
import datetime, json, os, sys
import pandas as pd
import edge_lib as E
import availability as A
from edge_sources import now_et, stamp, D, RAW, ET

OUT, LOG = f'{D}/edges.json', f'{D}/edge_log.json'
STAT_COL = {'rec_yds': 'receiving_yards', 'rush_yds': 'rushing_yards', 'pass_yds': 'passing_yards', 'pass_tds': 'passing_tds', 'receptions': 'receptions'}
PROJ_KEY = {'rec_yds': 'rec_yds', 'rush_yds': 'rush_yds', 'pass_yds': 'pass_yds', 'pass_tds': 'pass_td', 'receptions': 'rec'}
STAT_NAME = {'rec_yds': 'rec yds', 'rush_yds': 'rush yds', 'pass_yds': 'pass yds', 'pass_tds': 'pass TDs', 'receptions': 'receptions'}


def config():
    try:
        c = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site_config.json'))).get('edge_config', {})
    except Exception:
        c = {}
    return dict(E.DEFAULTS, **{k: v for k, v in c.items() if not k.startswith('_')})


def read_csv(name):
    for p in (f'{D}/{name}', f'{D}/{name}.gz'):
        if os.path.exists(p): return pd.read_csv(p, low_memory=False)
    return None


def load(name, default):
    try: return json.load(open(f'{D}/{name}'))
    except (FileNotFoundError, ValueError): return default


def r(x, n=4):
    return None if x is None else round(float(x), n)


# ---------- context tables from the nflverse game logs ----------
def defense_table(W):
    """Yards (and pass TDs) allowed per game to each position, by defense: {(def_team, key): (per_g, rank, lg_avg)}; rank 1 = allows the most."""
    W = W[W.season_type == 'REG'] if 'season_type' in W.columns else W
    out = {}
    spec = {'rec_WR': ('WR', 'receiving_yards'), 'rec_TE': ('TE', 'receiving_yards'), 'rec_RB': ('RB', 'receiving_yards'),
            'rush_RB': ('RB', 'rushing_yards'), 'pass_QB': ('QB', 'passing_yards'), 'ptd_QB': ('QB', 'passing_tds'), 'recs_WR': ('WR', 'receptions'),
            'recs_TE': ('TE', 'receptions'), 'recs_RB': ('RB', 'receptions')}
    for key, (pos, col) in spec.items():
        x = W[W.position == pos].groupby(['opponent_team', 'game_id'])[col].sum().groupby('opponent_team').mean()
        if x.empty: continue
        rank = x.rank(ascending=False, method='min')
        lg = float(x.mean())
        for t, v in x.items(): out[(t, key)] = (round(float(v), 1), int(rank[t]), round(lg, 1))
    return out


def ctx_key(pos, stat):
    if stat == 'pass_yds': return 'pass_QB'
    if stat == 'pass_tds': return 'ptd_QB'
    if stat == 'rush_yds': return 'rush_RB'
    if stat == 'rec_yds' and pos in ('WR', 'TE', 'RB'): return 'rec_' + pos
    if stat == 'receptions' and pos in ('WR', 'TE', 'RB'): return 'recs_' + pos
    return None


# ---------- games ----------
OUTISH = __import__('re').compile(r"\bout\b|doubtful|\bIR\b|injured reserve|indefinite|season[- ]ending|will not play|won.t play|ruled out|questionable", __import__('re').I)


def qb_news(team, qb, news):
    """What news.json says about the quarterback the model expects to start, or None.

    The game model takes its starters from overrides.json qb_starters (changes go through the qb_watch pull requests), so a
    QB the news already has out can still be in the model for a day. Returns {'status', 'text', 'src'}."""
    if not qb: return None
    k = E.norm(qb)
    last = k.split()[-1] if k else ''
    item = next((i for i in news.get('items', []) if i.get('team') == team and last and last in E.norm(i.get('text', ''))), None)
    w = next((w for w in news.get('watch', []) if w.get('team') == team and E.norm(w.get('player')) == k), None)
    if any(E.norm(n) == k for n in news.get('outs', [])):
        src = item or w or {}
        return {'status': 'out', 'text': (item or {}).get('text') or (w or {}).get('note') or 'Listed out in the news feed', 'src': src.get('src', '')}
    if w and OUTISH.search(f"{w.get('status', '')} {w.get('note', '')}"):
        st = 'questionable' if 'questionable' in f"{w.get('status', '')}".lower() else 'out'
        return {'status': st, 'text': w.get('note') or w.get('status'), 'src': w.get('src', '')}
    return None


def game_edges(raw, games, site, cfg, news=None):
    S = raw['sources']
    K = (S.get('kalshi') or {}).get('data', {}).get('games', {})
    PM = (S.get('polymarket') or {}).get('data', {}).get('games', {}) if cfg.get('polymarket', True) else {}
    ES = (S.get('espn_dk') or {}).get('data', {}).get('games', {})
    OA = (S.get('odds_api') or {}).get('data', {}).get('games', {})
    model = {g['id']: g for g in site['games']}
    nfl = read_csv('games.csv')
    nfl = {} if nfl is None else {x.game_id: x for x in nfl.itertuples()}
    out = []
    for g in games:
        gid, a, h = g['game_id'], g['away'], g['home']
        m = model.get(gid)
        row = {'game_id': gid, 'away': a, 'home': h, 'kickoff_et': g['kickoff_et'], 'p_away': {}}
        if m and m.get('p') is not None:
            row['model'] = {'p_away': r(1 - m['p']), 'p_home': r(m['p']), 'margin_home': m.get('m'), 'total': m.get('tot'),
                            'qb_away': m.get('qa'), 'qb_home': m.get('qh'),
                            # the site went with the betting line here (export.py: coin flip or backup QB)
                            **({'vegas': m['vegas'], 'p_home_raw': m.get('p_raw')} if m.get('vegas') else {})}
            row['p_away']['model'] = 1 - m['p']
            for team, qb in ((a, m.get('qa')), (h, m.get('qh'))):
                hit = qb_news(team, qb, news or {})
                if hit:   # the model may be pricing a quarterback who won't play
                    row.setdefault('warnings', []).append({'k': 'model_qb', 'team': team, 'qb': qb, **hit})
                    if hit['status'] == 'out': row['model_stale'] = True
        k = K.get(gid) or {}
        if a in k and h in k:
            ka, kh = k[a], k[h]
            row['kalshi'] = {'p_away_mid': r(E.pair_mid(ka[0], ka[1], kh[0], kh[1])), 'away_bid': ka[0], 'away_ask': ka[1], 'home_bid': kh[0], 'home_ask': kh[1],
                             'volume': [ka[3], kh[3]], 'tickers': [ka[4], kh[4]]}
            row['p_away']['kalshi'] = E.pair_mid(ka[0], ka[1], kh[0], kh[1])
        pm = PM.get(gid)
        if pm:
            first_is_away = pm['outcomes'][0] == a
            mid0 = E.mid(pm['best_bid'], pm['best_ask']) if pm.get('best_bid') is not None and pm.get('best_ask') is not None else pm['prices'][0]
            pa = mid0 if first_is_away else 1 - mid0
            row['polymarket'] = {'p_away_mid': r(pa), 'away_bid': pm.get('best_bid') if first_is_away else r(1 - (pm.get('best_ask') or 0)),
                                 'away_ask': pm.get('best_ask') if first_is_away else r(1 - (pm.get('best_bid') or 0)), 'slug': pm.get('slug'),
                                 'updated': pm.get('updated'), 'restricted': pm.get('restricted')}
            row['p_away']['polymarket'] = pa
        books = []
        es = ES.get(gid)
        if es and es.get('ml_away') is not None and es.get('ml_home') is not None:
            books.append(book_row('draftkings', 'DraftKings (via ESPN)', es, S['espn_dk'].get('fetched_et')))
        for b in OA.get(gid) or []:
            if b.get('ml_away') is not None and b.get('ml_home') is not None:
                books.append(book_row(b['book'], b.get('title') or b['book'], b, S['odds_api'].get('fetched_et')))
        if books:
            row['books'] = books
            row['consensus_book_p_away'] = r(E.median([b['p_away_novig'] for b in books]))
            row['p_away']['books'] = row['consensus_book_p_away']
        x = nfl.get(gid)
        if x is not None and pd.notna(getattr(x, 'away_moneyline', None)) and pd.notna(getattr(x, 'home_moneyline', None)):
            pa, ph, ov = E.devig(x.away_moneyline, x.home_moneyline)
            row['nflverse'] = {'ml_away': int(x.away_moneyline), 'ml_home': int(x.home_moneyline), 'p_away_novig': r(pa), 'spread_line': x.spread_line, 'total_line': x.total_line}
        row['gaps'] = E.game_gaps(row['p_away'], cfg['game_gap_pts'])
        if (row.get('model') or {}).get('vegas'):
            # the model went with the betting line here, so it has no view of its own: a model-vs-market gap is
            # just the schedule's line against today's price, not an edge
            for z in row['gaps']:
                if z['kind'] == 'model': z['flag'] = False
        row['flag'] = any(z['flag'] for z in row['gaps'])
        flagged_model = [z for z in row['gaps'] if z['flag'] and z['kind'] == 'model']
        if flagged_model and 'model' in row['p_away']:
            biggest = max(flagged_model, key=lambda z: abs(z['pts']))
            side = E.lean(row['p_away']['model'], row['p_away'][biggest['b']])
            team = a if side == 'away' else h
            pm_side = row['p_away']['model'] if side == 'away' else 1 - row['p_away']['model']
            row['lean_side'], row['lean_vs'] = team, biggest['b']
            if 'kalshi' in row:
                ask = row['kalshi']['away_ask' if side == 'away' else 'home_ask']
                row['lean_edge_pts'], row['lean_vs'] = round(E.gap_pts(pm_side, ask), 2), 'kalshi_ask'
                row['lean_price'] = ask
            elif books:
                fair = row['consensus_book_p_away'] if side == 'away' else 1 - row['consensus_book_p_away']
                row['lean_edge_pts'], row['lean_vs'], row['lean_price'] = round(E.gap_pts(pm_side, fair), 2), 'books_novig', r(fair)
            # a model-vs-market gap this big usually means the model is missing news (an injury, a QB change), not that it
            # found something: show it as "check the news", don't post or log it as a lean
            if abs(biggest['pts']) >= cfg['check_news_pts']:
                row['check_news'] = True
        row['p_away'] = {k: r(v) for k, v in row['p_away'].items()}
        out.append(row)
    return out


def book_row(key, title, b, fetched):
    pa, ph, ov = E.devig(b['ml_away'], b['ml_home'])
    row = {'book': key, 'title': title, 'ml_away': b['ml_away'], 'ml_home': b['ml_home'], 'raw': [r(E.implied(b['ml_away']), 5), r(E.implied(b['ml_home']), 5)],
           'overround': r(ov, 5), 'p_away_novig': r(pa, 5), 'p_home_novig': r(ph, 5), 'fetched_et': fetched}
    if b.get('spread_away') is not None:
        row['spread_away'] = b['spread_away']
        if b.get('spread_away_odds') is not None and b.get('spread_home_odds') is not None:
            row['p_away_cover_novig'] = r(E.devig(b['spread_away_odds'], b['spread_home_odds'])[0], 5)
            row['spread_odds'] = [b['spread_away_odds'], b['spread_home_odds']]
    if b.get('total') is not None:
        row['total'] = b['total']
        if b.get('over_odds') is not None and b.get('under_odds') is not None:
            row['p_over_novig'] = r(E.devig(b['over_odds'], b['under_odds'])[0], 5)
            row['total_odds'] = [b['over_odds'], b['under_odds']]
    return row


# ---------- props ----------
def prop_edges(raw, games, cfg, W, skipped):
    S = raw['sources']
    KP = (S.get('kalshi') or {}).get('data', {}).get('props', {})
    k_time = (S.get('kalshi') or {}).get('fetched_et')
    EL = (S.get('espn_dk') or {}).get('data', {}).get('lines', {})
    e_time = (S.get('espn_dk') or {}).get('fetched_et')
    ES = (S.get('espn_dk') or {}).get('data', {}).get('games', {})
    if W is None or not KP: return []
    W = W[W.season_type == 'REG'] if 'season_type' in W.columns else W
    W = W.sort_values('week')
    latest = W.groupby('player_id').agg(name=('player_display_name', 'last'), team=('team', 'last'), pos=('position', 'last')).reset_index()
    cands = [{'gsis': x.player_id, 'name': x.name, 'team': x.team, 'pos': x.pos} for x in latest.itertuples()]
    pos_of = {c['gsis']: c['pos'] for c in cands}
    roster = read_csv('roster_2026.csv')
    espn2g = {} if roster is None or 'espn_id' not in roster.columns else {str(int(e)): g for e, g in zip(roster.espn_id, roster.gsis_id) if pd.notna(e)}
    proj = {}
    for p in load('players.json', {}).get('players', []):
        proj[(p['game'], p['id'])] = p
    try:
        import props as PR
        p_emp = PR.p_emp
    except Exception:
        p_emp = None
    DEF = defense_table(W)
    team_tg = W.groupby(['team', 'game_id']).targets.sum()
    snaps = read_csv('snap_counts_2026.csv')
    if snaps is not None:
        snaps['key'] = snaps.player.map(E.norm); snaps['team'] = snaps.team.replace(A.FIX)
    AV = A.Availability({t: (g['game_id'], int(g['game_id'].split('_')[1])) for g in games for t in (g['away'], g['home'])})
    out = []
    for g in games:
        gid = g['game_id']
        dk = {}
        for aid, stat, line, op in EL.get(gid) or []:
            gs = espn2g.get(str(aid))
            if gs: dk[(gs, stat)] = (line, op)
        env = ES.get(gid) or {}
        for stat, rows in (KP.get(gid) or {}).items():
            by = {}
            for tk, label, team, thr, bid, ask, vol, last in rows:
                by.setdefault((label, team), []).append({'ticker': tk, 'thr': int(thr), 'bid': bid, 'ask': ask, 'vol': vol, 'last': last})
            for (label, team), rungs in by.items():
                gs = E.resolve_player(label, team, cands) if team else None
                if gs is None:
                    skipped.append(f'{gid} {stat} {label} ({team or "?"}): no single match in the nflverse logs')
                    continue
                x = W[W.player_id == gs]
                col = STAT_COL[stat]
                log = [{'wk': int(z.week), 'opp': z.opponent_team, 'ha': 'H' if str(z.game_id).endswith('_' + z.team) else 'A', 'team': z.team,
                        'val': float(z[col]) if pd.notna(z[col]) else 0.0} for _, z in x.iterrows()]
                if not log:
                    skipped.append(f'{gid} {stat} {label}: no games played'); continue
                line = dk.get((gs, stat))
                if line:   # the rung equal to (or nearest) this week's DraftKings line
                    head = min(rungs, key=lambda q: (abs((q['thr'] - 0.5) - line[0]), abs(E.mid(q['bid'], q['ask']) - 0.5)))
                else:
                    head = min(rungs, key=lambda q: abs(E.mid(q['bid'], q['ask']) - 0.5))
                pos = pos_of.get(gs)
                ctx = context(gs, pos, stat, team, g, log, x, DEF, team_tg, snaps, AV, env)
                pj = proj.get((gid, gs))
                pr = pj.get(PROJ_KEY[stat]) if pj else None
                evals = [evaluate(q, log, cfg, ctx, pr, stat, p_emp) for q in rungs]
                h = evals[rungs.index(head)]
                if h is None: continue
                win = h['window']
                line_sources = []
                if line:
                    line_sources.append({'src': 'draftkings', 'line': line[0], 'open': line[1], 'price_over': None, 'price_under': None, 'fetched_et': e_time,
                                         'via': 'ESPN core API (lines only, no prices)'})
                line_sources.append({'src': 'kalshi', 'line': head['thr'] - 0.5, 'rung': f"{head['thr']}+", 'fetched_et': k_time})
                warnings = []
                if win['n'] < cfg['min_n_warn']: warnings.append('small_sample')
                if win['team_changed']: warnings.append('team_changed')
                if h['thin']: warnings.append('thin_market')
                if pr is None: warnings.append('no_model')
                if ctx.get('status') == 'out': warnings.append('listed_out')
                pid = f"{gid}:{gs}:{stat}:{h['side']}:{head['thr']}"
                out.append({'id': pid, 'game_id': gid, 'player': label, 'gsis': gs, 'team': team, 'opp': g['home'] if team == g['away'] else g['away'],
                            'pos': pos, 'stat': stat, 'side': h['side'], 'threshold': head['thr'], 'line_sources': line_sources,
                            'dk_hits': dk_hits(line, log, cfg) if line else None,
                            'market': {'src': 'kalshi', 'ticker': head['ticker'], 'bid': head['bid'], 'ask': head['ask'], 'mid': r(E.mid(head['bid'], head['ask'])),
                                       'volume': head['vol'], 'spread': r(head['ask'] - head['bid'])},
                            'window': win, 'log': log, 'hit_rate': r(win['over'] / win['n']) if win['n'] else None,
                            'hit_rate_side': r(h['e']['hit_rate_side']), 'p_adj_side': r(h['e']['p_adj_side']), 'wilson80_side': [r(v) for v in h['e']['wilson80_side']],
                            'edge_raw_pts': r(h['e']['edge_raw_pts'], 1), 'edge_adj_pts': r(h['e']['edge_adj_pts'], 1), 'edge_vs_price_pts': r(h['e']['edge_vs_price_pts'], 1),
                            'model': h['model'], 'context': ctx, 'tier': h['tier'], 'tier_notes': h['notes'], 'warnings': warnings,
                            'hidden': win['n'] < cfg['min_n_hide'],
                            'alternates': [{'threshold': q['thr'], 'bid': q['bid'], 'ask': q['ask'], 'volume': q['vol'], 'side': ev['side'], 'hits': ev['window']['hits'], 'hits_side': ev['window']['hits_side'],
                                            'n': ev['window']['n'], 'edge_adj_pts': r(ev['e']['edge_adj_pts'], 1), 'tier': ev['tier']}
                                           for q, ev in sorted(zip(rungs, evals), key=lambda z: abs(z[0]['thr'] - head['thr']))
                                           if q is not head and ev is not None][:6]})   # the six rungs nearest the headline one
    return out


def dk_hits(line, log, cfg):
    om, um, push = E.line_rule(line[0])
    vals = [z['val'] for z in log][-cfg['last_n']:]
    o, u, n, p = E.count_hits(vals, om, um, push)
    return {'line': line[0], 'over': o, 'under': u, 'n': n, 'pushes': p}


def evaluate(q, log, cfg, ctx, proj, stat, p_emp):
    """Both sides of one rung over the default window; the better side is kept."""
    w = log[-cfg['last_n']:]
    o, u, n, _ = E.count_hits([z['val'] for z in w], *E.kalshi_rule(q['thr']))
    if n == 0: return None
    team_changed = len({z['team'] for z in w}) > 1
    mid_ = E.mid(q['bid'], q['ask'])
    model = {'proj': r(proj, 2) if proj is not None else None, 'p_emp': None, 'p_blend': None}
    if proj is not None and p_emp is not None and stat in ('rec_yds', 'rush_yds', 'pass_yds'):
        try:
            pe = p_emp(stat, float(proj), q['thr'])
            model['p_emp'], model['p_blend'] = r(pe), r(0.5 * pe + 0.5 * mid_)
        except Exception:
            pass
    best = None
    for side, hits in (('Over', o), ('Under', u)):
        e = E.prop_edge(hits, n, side, q['bid'], q['ask'], cfg['shrink_k'], cfg['wilson_z'])
        if best is None or e['edge_adj_pts'] > best[1]['edge_adj_pts']: best = (side, e)
    side, e = best
    thin = E.is_thin(q['bid'], q['ask'], q['vol'], cfg)
    small = n < cfg['min_n_warn'] or team_changed
    conflict = E.context_conflict(side, ctx.get('flags', []))
    disagree = E.model_disagrees(side, model['p_blend'], mid_, cfg)
    t, notes = E.tier(e['edge_adj_pts'], thin, small, bool(conflict), disagree, cfg)
    if conflict: notes = [x + (' (' + ', '.join(conflict) + ')' if x.endswith('context conflicts') else '') for x in notes]
    return {'side': side, 'e': e, 'tier': t, 'notes': notes, 'thin': thin, 'model': model,
            'window': {'n': n, 'hits': o, 'hits_side': o if side == 'Over' else u, 'over': o, 'under': u, 'team_changed': team_changed,
                       'weeks': [z['wk'] for z in w]}}


def context(gs, pos, stat, team, g, log, x, DEF, team_tg, snaps, AV, env):
    opp = g['home'] if team == g['away'] else g['away']
    home = team == g['home']
    flags, c = [], {'venue': 'home' if home else 'away'}
    key = ctx_key(pos, stat)
    d = DEF.get((opp, key)) if key else None
    if d:
        c['opp_per_g'], c['opp_rank'], c['lg_per_g'] = d
        c['opp_key'] = key
        if d[1] <= 8: flags.append('opp_favors_over')
        elif d[1] >= 25: flags.append('opp_favors_under')
    w = log[-8:]
    hv, av = [z['val'] for z in w if z['ha'] == 'H'], [z['val'] for z in w if z['ha'] == 'A']
    if hv and av:
        mh, ma = sum(hv) / len(hv), sum(av) / len(av)
        c['ha_split'] = {'home': round(mh, 1), 'away': round(ma, 1), 'n_home': len(hv), 'n_away': len(av)}
        if len(hv) >= 3 and len(av) >= 3 and max(mh, ma) > 0 and abs(mh - ma) / max(mh, ma) > 0.25:
            this, other = (mh, ma) if home else (ma, mh)
            flags.append('split_favors_over' if this > other else 'split_favors_under')
    if pos in ('WR', 'TE', 'RB'):
        rows = x.sort_values('week').tail(6)
        ts = [round(float(z.targets) / float(team_tg.get((z.team, z.game_id), 0) or 1), 3) for z in rows.itertuples()]
        c['target_share'] = ts
        if len(ts) == 6:
            dlt = sum(ts[3:]) / 3 - sum(ts[:3]) / 3
            if dlt >= 0.05: flags.append('rising_usage')
            elif dlt <= -0.05: flags.append('falling_usage')
    if snaps is not None:
        nm = E.norm(x.player_display_name.iloc[-1])
        s = snaps[(snaps.key == nm) & (snaps.team == team)].sort_values('week').tail(6)
        if len(s): c['snap_pct'] = [round(float(v), 2) for v in s.offense_pct]
    outs = AV.out(team)
    nm = E.norm(x.player_display_name.iloc[-1])
    if nm in outs: c['status'] = 'out'; c['status_why'] = outs[nm]
    elif nm in AV.back(team): c['status'] = 'playing'
    c['teammates_out'] = [k.title() for k in list(outs)[:5] if k != nm]
    c['report'] = 'last week’s injury report (this week’s isn’t out yet)' if AV.stale(team) else 'this week’s injury report'
    if env:
        c['game_total'], c['spread_team'] = env.get('total'), (env.get('spread_away') if team == g['away'] else (-env['spread_away'] if env.get('spread_away') is not None else None))
    c['flags'] = flags
    return c


# ---------- log, close, grade ----------
def bet_key(e):
    """What counts as one bet in the track record: one lean per game, and one prop per game + player + stat + side. As lines
    move a prop can headline a different Kalshi rung (Henry 30+, then 25+, then 20+); the same bet at another rung isn't a
    second bet and would count one result several times."""
    if e['type'] == 'game': return f"{e['game_id']}:game"
    return f"{e['game_id']}:{e['gsis']}:{e['stat']}:{e['side']}"


def mark_dups(log):
    """Entries are kept in the order they were flagged; any later entry for the same bet gets dup_of = the first one's id and is
    left out of the record. Returns how many entries are marked."""
    first = {}
    for e in log:
        k = bet_key(e)
        if k in first and first[k] != e['id']: e['dup_of'] = first[k]
        else:
            first[k] = e['id']; e.pop('dup_of', None)
    return sum(1 for e in log if e.get('dup_of'))


def update_log(games_out, props_out, now, cfg):
    log = load('edge_log.json', [])
    mark_dups(log)
    have = {e['id'] for e in log}
    bets = {bet_key(e) for e in log}
    new = 0
    for g in games_out:
        if g.get('lean_side') and g.get('lean_edge_pts') is not None and not g.get('model_stale') and not g.get('check_news'):   # a lean built on the wrong QB, or a gap too big to trust, isn't logged
            gid = f"{g['game_id']}:game:{g['lean_side']}"
            if gid not in have and f"{g['game_id']}:game" not in bets:
                log.append({'id': gid, 'type': 'game', 'game_id': g['game_id'], 'flagged_et': stamp(now), 'side': g['lean_side'], 'vs': g['lean_vs'],
                            'price': g.get('lean_price'), 'model_p': r(g['p_away']['model'] if g['lean_side'] == g['away'] else 1 - g['p_away']['model']),
                            'edge_pts': g['lean_edge_pts'], 'gaps': {f"{z['a']}-{z['b']}": z['pts'] for z in g['gaps']}, 'close': None, 'clv': None, 'result': None})
                have.add(gid); bets.add(f"{g['game_id']}:game"); new += 1
    for p in props_out:
        k = f"{p['game_id']}:{p['gsis']}:{p['stat']}:{p['side']}"
        if p['tier'] in ('A', 'B') and not p['hidden'] and p['id'] not in have and k not in bets:
            paid = p['market']['ask'] if p['side'] == 'Over' else round(1 - p['market']['bid'], 4)
            log.append({'id': p['id'], 'type': 'prop', 'game_id': p['game_id'], 'flagged_et': stamp(now), 'player': p['player'], 'gsis': p['gsis'],
                        'stat': p['stat'], 'side': p['side'], 'threshold': p['threshold'], 'price': paid, 'mid': p['market']['mid'], 'tier': p['tier'],
                        'edge_pts': p['edge_adj_pts'], 'hits_side': p['window']['hits_side'], 'n': p['window']['n'],
                        'line': p['line_sources'][0]['line'], 'line_src': p['line_sources'][0]['src'], 'close': None, 'clv': None, 'result': None})
            have.add(p['id']); bets.add(k); new += 1
    # closing price: refresh every open entry whose game hasn't kicked off from this run's prices
    cur_g = {f"{g['game_id']}:game:{g['lean_side']}": g for g in games_out if g.get('lean_side')}
    cur_g_any = {g['game_id']: g for g in games_out}
    cur_p = {p['id']: p for p in props_out}
    for e in log:
        if e.get('result') is not None: continue
        if e['type'] == 'prop' and e['id'] in cur_p:
            p = cur_p[e['id']]
            e['close'] = p['market']['ask'] if e['side'] == 'Over' else round(1 - p['market']['bid'], 4)
            e['close_et'] = stamp(now)
        elif e['type'] == 'game' and e['game_id'] in cur_g_any:
            g = cur_g_any[e['game_id']]
            if 'kalshi' in g:
                e['close'] = g['kalshi']['away_ask' if e['side'] == g['away'] else 'home_ask']; e['close_et'] = stamp(now)
        if e.get('close') is not None and e.get('price') is not None:
            e['clv'] = round(100 * (e['close'] - e['price']), 1)   # points; positive = the price moved toward this side after it was flagged
    return log, new


def grade(log, W):
    site = load('site_data.json', {'games': []})
    fin = {g['id']: g for g in site['games'] if g.get('hs') is not None}
    n = 0
    have_wk = set() if W is None else set(int(w) for w in W.week.unique())
    for e in log:
        # a prop voided for "no stats row" is checked again: the weekly stats can land a day or two after the game
        recheck = e['type'] == 'prop' and e.get('result') == 'void' and e.get('actual') is None
        if (e.get('result') is not None and not recheck) or e['game_id'] not in fin: continue
        g = fin[e['game_id']]
        if e['type'] == 'game':
            if g['hs'] == g['as']: e['result'] = 'push'
            else: e['result'] = 'win' if (g['h'] if g['hs'] > g['as'] else g['a']) == e['side'] else 'loss'
            e['final'] = f"{g['a']} {g['as']}, {g['h']} {g['hs']}"
        else:
            wk = int(e['game_id'].split('_')[1])
            if wk not in have_wk:
                continue   # that week's stats aren't published yet (nflverse posts them a day or two after the games)
            x = W[(W.player_id == e['gsis']) & (W.week == wk)]
            if x.empty:
                if recheck: continue   # still no row: stays void
                e['result'] = 'void'   # no stats row: did not play (Kalshi settles these its own way)
            else:
                v = float(x[STAT_COL[e['stat']]].iloc[0])
                over = v >= e['threshold']
                e['actual'] = v
                e['result'] = 'win' if over == (e['side'] == 'Over') else 'loss'
        e['graded_et'] = stamp(); n += 1
    return n


def track(log, fee_rate=0.07):
    log = [e for e in log if not e.get('dup_of')]   # each bet once (see bet_key)
    done = [e for e in log if e.get('result') in ('win', 'loss')]
    def summ(es):
        w = sum(e['result'] == 'win' for e in es)
        clv = [e['clv'] for e in es if e.get('clv') is not None]
        # return if you'd bought one contract of every pick at the flagged price: a win pays $1. After fees subtracts
        # Kalshi's taker fee on each buy (no fee is charged when a contract settles)
        px = [e for e in es if e.get('price')]
        stake = sum(e['price'] for e in px)
        pnl = sum((1 - e['price']) if e['result'] == 'win' else -e['price'] for e in px)
        fees = sum(E.kalshi_fee(e['price'], fee_rate) for e in px)
        return {'n': len(es), 'wins': w, 'losses': len(es) - w, 'hit_pct': round(100 * w / len(es), 1) if es else None,
                'avg_edge_pts': round(sum(e['edge_pts'] or 0 for e in es) / len(es), 1) if es else None,
                'avg_clv_pts': round(sum(clv) / len(clv), 1) if clv else None,
                'roi_pct': round(100 * pnl / stake, 1) if stake else None,
                'roi_after_fees_pct': round(100 * (pnl - fees) / (stake + fees), 1) if stake else None}
    return {'all': summ(done), 'game': summ([e for e in done if e['type'] == 'game']), 'prop': summ([e for e in done if e['type'] == 'prop']),
            'A': summ([e for e in done if e.get('tier') == 'A']), 'B': summ([e for e in done if e.get('tier') == 'B']),
            'open': sum(1 for e in log if e.get('result') is None), 'void': sum(1 for e in log if e.get('result') == 'void'),
            'too_few': len(done) < 30, 'entries': log[-200:]}


# ---------- run ----------
def run(dry=False):
    cfg = config()
    now = now_et()
    raw = load('edge_raw.json', None)
    prev = load('edges.json', None)
    if raw is None:
        print('edges: no data/edge_raw.json yet; run edge_sources.py first'); return None
    site = load('site_data.json', {'games': []})
    games = [g for g in raw.get('games', []) if datetime.datetime.fromisoformat(g['kickoff_et']) > now]
    W = read_csv('stats_player_week_2026.csv')
    skipped = []
    games_out = game_edges(raw, games, site, cfg, load('news.json', {}))
    props_out = prop_edges(raw, games, cfg, W, skipped)
    props_out.sort(key=lambda p: -(p['edge_adj_pts'] or -99))
    # validation: never publish nonsense, and never publish after losing most Kalshi matches
    ids = [p['id'] for p in props_out]
    assert len(ids) == len(set(ids)), 'duplicate prop ids'
    for p in props_out:
        assert 0 <= p['market']['mid'] <= 1 and p['window']['hits'] <= p['window']['n'], p['id']
    for g in games_out:
        assert all(v is None or 0 <= v <= 1 for v in g['p_away'].values()), g['game_id']
    srcs = {k: {kk: v.get(kk) for kk in ('ok', 'fetched_et', 'stale', 'reason', 'note', 'n', 'credits_remaining', 'last_ok_et') if v.get(kk) is not None or kk in ('ok', 'fetched_et')}
            for k, v in raw['sources'].items()}
    srcs.setdefault('odds_api', {'ok': False, 'fetched_et': None, 'reason': 'no ODDS_API_KEY'})
    if srcs.get('polymarket'): srcs['polymarket']['note'] = 'reference only'
    srcs['model'] = {'ok': True, 'built_et': site.get('updated_et') or site.get('updated') or None, 'fetched_et': None}
    kal_now = sum(1 for g in games_out if 'kalshi' in g)
    if prev and prev.get('week') == raw.get('week'):
        kal_before = sum(1 for g in prev.get('games', []) if 'kalshi' in g and datetime.datetime.fromisoformat(g['kickoff_et']) > now)
        if kal_before and kal_now < (1 - cfg['max_lost_kalshi_share']) * kal_before:
            print(f'edges: Kalshi matched {kal_now} games, down from {kal_before}; keeping the previous edges.json')
            return prev
    log, new = update_log(games_out, props_out, now, cfg)
    graded = grade(log, W)
    out = {'schema': 1, 'season': 2026, 'week': raw.get('week'), 'generated_et': stamp(now), 'prices_et': raw.get('generated_et'),
           'config': {k: cfg[k] for k in ('game_gap_pts', 'last_n', 'shrink_k', 'min_n_warn', 'min_n_hide', 'prop_edge_B', 'prop_edge_A', 'thin_spread',
                                          'thin_volume', 'model_disagree_pts', 'polymarket', 'wilson_z', 'check_news_pts', 'kalshi_fee_rate')},
           'sources': srcs, 'stale': any(v.get('stale') for v in raw['sources'].values()), 'games': games_out, 'props': props_out,
           'skipped': skipped[:40], 'track': track(log, cfg['kalshi_fee_rate'])}
    size = len(json.dumps(out, separators=(',', ':')))
    if not dry:
        json.dump(log, open(LOG, 'w'), indent=1)
        json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    out['_bytes'] = size
    out['_log_new'], out['_graded'] = new, graded
    return out


def report(out):
    if not out: return
    s = out['sources']
    print(f"edges: week {out['week']} · {len(out['games'])} games ({sum(g['flag'] for g in out['games'])} flagged) · {len(out['props'])} props "
          f"({sum(p['tier'] == 'A' for p in out['props'])} A, {sum(p['tier'] == 'B' for p in out['props'])} B, {sum(p['tier'] == 'Watch' for p in out['props'])} watch)"
          + (' · STALE' if out['stale'] else ''))
    print('  sources: ' + '; '.join(f"{k} {'ok' if v.get('ok') else 'off'}" + (f" ({v.get('reason')})" if v.get('reason') else '') for k, v in s.items()))
    print(f"  odds api credits left: {s.get('odds_api', {}).get('credits_remaining')}")
    for g in [g for g in out['games'] if g['flag']][:5]:
        print(f"  game {g['game_id']}: " + ', '.join(f"{z['a']}-{z['b']} {z['pts']:+.1f}" for z in g['gaps'] if z['flag']) + (f" · lean {g.get('lean_side')} {g.get('lean_edge_pts'):+.1f}" if g.get('lean_side') else '') + (' · MODEL STALE' if g.get('model_stale') else ''))
    for g in out['games']:
        for w in g.get('warnings', []):
            print(f"  warning {g['game_id']}: model QB {w['qb']} ({w['team']}) is {w['status']} per news: {w['src']}")
    for p in out['props'][:5]:
        print(f"  prop {p['player']} {p['stat']} {p['side']} {p['threshold']}+: {p['window']['hits_side']}/{p['window']['n']} on the {p['side'].lower()}, mid {p['market']['mid']:.3f}, edge {p['edge_adj_pts']:+.1f}, tier {p['tier']}")
    if out['skipped']: print(f"  skipped {len(out['skipped'])} markets, e.g. {out['skipped'][:3]}")
    print(f"  log: {out.get('_log_new', 0)} new, {out.get('_graded', 0)} graded, {out['track']['open']} open · edges.json {out.get('_bytes', 0) // 1024} KB" + (' (dry run: nothing written)' if os.environ.get('PP_EDGES_DRY') == '1' else ''))


if __name__ == '__main__':
    dry = os.environ.get('PP_EDGES_DRY') == '1'
    report(run(dry))
