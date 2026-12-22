"""Edge Finder math: pure functions only (no network, no file I/O), so every formula is unit-tested in scripts/test_edges.py.

Conventions
- Probabilities are 0-1; "pts" are percentage points (100 * difference of two probabilities).
- A Kalshi rung "Player: 80+" means stat >= 80, the same event as a sportsbook "over 79.5".
- Vig is removed proportionally (each implied probability divided by their sum).
"""
import math, re, statistics

DEFAULTS = {'game_gap_pts': 3.0, 'last_n': 8, 'shrink_k': 10, 'min_n_warn': 8, 'min_n_hide': 4, 'prop_edge_B': 5.0,
            'prop_edge_A': 10.0, 'thin_spread': 0.05, 'thin_volume': 10, 'model_disagree_pts': 2.0, 'polymarket': True,
            'wilson_z': 1.2816, 'max_lost_kalshi_share': 0.5, 'check_news_pts': 12.0, 'kalshi_fee_rate': 0.07}


def kalshi_fee(price, rate=0.07):
    """Kalshi's general taker fee per contract: rate x P x (1 - P) (the exchange rounds each order up to the next cent)."""
    return rate * price * (1 - price)


# ---------- odds ----------
def implied(a):
    """American odds -> implied probability (vig included)."""
    a = float(a)
    if a < 0: return -a / (-a + 100)
    return 100 / (a + 100)


def devig(a1, a2):
    """Two-way American odds -> (fair p1, fair p2, overround). Proportional (multiplicative) vig removal."""
    p1, p2 = implied(a1), implied(a2)
    s = p1 + p2
    return p1 / s, p2 / s, s - 1


def devig_probs(ps):
    """Raw implied probabilities of every outcome -> fair probabilities (divide by the sum)."""
    s = sum(ps)
    return [p / s for p in ps]


def mid(bid, ask):
    return (float(bid) + float(ask)) / 2


def pair_mid(away_bid, away_ask, home_bid, home_ask):
    """Kalshi-style two markets (one per team) -> the away team's probability with both mids renormalized to sum to 1."""
    a, h = mid(away_bid, away_ask), mid(home_bid, home_ask)
    return a / (a + h)


def gap_pts(pa, pb):
    return 100 * (pa - pb)


# ---------- game gaps ----------
GAME_PAIRS = [('model', 'kalshi'), ('model', 'polymarket'), ('model', 'books'), ('kalshi', 'books'), ('polymarket', 'books')]


def game_gaps(p_away, threshold=3.0):
    """p_away: {'model': .., 'kalshi': .., 'polymarket': .., 'books': ..} (missing or None skipped) ->
    [{'a','b','pts','flag','kind'}] for the five pairs. kind 'model' = model vs a market, 'venue' = market vs market."""
    out = []
    for a, b in GAME_PAIRS:
        pa, pb = p_away.get(a), p_away.get(b)
        if pa is None or pb is None: continue
        g = round(gap_pts(pa, pb), 2)
        out.append({'a': a, 'b': b, 'pts': g, 'flag': abs(g) >= threshold - 1e-9, 'kind': 'model' if a == 'model' else 'venue'})
    return out


def lean(model_p_away, market_p_away):
    """The side the model likes more than the market does: 'away' or 'home'."""
    return 'away' if model_p_away > market_p_away else 'home'


# ---------- props: lines, hits, shrinkage ----------
def line_rule(line):
    """Sportsbook line -> (over_min, under_max, push_value). Half-point 79.5: over >= 80, under <= 79, no push.
    Integer 6: over >= 7, under <= 5, exactly 6 is a push."""
    L = float(line)
    if abs(L - round(L)) < 1e-9:
        L = int(round(L))
        return L + 1, L - 1, L
    return math.ceil(L), math.floor(L), None


def kalshi_rule(T):
    """Kalshi 'T+' rung: over is stat >= T, under is stat <= T-1, no push."""
    return int(T), int(T) - 1, None


def count_hits(values, over_min, under_max, push=None):
    """-> (over_hits, under_hits, n, pushes). n excludes pushes (and missing values)."""
    vals = [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    pushes = sum(1 for v in vals if push is not None and v == push)
    n = len(vals) - pushes
    over = sum(1 for v in vals if v >= over_min and (push is None or v != push))
    under = sum(1 for v in vals if v <= under_max and (push is None or v != push))
    return over, under, n, pushes


def shrink(hits, n, p_mkt, k=10):
    """Hit rate pulled toward the market by k pseudo-games: (hits + k * p_mkt) / (n + k)."""
    return (hits + k * p_mkt) / (n + k)


def wilson(h, n, z=1.2816):
    """Wilson score interval (default 80%) for h successes in n trials."""
    if n <= 0: return 0.0, 1.0
    p = h / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - half), min(1.0, c + half)


