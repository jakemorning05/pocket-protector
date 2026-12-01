"""Kalshi NFL player-prop prices, straight from the public market-data API (no key needed for reads).

fetch() pulls every open "X+ yards" market for the coming week's games that haven't kicked off, matches each one to a player
and game in data/players.json, and keeps one line per player and stat: the threshold priced closest to 50%. The result goes
to data/kalshi_props.json (with raw counts and one raw market per series, so a format change on Kalshi's side is easy to see).
props.py log turns the selected lines into logged picks. Every network or parsing problem is caught and written to the file
as ok=false, so the rest of the update keeps going and the site falls back to the early leans (early_props.py).
"""
import json, os, re, time, datetime, urllib.request, urllib.parse, urllib.error
from zoneinfo import ZoneInfo
import pandas as pd

D = os.path.join(os.path.dirname(__file__), '..', 'data')
OUT = f'{D}/kalshi_props.json'
API = os.environ.get('KALSHI_API', 'https://api.elections.kalshi.com/trade-api/v2')
ET = ZoneInfo('America/New_York')
# series we can price (the model projects these stats); other NFL player series are listed in the snapshot for reference
SERIES = {'KXNFLPASSYDS': 'pass_yds', 'KXNFLRSHYDS': 'rush_yds', 'KXNFLRECYDS': 'rec_yds'}
CODE = {'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS', 'LVR': 'LV', 'KCC': 'KC', 'GBP': 'GB', 'NEP': 'NE', 'NOS': 'NO', 'SFO': 'SF', 'TBB': 'TB'}
TEAMS = {'ARI', 'ATL', 'BAL', 'BUF', 'CAR', 'CHI', 'CIN', 'CLE', 'DAL', 'DEN', 'DET', 'GB', 'HOU', 'IND', 'JAX', 'KC', 'LV', 'LAC',
         'LA', 'MIA', 'MIN', 'NE', 'NO', 'NYG', 'NYJ', 'PHI', 'PIT', 'SF', 'SEA', 'TB', 'TEN', 'WAS'}
MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
# the same rule the hand-logged weeks used: closest to 50%, midpoint 35-65%, spread 10 cents or less
MID_LO, MID_HI, MAX_SPREAD = 0.35, 0.65, 0.10
SKIP_STATUS = {'Out', 'Doubtful', 'Questionable'}   # a coin-flip status makes the price a bet on the injury, not the player


def get(path, params=None, tries=5):
    url = f'{API}{path}' + ('?' + urllib.parse.urlencode(params) if params else '')
    wait = 1.0
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'pocket-protector/1.0 (GitHub Actions)'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1: raise
        except (urllib.error.URLError, TimeoutError):
            if k == tries - 1: raise
        time.sleep(wait); wait *= 2
    raise RuntimeError('unreachable')


def pages(path, key, params):
    out, cursor = [], None
    for _ in range(50):
        p = dict(params, **({'cursor': cursor} if cursor else {}))
        r = get(path, p)
        out += r.get(key) or []
        cursor = r.get('cursor')
        if not cursor: break
        time.sleep(0.15)
    return out


def price(m, k):
    """Price in dollars: the *_dollars string fields, or the older integer-cent fields."""
    v = m.get(f'{k}_dollars')
    if v not in (None, ''):
        return float(v)
    v = m.get(k)
    return None if v is None else float(v) / 100


def parse_event(ticker):
    """KXNFLPASSYDS-26DEC06CINCLE -> (date, away, home). Kalshi codes are 2-3 letters; try every split."""
    m = re.match(r'^[A-Z0-9]+-(\d{2})([A-Z]{3})(\d{2})([A-Z]{4,6})$', ticker or '')
    if not m: return None
    yy, mon, dd, teams = m.groups()
    if mon not in MON: return None
    day = datetime.date(2000 + int(yy), MON[mon], int(dd))
    for i in (2, 3):
        a, h = teams[:i], teams[i:]
        a, h = CODE.get(a, a), CODE.get(h, h)
        if a in TEAMS and h in TEAMS:
            return day, a, h
    return None


SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')
norm = lambda s: ' '.join(SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', (s or '').lower().replace("'", '').replace('.', ''))).split())


def match_player(texts, roster):
    """The roster player whose full name appears in the market's text (longest match wins)."""
    blob = ' ' + ' '.join(norm(t) for t in texts if t) + ' '
    best = None
    for p in roster:
        n = norm(p['name'])
        if n and f' {n} ' in blob and (best is None or len(n) > len(norm(best['name']))):
            best = p
    return best


def threshold(m):
    for t in (m.get('yes_sub_title'), m.get('subtitle'), m.get('title'), m.get('no_sub_title')):
        x = re.search(r'(\d{1,3})\s*\+', t or '')
        if x: return int(x.group(1))
    fs, st = m.get('floor_strike'), (m.get('strike_type') or '').lower()
    if fs is not None:
        fs = float(fs)
        if st in ('greater', 'above'): return int(fs) + 1 if fs == int(fs) else int(fs + 0.5)
        return int(round(fs + 0.49))   # greater_or_equal and similar
    return None


def markets_by_ticker(tickers):
    """Current market objects for these tickers (batched; falls back to one request per ticker)."""
    out = {}
    tickers = [t for t in dict.fromkeys(tickers) if t]
    for i in range(0, len(tickers), 20):
        chunk = tickers[i:i + 20]
        try:
            for m in get('/markets', {'tickers': ','.join(chunk), 'limit': 100}).get('markets') or []:
                out[m.get('ticker')] = m
        except Exception:
            pass
        for t in chunk:
            if t in out: continue
            try:
                out[t] = get(f'/markets/{urllib.parse.quote(t)}').get('market') or {}
            except Exception:
                pass
        time.sleep(0.15)
    return out


def fetch(now=None, write=True):
    now = now or datetime.datetime.now(ET)
    snap = {'asof': now.strftime('%a, %b %-d, %-I:%M %p ET'), 'asof_iso': now.isoformat(timespec='minutes'), 'ok': False, 'error': None,
            'api': API, 'series': {}, 'nfl_series': [], 'sample': {}, 'skipped': {}, 'selected': []}
    try:
        g = pd.read_csv(f'{D}/games.csv')
        g = g[(g.season == g.season.max()) & (g.game_type == 'REG')].copy()
        g['kick'] = pd.to_datetime(g.gameday + ' ' + g.gametime.fillna('13:00')).dt.tz_localize(ET)
        todo = g[g.home_score.isna() & (g.kick > now)]   # a late final that nflverse hasn't posted doesn't hold the week back
        if todo.empty: raise RuntimeError('no upcoming games')
        week = int(todo.week.min())
        games = g[(g.week == week) & g.home_score.isna() & (g.kick > now + datetime.timedelta(minutes=30))]
        snap['week'] = week
        byg = {(r.gameday, r.away_team, r.home_team): r.game_id for r in games.itertuples()}
        players = json.load(open(f'{D}/players.json'))['players']
        roster = {}
        for p in players: roster.setdefault(p['game'], []).append(p)
        inj = pd.read_csv(f'{D}/injuries_{int(g.season.max())}.csv')
        inj = inj[inj.week == week]
        status = dict(zip(inj.gsis_id, inj.report_status))
        try:
            ov = json.load(open(f'{D}/overrides.json'))
            out_names = {(o['team'], norm(o['name'])) for o in ov.get('players_out', [])}
        except Exception:
            out_names = set()
        try:   # other per-game NFL player-prop series, listed for reference (the model can't price them yet)
            ser = get('/series', {'category': 'Sports'}).get('series') or []
            prop = re.compile(r'PASS|RSH|REC|RRYDS|TD|SACK|TKL|INT')
            skip = re.compile(r'SEASON|CAREER|LADDER|ESCALATOR|H2H|PRECISE|PROT|MOST|FF|DRAFT|RECORD|TEAM|[1-4][HQ]|GAME|WEEK')
            snap['nfl_series'] = sorted({s['ticker'] for s in ser if str(s.get('ticker', '')).startswith('KXNFL')
                                         and prop.search(s['ticker'][5:]) and not skip.search(s['ticker'][5:])})
        except Exception as e:
            snap['nfl_series_error'] = str(e)[:200]
        cands = {}
        skipped = {'other_week': 0, 'unmatched': 0, 'inactive': 0, 'no_price': 0, 'no_threshold': 0, 'injury': 0}
        unmatched = []
        for s, stat in SERIES.items():
            evs = pages('/events', 'events', {'series_ticker': s, 'status': 'open', 'limit': 200})
            info = {'events': len(evs), 'events_this_week': 0, 'markets': 0, 'status': {}}
            for ev in evs:
                pe = parse_event(ev.get('event_ticker'))
                gid = byg.get((pe[0].isoformat(), pe[1], pe[2])) if pe else None
                if gid is None:
                    skipped['other_week'] += 1
                    continue
                info['events_this_week'] += 1
                ms = pages('/markets', 'markets', {'event_ticker': ev['event_ticker'], 'limit': 1000})
                info['markets'] += len(ms)
                if ms and s not in snap['sample']:
                    snap['sample'][s] = ms[0]
                for m in ms:
                    st = str(m.get('status') or '').lower()
                    info['status'][st] = info['status'].get(st, 0) + 1
                    if st not in ('active', 'open'):
                        skipped['inactive'] += 1; continue
                    thr = threshold(m)
                    if thr is None:
                        skipped['no_threshold'] += 1; continue
                    p = match_player([m.get('yes_sub_title'), m.get('title'), m.get('subtitle'), m.get('rules_primary')], roster.get(gid, []))
                    if p is None:
                        skipped['unmatched'] += 1
                        if len(unmatched) < 15: unmatched.append(m.get('yes_sub_title') or m.get('title'))
                        continue
                    bid, ask = price(m, 'yes_bid'), price(m, 'yes_ask')
                    if not bid or not ask or ask >= 1 or ask <= bid:
                        skipped['no_price'] += 1; continue
                    if status.get(p['id']) in SKIP_STATUS or (p['team'], norm(p['name'])) in out_names:
                        skipped['injury'] += 1; continue
                    cands.setdefault((gid, p['id'], stat), []).append(
                        dict(game=gid, player=p['name'], pid=p['id'], stat=stat, thr=thr, bid=round(bid, 3), ask=round(ask, 3),
                             price=round((bid + ask) / 2, 3), ticker=m.get('ticker')))
                time.sleep(0.15)
            snap['series'][s] = info
        for k, ms in cands.items():
            best = min(ms, key=lambda c: abs(c['price'] - 0.5))
            if MID_LO <= best['price'] <= MID_HI and best['ask'] - best['bid'] <= MAX_SPREAD + 1e-9:
                snap['selected'].append(best)
        snap['selected'].sort(key=lambda c: (c['game'], c['stat'], c['player']))
        skipped['wide_or_lopsided'] = len(cands) - len(snap['selected'])
        snap['skipped'] = skipped
        snap['unmatched_examples'] = unmatched
        snap['games'] = sorted(byg.values())
        snap['ok'] = True
    except Exception as e:
        snap['error'] = f'{type(e).__name__}: {e}'[:500]
    if write:
        json.dump(snap, open(OUT, 'w'), indent=1)
    return snap


if __name__ == '__main__':
    s = fetch()
    print('ok' if s['ok'] else 'FAILED', s.get('error') or '', '| selected', len(s['selected']), '| skipped', s['skipped'])
