"""Edge Finder: every network call lives here. Writes data/edge_raw.json, one block per source with its fetch time.

Sources (spec section 3): Kalshi (game winners + player-prop ladders, public API, no key), Polymarket Gamma (moneylines,
read-only reference), ESPN (DraftKings game odds from the scoreboard + DraftKings prop LINES from the core API; unofficial,
fallback only), The Odds API (sportsbook game odds, only when the ODDS_API_KEY secret exists).

Rules
- Never raises. A source that fails keeps its previous block, marked stale:true with the reason, so good data is never
  replaced by nothing.
- The Odds API key is read from the environment only, sent as a header (never in a URL), and never written anywhere.
- Tests: PP_EDGE_FIXTURES=<dir> answers every request from recorded payloads (routes.json maps URL fragments to files);
  PP_EDGE_FAIL_ALL=1 makes every request fail; PP_EDGE_NOW sets the clock.
    python3 edge_sources.py
"""
import datetime, gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import edge_lib as E

D = os.environ.get('PP_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
RAW = f'{D}/edge_raw.json'
ET = ZoneInfo('America/New_York')
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
GAMMA = 'https://gamma-api.polymarket.com'
ESPN_SB = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'
ESPN_CORE = 'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl'
ODDS = 'https://api.the-odds-api.com/v4'
UA = 'pocket-protector/1.0 (+https://pocketprotector.live; GitHub Actions)'
PROP_SERIES = {'KXNFLRECYDS': 'rec_yds', 'KXNFLRSHYDS': 'rush_yds', 'KXNFLPASSYDS': 'pass_yds', 'KXNFLPASSTDS': 'pass_tds', 'KXNFLREC': 'receptions'}
ESPN_STAT = [(r'receiving yards', 'rec_yds'), (r'rushing yards', 'rush_yds'), (r'passing yards', 'pass_yds'),
             (r'passing touchdowns|pass(ing)? tds', 'pass_tds'), (r'^(total )?receptions', 'receptions')]
# ESPN's propBets mixes the plain over/under line with alternate and milestone rows ("25+"), combos ("Passing + Rushing
# Yards"), longest-play and quarter/half props. Only the plain full-game line is used.
NOT_PLAIN = re.compile(r'\+|\band\b|&|longest|milestone|\balt|first|1st|2nd|quarter|half|\bq[1-4]\b|\bh[12]\b|most|anytime|to record|over/under \d', re.I)


def prop_label(it):
    return ' '.join(str(v) for v in (dig(it, 'type', 'name'), dig(it, 'type', 'displayName'), dig(it, 'type', 'abbreviation'),
                                     it.get('name'), it.get('displayName'), it.get('shortName')) if v)


def espn_stat(label):
    if not label or NOT_PLAIN.search(label): return None
    return next((s for rx, s in ESPN_STAT if re.search(rx, label.lower())), None)


def pick_line(cands):
    """The plain line among ESPN rows for one player and stat: a sportsbook O/U line ends in .5 (yards and TDs), so prefer
    those, then the most common value (each line comes twice, over and under). None when no row ends in .5."""
    half = [c for c in cands if c[0] is not None and abs(c[0] % 1 - 0.5) < 1e-9]
    if not half: return None
    vals = [c[0] for c in half]
    top = max(set(vals), key=lambda v: (vals.count(v), -v))
    return next(c for c in half if c[0] == top)


FIX = os.environ.get('PP_EDGE_FIXTURES')
FAIL_ALL = os.environ.get('PP_EDGE_FAIL_ALL') == '1'
_routes = None
CALLS = {'n': 0}


def now_et():
    v = os.environ.get('PP_EDGE_NOW')
    return datetime.datetime.fromisoformat(v).astimezone(ET) if v else datetime.datetime.now(ET)


def stamp(t=None):
    return (t or now_et()).isoformat(timespec='seconds')


def scrub(s):
    """Error text without any key."""
    return re.sub(r'(apiKey|api_key|x-api-key)=?[^&\s]*', r'\1=***', str(s))[:300]


def http_json(url, headers=None, timeout=20, tries=3, want_headers=False):
    """GET JSON (gzip handled). Retries 429/5xx with backoff. In fixture mode the answer comes from tests/fixtures."""
    CALLS['n'] += 1
    if FAIL_ALL: raise urllib.error.URLError('PP_EDGE_FAIL_ALL')
    if FIX:
        global _routes
        if _routes is None: _routes = json.load(open(os.path.join(FIX, 'routes.json')))
        for frag, fname in _routes:
            if frag in url:
                body = json.load(open(os.path.join(FIX, fname)))
                return (body, {'x-requests-remaining': '480', 'x-requests-used': '20', 'x-requests-last': '3'}) if want_headers else body
        raise urllib.error.URLError('no fixture for ' + url.split('?')[0])
    h = {'Accept': 'application/json', 'Accept-Encoding': 'gzip', 'User-Agent': UA}
    h.update(headers or {})
    wait = 1.0
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                raw = r.read()
                if r.headers.get('Content-Encoding') == 'gzip' or raw[:2] == b'\x1f\x8b': raw = gzip.decompress(raw)
                body = json.loads(raw)
                return (body, {k.lower(): v for k, v in r.headers.items()}) if want_headers else body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1: raise
        except (urllib.error.URLError, TimeoutError):
            if k == tries - 1: raise
        time.sleep(wait); wait *= 2
    raise RuntimeError('unreachable')


def q(base, path, params=None):
    return base + path + ('?' + urllib.parse.urlencode(params) if params else '')


def kalshi_pages(path, key, params, limit_pages=40):
    out, cursor = [], None
    for _ in range(limit_pages):
        r = http_json(q(KALSHI, path, dict(params, **({'cursor': cursor} if cursor else {}))))
        out += r.get(key) or []
        cursor = r.get('cursor')
        if not cursor: break
        if not FIX: time.sleep(0.2)
    return out


def fnum(x):
    """'0.6800' / '-240' / '+198' / 'EVEN' / 'o39.5' -> float, else None."""
    if x is None or x == '': return None
    if isinstance(x, (int, float)): return float(x)
    s = str(x).strip().lower().replace('+', '')
    if s in ('even', 'ev', 'pk', 'pick'): return 100.0 if s.startswith('ev') else 0.0
    s = re.sub(r'^[ou]\s*', '', s)
    try: return float(s)
    except ValueError: return None


def dig(d, *ks):
    for k in ks:
        if isinstance(d, dict): d = d.get(k)
        elif isinstance(d, list) and isinstance(k, int) and k < len(d): d = d[k]
        else: return None
    return d


# ---------- the week's games ----------
def week_games(now, days=8):
    """Games that haven't kicked off and start within `days` (so on a Monday the page has Monday night AND the next week's
    slate, which Kalshi already lists): [{game_id, away, home, kickoff_et, day}] from data/site_data.json. The week label is
    the week most of those games belong to (Monday night's game, or next Thursday's, doesn't relabel the page)."""
    site = json.load(open(f'{D}/site_data.json'))
    out, wks = [], []
    for g in site['games']:
        if g.get('hs') is not None: continue
        k = datetime.datetime.fromisoformat(f"{g['day']}T{g.get('time') or '13:00'}").replace(tzinfo=ET)
        if k <= now or k > now + datetime.timedelta(days=days): continue
        out.append({'game_id': g['id'], 'away': g['a'], 'home': g['h'], 'kickoff_et': k.isoformat(timespec='minutes'), 'day': g['day']})
        wks.append(g['wk'])
    out.sort(key=lambda g: g['kickoff_et'])
    return out, (max(set(wks), key=lambda w: (wks.count(w), -w)) if wks else None)


def kalshi_code(team):
    """Kalshi's ticker codes are nflverse's except a few."""
    return {'LA': ['LA', 'LAR'], 'JAX': ['JAX', 'JAC'], 'WAS': ['WAS', 'WSH'], 'LV': ['LV', 'LVR']}.get(team, [team])


def parse_event(ticker):
    """KXNFLGAME-26DEC10MINNE -> (date, away, home)."""
    m = re.match(r'^[A-Z0-9]+-(\d{2})([A-Z]{3})(\d{2})([A-Z]{4,6})$', ticker or '')
    MON = {m_: i for i, m_ in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
    if not m or m.group(2) not in MON: return None
    yy, mon, dd, teams = m.groups()
    day = datetime.date(2000 + int(yy), MON[mon], int(dd)).isoformat()
    for i in (2, 3):
        a, h = E.team_code(teams[:i]), E.team_code(teams[i:])
        if a and h and len(teams[:i]) >= 2: return day, a, h
    return None


# ---------- Kalshi ----------
def fetch_kalshi(games):
    by = {(g['day'], g['away'], g['home']): g['game_id'] for g in games}
    out = {'games': {}, 'props': {}, 'series': {}}
    ms = kalshi_pages('/markets', 'markets', {'series_ticker': 'KXNFLGAME', 'status': 'open', 'limit': 1000})
    for m in ms:
        pe = parse_event(m.get('event_ticker'))
        gid = by.get(pe) if pe else None
        if not gid: continue
        team = E.team_code(m['ticker'].rsplit('-', 1)[-1]) or E.team_code(m.get('yes_sub_title'))
        bid, ask = fnum(m.get('yes_bid_dollars')), fnum(m.get('yes_ask_dollars'))
        if team is None or bid is None or ask is None: continue
        out['games'].setdefault(gid, {})[team] = [bid, ask, fnum(m.get('last_price_dollars')), fnum(m.get('volume_fp')) or 0, m['ticker']]
    for s, stat in PROP_SERIES.items():
        info = {'events': 0, 'markets': 0}
        try:
            evs = kalshi_pages('/events', 'events', {'series_ticker': s, 'status': 'open', 'limit': 200})
        except Exception as e:
            info['error'] = scrub(e); out['series'][s] = info; continue
        for ev in evs:
            pe = parse_event(ev.get('event_ticker'))
            gid = by.get(pe) if pe else None
            if not gid: continue
            info['events'] += 1
            g = next(x for x in games if x['game_id'] == gid)
            rows = []
            for m in kalshi_pages('/markets', 'markets', {'event_ticker': ev['event_ticker'], 'limit': 1000}):
                if str(m.get('status') or '').lower() not in ('active', 'open'): continue
                bid, ask = fnum(m.get('yes_bid_dollars')), fnum(m.get('yes_ask_dollars'))
                thr = kalshi_threshold(m)
                if thr is None or bid is None or ask is None or bid <= 0 or ask >= 1 or ask <= bid: continue
                if not 0.04 < (bid + ask) / 2 < 0.96: continue   # near-settled rungs: no edge to find, and they'd bloat edge_raw.json
                label = (m.get('yes_sub_title') or m.get('title') or '').split(':')[0].strip()
                code = m['ticker'].split('-')[-2] if m['ticker'].count('-') >= 3 else ''
                team = next((t for t in (g['away'], g['home']) for c in sorted(kalshi_code(t), key=len, reverse=True) if code.startswith(c)), None)
                rows.append([m['ticker'], label, team, thr, round(bid, 4), round(ask, 4), round(fnum(m.get('volume_fp')) or 0, 2),
                             fnum(m.get('last_price_dollars'))])
            info['markets'] += len(rows)
            out['props'].setdefault(gid, {})[stat] = rows
        out['series'][s] = info
    return out


def kalshi_threshold(m):
    x = re.search(r'(\d{1,3})\s*\+', m.get('yes_sub_title') or m.get('title') or '')
    if x: return int(x.group(1))
    fs, st = fnum(m.get('floor_strike')), (m.get('strike_type') or '').lower()
    if fs is None: return None
    return int(fs) + 1 if st in ('greater', 'above') and fs == int(fs) else int(round(fs + 0.49))


# ---------- Polymarket (read-only reference prices) ----------
def fetch_polymarket(games):
    sid = 12185
    try:
        for s in http_json(q(GAMMA, '/sports')) or []:
            if str(s.get('sport', '')).lower() == 'nfl' and s.get('series'):
                sid = int(str(s['series']).split(',')[0]); break
    except Exception:
        pass
    evs, off = [], 0
    while off < 500:
        page = http_json(q(GAMMA, '/events', {'series_id': sid, 'active': 'true', 'closed': 'false', 'limit': 100, 'offset': off}))
        if not isinstance(page, list) or not page: break
        evs += page
        if len(page) < 100: break
        off += 100
    out = {'series_id': sid, 'games': {}}
    for ev in evs:
        for m in ev.get('markets') or []:
            if m.get('sportsMarketType') != 'moneyline': continue
            try:
                outcomes = json.loads(m.get('outcomes') or '[]'); prices = [float(x) for x in json.loads(m.get('outcomePrices') or '[]')]
            except (ValueError, TypeError):
                continue
            teams = [E.team_code(o) for o in outcomes]
            if len(teams) != 2 or None in teams: continue
            start = ev.get('startTime') or m.get('gameStartTime') or ev.get('startDate')
            for g in games:
                if set(teams) != {g['away'], g['home']}: continue
                if start:
                    try:
                        st = datetime.datetime.fromisoformat(str(start).replace('Z', '+00:00').replace(' ', 'T'))
                        if abs((st - datetime.datetime.fromisoformat(g['kickoff_et'])).total_seconds()) > 86400: continue
                    except ValueError:
                        pass
                out['games'][g['game_id']] = {'slug': ev.get('slug'), 'outcomes': teams, 'prices': prices, 'best_bid': fnum(m.get('bestBid')),
                                              'best_ask': fnum(m.get('bestAsk')), 'updated': m.get('updatedAt'), 'restricted': bool(ev.get('restricted'))}
    return out


# ---------- ESPN (DraftKings game odds and prop lines) ----------
def fetch_espn(games):
    out = {'games': {}, 'lines': {}, 'sample_prop': None, 'errors': [], 'prop_types': {}}
    days = sorted({g['day'] for g in games})
    for day in days:
        try:
            sb = http_json(q(ESPN_SB, '', {'dates': day.replace('-', '')}), timeout=12)
        except Exception as e:   # one bad day doesn't sink the rest
            out['errors'].append(f'scoreboard {day}: {scrub(e)}'); continue
        for ev in sb.get('events') or []:
            comp = (ev.get('competitions') or [{}])[0]
            side = {c.get('homeAway'): E.team_code(dig(c, 'team', 'abbreviation')) for c in comp.get('competitors') or []}
            g = next((x for x in games if x['away'] == side.get('away') and x['home'] == side.get('home')), None)
            if not g: continue
            o = (comp.get('odds') or [{}])[0]
            ml_a = fnum(dig(o, 'moneyline', 'away', 'close', 'odds')) or fnum(dig(o, 'awayTeamOdds', 'moneyLine'))
            ml_h = fnum(dig(o, 'moneyline', 'home', 'close', 'odds')) or fnum(dig(o, 'homeTeamOdds', 'moneyLine'))
            sp_a = fnum(dig(o, 'pointSpread', 'away', 'close', 'line'))
            sp_ao, sp_ho = fnum(dig(o, 'pointSpread', 'away', 'close', 'odds')), fnum(dig(o, 'pointSpread', 'home', 'close', 'odds'))
            tot = fnum(dig(o, 'total', 'over', 'close', 'line')) or fnum(o.get('overUnder'))
            to, tu = fnum(dig(o, 'total', 'over', 'close', 'odds')), fnum(dig(o, 'total', 'under', 'close', 'odds'))
            if sp_a is None and o.get('spread') is not None: sp_a = -fnum(o.get('spread'))   # older shape: home spread
            out['games'][g['game_id']] = {'espn_id': str(ev.get('id')), 'provider': dig(o, 'provider', 'name') or 'DraftKings',
                                          'ml_away': ml_a, 'ml_home': ml_h, 'spread_away': sp_a, 'spread_away_odds': sp_ao,
                                          'spread_home_odds': sp_ho, 'total': tot, 'over_odds': to, 'under_odds': tu}
    for gid, x in out['games'].items():   # DraftKings prop lines (no prices) per game; a game without props answers 404
        eid, rows, page, pages = x['espn_id'], {}, 1, 1
        while page <= pages and page <= 15:
            try:
                r = http_json(q(ESPN_CORE, f'/events/{eid}/competitions/{eid}/odds/100/propBets', {'limit': 100, 'page': page}), timeout=12, tries=2)
            except Exception as e:
                out['errors'].append(f'propBets {gid} p{page}: {scrub(e)}'); break
            pages = int(r.get('pageCount') or 1)
            for it in r.get('items') or []:
                if out['sample_prop'] is None:
                    out['sample_prop'] = {k: (v if k not in ('competition', 'athlete', 'provider') else '…') for k, v in it.items()}
                aid = re.search(r'/athletes/(\d+)', json.dumps(it.get('athlete') or ''))
                label = prop_label(it)
                line = fnum(dig(it, 'current', 'target', 'value')) or fnum(dig(it, 'current', 'target', 'displayValue'))
                t = out['prop_types'].setdefault(label, {'n': 0, 'ex': None})   # what ESPN calls each kind of row (for the dry run)
                t['n'] += 1
                if t['ex'] is None and aid: t['ex'] = [aid.group(1), line, fnum(dig(it, 'open', 'target', 'value'))]
                stat = espn_stat(label)
                if not aid or not stat or line is None: continue
                rows.setdefault((aid.group(1), stat), []).append((line, fnum(dig(it, 'open', 'target', 'value')), label))
            page += 1
            if not FIX: time.sleep(0.15)
        picked = []
        for (aid_, stat), c in rows.items():
            best = pick_line(c)
            if best: picked.append([aid_, stat, best[0], best[1]])
        if picked: out['lines'][gid] = picked
    if not out['games'] and out['errors']: raise RuntimeError('; '.join(out['errors'][:3]))
    return out


# ---------- The Odds API (key required) ----------
def fetch_odds_api(games, prev, cfg):
    key = os.environ.get('ODDS_API_KEY', '').strip()
    if not key: return None, 'no ODDS_API_KEY'
    sched = cfg.get('odds_api_schedule') or {}
    if prev and prev.get('fetched_et') and prev.get('ok'):
        age_h = (now_et() - datetime.datetime.fromisoformat(prev['fetched_et'])).total_seconds() / 3600
        if age_h < float(sched.get('min_hours_between', 6)): return 'skip', f'fresh ({age_h:.1f} h old)'
    if prev and prev.get('credits_remaining') is not None and prev['credits_remaining'] < int(sched.get('stop_below', 50)):
        return 'skip', f"credits low ({prev['credits_remaining']})"
    body, hdr = http_json(q(ODDS, '/sports/americanfootball_nfl/odds', {'regions': 'us', 'markets': 'h2h,spreads,totals', 'oddsFormat': 'american'}),
                          headers={'x-api-key': key}, want_headers=True)
    out = {'games': {}, 'credits_remaining': int(fnum(hdr.get('x-requests-remaining')) or 0), 'credits_used': int(fnum(hdr.get('x-requests-used')) or 0),
           'credits_last': int(fnum(hdr.get('x-requests-last')) or 0)}
    for ev in body or []:
        a, h = E.team_code(ev.get('away_team')), E.team_code(ev.get('home_team'))
        g = next((x for x in games if x['away'] == a and x['home'] == h), None)
        if not g: continue
        books = []
        for b in ev.get('bookmakers') or []:
            row = {'book': b.get('key'), 'title': b.get('title')}
            for mk in b.get('markets') or []:
                o = {E.team_code(x.get('name')) or str(x.get('name')).lower(): x for x in mk.get('outcomes') or []}
                if mk.get('key') == 'h2h' and a in o and h in o: row['ml_away'], row['ml_home'] = o[a].get('price'), o[h].get('price')
                if mk.get('key') == 'spreads' and a in o and h in o:
                    row['spread_away'], row['spread_away_odds'], row['spread_home_odds'] = o[a].get('point'), o[a].get('price'), o[h].get('price')
                if mk.get('key') == 'totals' and 'over' in o and 'under' in o:
                    row['total'], row['over_odds'], row['under_odds'] = o['over'].get('point'), o['over'].get('price'), o['under'].get('price')
            if row.get('ml_away') is not None: books.append(row)
        out['games'][g['game_id']] = books
    return out, None


# ---------- run ----------
def run(cfg=None):
    cfg = dict(E.DEFAULTS, **(cfg or {}))
    t0 = now_et()
    try:
        prev = json.load(open(RAW))
    except (FileNotFoundError, ValueError):
        prev = {}
    games, wk = week_games(t0)
    raw = {'schema': 1, 'week': wk, 'generated_et': stamp(t0), 'games': games, 'sources': {}}
    jobs = [('kalshi', lambda: fetch_kalshi(games)), ('espn_dk', lambda: fetch_espn(games))]
    if cfg.get('polymarket', True): jobs.append(('polymarket', lambda: fetch_polymarket(games)))
    for name, fn in jobs:
        old = (prev.get('sources') or {}).get(name)
        try:
            if not games: raise RuntimeError('no upcoming games this week')
            data = fn()
            n = len(data.get('games') or {})
            if not n and old and old.get('data', {}).get('games'):
                raise RuntimeError('returned no games')
            raw['sources'][name] = {'ok': True, 'fetched_et': stamp(), 'stale': False, 'n': n, 'data': data}
        except Exception as e:
            raw['sources'][name] = dict(old or {'data': {}}, ok=False, stale=bool(old and old.get('data')), reason=scrub(f'{type(e).__name__}: {e}'),
                                        last_ok_et=(old or {}).get('fetched_et') if (old or {}).get('ok') else (old or {}).get('last_ok_et'))
    if not cfg.get('polymarket', True):
        raw['sources']['polymarket'] = {'ok': False, 'stale': False, 'reason': 'turned off in edge_config', 'data': {}}
    old = (prev.get('sources') or {}).get('odds_api')
    try:
        data, why = fetch_odds_api(games, old, cfg)
        if data is None:
            raw['sources']['odds_api'] = {'ok': False, 'stale': False, 'reason': why, 'fetched_et': None, 'credits_remaining': None, 'data': {}}
        elif data == 'skip':
            raw['sources']['odds_api'] = dict(old, note=why)
        else:
            raw['sources']['odds_api'] = {'ok': True, 'fetched_et': stamp(), 'stale': False, 'credits_remaining': data.pop('credits_remaining'),
                                          'credits_used': data.pop('credits_used'), 'credits_last': data.pop('credits_last'), 'data': data}
    except Exception as e:
        raw['sources']['odds_api'] = dict(old or {'data': {}}, ok=False, stale=bool(old and old.get('data')), reason=scrub(f'{type(e).__name__}: {e}'))
    raw['calls'] = CALLS['n']
    json.dump(raw, open(RAW, 'w'), separators=(',', ':'))
    return raw


def summary(raw):
    out = []
    for k, s in raw['sources'].items():
        out.append(f"{k}: {'ok' if s.get('ok') else 'FAILED'}{' (stale)' if s.get('stale') else ''} n={s.get('n', len((s.get('data') or {}).get('games') or {}))}"
                   + (f" reason={s.get('reason')}" if s.get('reason') else '') + (f" credits_left={s.get('credits_remaining')}" if k == 'odds_api' else ''))
    k = raw['sources'].get('kalshi', {}).get('data') or {}
    out.append('kalshi prop series: ' + ', '.join(f"{s} {v.get('events', 0)} ev/{v.get('markets', 0)} mk" for s, v in (k.get('series') or {}).items()))
    e = raw['sources'].get('espn_dk', {}).get('data') or {}
    out.append(f"espn prop lines: {sum(len(v) for v in (e.get('lines') or {}).values())} across {len(e.get('lines') or {})} games; sample {json.dumps(e.get('sample_prop'))[:900]}")
    for lab, t in sorted((e.get('prop_types') or {}).items(), key=lambda kv: -kv[1]['n'])[:40]:
        out.append(f"  espn prop type {lab!r}: {t['n']} rows, e.g. {t['ex']} -> {espn_stat(lab) or 'skip'}")
    for g_, rows in (e.get('lines') or {}).items():
        out.append(f"  espn lines {g_}: " + ', '.join(f'{a}:{s}={l}' for a, s, l, o in rows[:12]))
    if e.get('errors'): out.append(f"espn errors ({len(e['errors'])}): {e['errors'][:3]}")
    k_ = (raw['sources'].get('kalshi', {}).get('data') or {}).get('games') or {}
    out.append(f"espn games with odds: {len(e.get('games') or {})}; kalshi games: {len(k_)}")
    return '\n'.join(out)


if __name__ == '__main__':
    try:
        cfg = json.load(open(os.path.join(D, '..', 'site_config.json'))).get('edge_config', {})
    except Exception:
        cfg = {}
    r = run(cfg)
    print(f"edge sources: week {r['week']}, {len(r['games'])} upcoming games, {r['calls']} requests")
    print(summary(r))