def side_market(side, bid, ask):
    """Kalshi rung -> (market probability of the side from the mid, price paid for the side)."""
    m = mid(bid, ask)
    if side == 'Over': return m, float(ask)
    return 1 - m, 1 - float(bid)


def prop_edge(hits_side, n, side, bid, ask, k=10, z=1.2816):
    """Everything the props table shows for one side of one rung."""
    p_mkt, paid = side_market(side, bid, ask)
    p_adj = shrink(hits_side, n, p_mkt, k)
    lo, hi = wilson(hits_side, n, z)
    return {'p_mkt': p_mkt, 'paid': paid, 'hit_rate_side': hits_side / n if n else None, 'p_adj_side': p_adj,
            'edge_raw_pts': 100 * (hits_side / n - p_mkt) if n else None, 'edge_adj_pts': 100 * (p_adj - p_mkt),
            'edge_vs_price_pts': 100 * (p_adj - paid), 'wilson80_side': [lo, hi]}


# ---------- tiers ----------
ORDER = ['A', 'B', 'Watch']


def base_tier(edge_adj_pts, cfg=DEFAULTS):
    if edge_adj_pts >= cfg['prop_edge_A'] - 1e-9: return 'A'
    if edge_adj_pts >= cfg['prop_edge_B'] - 1e-9: return 'B'
    return 'Watch'


def is_thin(bid, ask, volume, cfg=DEFAULTS):
    return (float(ask) - float(bid)) > cfg['thin_spread'] + 1e-9 or (volume or 0) < cfg['thin_volume']


def model_disagrees(side, p_blend, mkt_mid, cfg=DEFAULTS):
    """Tier rule 4: the site's blended probability sits on the OPPOSITE side of the market mid from the edge by 2+ points."""
    if p_blend is None: return False
    d = 100 * (p_blend - mkt_mid)   # + means the model likes the Over more than the market does
    return d <= -cfg['model_disagree_pts'] if side == 'Over' else d >= cfg['model_disagree_pts']


def tier(edge_adj_pts, thin=False, small=False, conflict=False, disagree=False, cfg=DEFAULTS):
    """(tier or None, notes). Start from the adjusted edge (A >= 10, B >= 5; under 5 is no edge, None) and drop one step
    per problem, once each; never below Watch. So Watch is always a downgraded A or B (spec appendix B)."""
    if edge_adj_pts is None or edge_adj_pts < cfg['prop_edge_B'] - 1e-9: return None, []
    t = ORDER.index(base_tier(edge_adj_pts, cfg))
    notes = []
    for bad, why in ((thin, 'thin market'), (small, 'small sample'), (conflict, 'context conflicts'), (disagree, 'model disagrees')):
        if bad:
            notes.append('downgraded: ' + why)
            t = min(t + 1, len(ORDER) - 1)
    return ORDER[t], notes


def context_conflict(side, flags):
    """Context flags pointing the other way from the edge side."""
    over = {'opp_favors_over', 'rising_usage', 'split_favors_over'}
    under = {'opp_favors_under', 'falling_usage', 'split_favors_under'}
    bad = under if side == 'Over' else over
    return sorted(f for f in flags if f in bad)


# ---------- teams ----------
TEAM_NAMES = {
    'ARI': ['arizona', 'cardinals', 'arizona cardinals'], 'ATL': ['atlanta', 'falcons', 'atlanta falcons'],
    'BAL': ['baltimore', 'ravens', 'baltimore ravens'], 'BUF': ['buffalo', 'bills', 'buffalo bills'],
    'CAR': ['carolina', 'panthers', 'carolina panthers'], 'CHI': ['chicago', 'bears', 'chicago bears'],
    'CIN': ['cincinnati', 'bengals', 'cincinnati bengals'], 'CLE': ['cleveland', 'browns', 'cleveland browns'],
    'DAL': ['dallas', 'cowboys', 'dallas cowboys'], 'DEN': ['denver', 'broncos', 'denver broncos'],
    'DET': ['detroit', 'lions', 'detroit lions'], 'GB': ['green bay', 'packers', 'green bay packers', 'gnb', 'gbp'],
    'HOU': ['houston', 'texans', 'houston texans'], 'IND': ['indianapolis', 'colts', 'indianapolis colts'],
    'JAX': ['jacksonville', 'jaguars', 'jacksonville jaguars', 'jac'], 'KC': ['kansas city', 'chiefs', 'kansas city chiefs', 'kcc', 'kan'],
    'LV': ['las vegas', 'raiders', 'las vegas raiders', 'lvr', 'oak'], 'LAC': ['los angeles c', 'chargers', 'los angeles chargers', 'la chargers'],
    'LA': ['los angeles r', 'rams', 'los angeles rams', 'la rams', 'lar', 'stl'], 'MIA': ['miami', 'dolphins', 'miami dolphins'],
    'MIN': ['minnesota', 'vikings', 'minnesota vikings'], 'NE': ['new england', 'patriots', 'new england patriots', 'nep', 'nwe'],
    'NO': ['new orleans', 'saints', 'new orleans saints', 'nos', 'nor'], 'NYG': ['new york g', 'giants', 'new york giants', 'ny giants'],
    'NYJ': ['new york j', 'jets', 'new york jets', 'ny jets'], 'PHI': ['philadelphia', 'eagles', 'philadelphia eagles'],
    'PIT': ['pittsburgh', 'steelers', 'pittsburgh steelers'], 'SF': ['san francisco', '49ers', 'san francisco 49ers', 'sfo', 'niners'],
    'SEA': ['seattle', 'seahawks', 'seattle seahawks'], 'TB': ['tampa bay', 'buccaneers', 'tampa bay buccaneers', 'tbb', 'tam', 'bucs'],
    'TEN': ['tennessee', 'titans', 'tennessee titans'], 'WAS': ['washington', 'commanders', 'washington commanders', 'wsh'],
}
_ALIAS = {}
for code, names in TEAM_NAMES.items():
    _ALIAS[code.lower()] = code
    for n in names: _ALIAS[n] = code


def team_code(x):
    """Any team label (nflverse/ESPN/Kalshi abbreviation, city, nickname, full name) -> nflverse code, or None."""
    if x is None: return None
    s = ' '.join(re.sub(r'[^a-z0-9 ]', ' ', str(x).lower()).split())
    if s in _ALIAS: return _ALIAS[s]
    for n in sorted(_ALIAS, key=len, reverse=True):   # 'Minnesota Vikings ML' and the like
        if len(n) > 3 and re.search(r'\b' + re.escape(n) + r'\b', s): return _ALIAS[n]
    return None


# ---------- players ----------
_SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')


def norm(s):
    """Same rule as kalshi.norm: lower case, no punctuation, no Jr./Sr./II..."""
    return ' '.join(_SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', (s or '').lower().replace("'", '').replace('.', ''))).split())


def resolve_player(name, team, candidates):
    """The one candidate (dicts with 'gsis', 'name', 'team') named `name` on `team`. None when there are zero or 2+ matches,
    so an ambiguous name is skipped rather than attached to the wrong player's game log."""
    n = norm(name)
    hits = [c for c in candidates if norm(c['name']) == n and (team is None or c.get('team') == team)]
    ids = {c['gsis'] for c in hits}
    return hits[0]['gsis'] if len(ids) == 1 else None


# ---------- X post length ----------
URL_RX = re.compile(r'(https?://\S+|\b(?:[a-z0-9-]+\.)+(?:live|com|org|net|io|co|gg|app|us)(?:/\S*)?)', re.I)
_ONE = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))


def _is_emoji(cp):
    return 0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or 0x2B00 <= cp <= 0x2BFF or 0x1F1E6 <= cp <= 0x1F1FF


def x_length(text):
    """Characters as X counts them (twitter-text weights): any URL counts 23, an emoji 2 (a joined emoji sequence once),
    Latin text and common punctuation 1, other characters (CJK, some symbols) 2."""
    n = 0
    t = URL_RX.sub(lambda m: '\x00', text)
    n += 23 * t.count('\x00')
    prev_emoji = False
    for ch in t:
        cp = ord(ch)
        if ch == '\x00': prev_emoji = False; continue
        if cp in (0xFE0F, 0xFE0E) or 0x1F3FB <= cp <= 0x1F3FF: continue   # variation selectors, skin tones
        if cp == 0x200D: prev_emoji = 'zwj'; continue   # zero-width joiner: the next emoji joins this one
        if _is_emoji(cp):
            if prev_emoji != 'zwj': n += 2
            prev_emoji = True; continue
        prev_emoji = False
        n += 1 if any(a <= cp <= b for a, b in _ONE) else 2
    return n


def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None
