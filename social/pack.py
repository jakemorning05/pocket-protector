"""Social pack: the week's TikTok slideshows, X cards, captions and newsletter drafts, built from the freshly built site on a
fixed Mon–Sun schedule (the GitHub Action runs one slot a day and uploads social/pack/out as an artifact):

    python3 social/pack.py --slot mon|tue|wed|thu|fri|sat|sun|auto     (no --slot: sat; auto: today's slot, Eastern time)

Every day has at least one X post and one TikTok post:
  mon  Impact Ratings Top 5 & Bottom 5: X card + TikTok card, captions
  tue  waiver targets + buy low / sell high TikTok carousels, an X card + thread, the Tuesday Substack draft
  wed  Injury impact + Playoff Machine spotlights: X + TikTok cards, captions (the manifest says which to lead with)
  thu  Thursday-night X card (model pick + top prop lean) + a TikTok fantasy preview of the same game
  fri  the model's picks for every game left (X) + the week's fantasy rankings carousel (TikTok)
  sat  start / sit TikTok carousel + model edge picks X card, captions
  sun  Sunday X card (ruled out, game-time calls, survivor) + TikTok lineup check, the Substack draft (injury locks & survivor)

Every sentence is filled in from real stats, so each piece is a ready-to-review draft. TikTok rules (social/tiktok/README.md)
are checked automatically: no web address and no betting words on slides or captions, and text kept out of the bottom 320 px /
right 140 px. A TikTok set that fails is kept but its folder starts with CHECK- and the reason is in the manifest. X captions over
280 characters are flagged too. Text drafts are also written to collab/social-pack/<date>-<slot>/ and collab/substack/ (committed),
and the manifest to collab/social/latest.md.
"""
import os, sys, re, json, glob, shutil, datetime, subprocess, traceback, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TT, XD = f'{ROOT}/social/tiktok', f'{ROOT}/social/x'
sys.path.insert(0, TT)
OUT = os.environ.get('PP_PACK_OUT') or f'{ROOT}/social/pack/out'
def _site_url():
    """Same rule as build_site.py: the custom domain in site_config.json, else docs/CNAME, else pocketprotector.live."""
    try:
        dom = (json.load(open(f'{ROOT}/site_config.json')).get('custom_domain') or '').strip().lower()
    except Exception:
        dom = ''
    dom = dom.removeprefix('https://').removeprefix('http://').strip('/')
    if not dom and os.path.exists(f'{ROOT}/docs/CNAME'):
        dom = open(f'{ROOT}/docs/CNAME').read().strip()
    return f'https://{dom or "pocketprotector.live"}/'


SITE = _site_url()
ET = ZoneInfo('America/New_York')
NOW = datetime.datetime.now(ET)
TIKTOK_BAN = re.compile(r'https?://|www\.|\.(?:com|io|net|org|app|live)\b|github|kalshi|\bodds\b|\bbet(?:s|ting|tor)?\b|wager|parlay|'
                        r'\blocks?\b|\bpicks?\b|sportsbook|moneyline|\bspread\b|over/under|\bATS\b|\bvig\b|\bplus money\b', re.I)
SAFE_BOTTOM, SAFE_RIGHT = 1600, 940
TAGS = '#fantasyfootball #fantasyfootballadvice #nfl #fantasy'
INJ = re.compile(r'\bout\b|doubtful|questionable|concussion|protocol|\bIR\b|injur|hamstring|ankle|knee|groin|shoulder|'
                 r'not expected|did not practice|\bDNP\b|limited|illness|back spasms', re.I)
SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')
norm = lambda s: ' '.join(SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', str(s or '').lower().replace("'", '').replace('.', ''))).split())
ORDN = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ---------- data from the built page ----------
JS_MKT = '''() => { const rs = marketRows(); const S = FAN.season || {};
  return rs.map(r => ({ name: r.name, pos: r.pos, team: r.team, act: +r.act.toFixed(1), proj: +r.proj.toFixed(1), diff: +r.diff.toFixed(1),
    why: r.why, flag: r.flag || '', s: S[r.id], ros: FAN.ros[r.id], id: r.id })); }'''
JS_WAIV = '''() => { const base = {}; for (const r of FAN.games) if (!base[r.id] || r.wk === FAN.cw) base[r.id] = r;
  const ros = Object.entries(FAN.ros).filter(([id]) => base[id]).map(([id, t]) => ({ id, name: base[id].name, pos: base[id].pos, team: base[id].team,
    pg: t.n ? fp(t) / t.n : 0, n: t.n, s: (FAN.season || {})[id] }));
  const rank = {}; for (const pos of ['QB', 'RB', 'WR', 'TE']) ros.filter(r => r.pos === pos).sort((a, b) => b.pg - a.pg).forEach((r, i) => rank[r.id] = i + 1);
  const thisWk = {}; FAN.games.filter(r => r.wk === FAN.cw).forEach(r => thisWk[r.id] = { pts: fp(r), opp: r.opp, flag: r.flag, game: r.game });
  return { cw: FAN.cw, risers: FAN.risers.map(r => ({ ...r, rk: rank[r.id], pg: (ros.find(x => x.id === r.id) || {}).pg, wk: thisWk[r.id] })),
    ros: ros.map(r => ({ ...r, rk: rank[r.id], wk: thisWk[r.id] })) }; }'''


def export_site():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.route(re.compile(r'^https?://'), lambda r: r.abort())
        pg.goto('file://' + f'{ROOT}/docs/index.html'); pg.wait_for_timeout(1000)
        mkt, waiv = pg.evaluate(JS_MKT), pg.evaluate(JS_WAIV)
        b.close()
    json.dump(mkt, open(f'{TT}/mkt.json', 'w'), indent=1)
    json.dump(waiv, open(f'{TT}/waiv.json', 'w'))
    return mkt, waiv


def get_json(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'pocket-protector/1.0'}), timeout=timeout) as r:
        return json.load(r)


def sleeper_trending():
    """{(normalized name, team): adds in the last 48 hours} from Sleeper's public API, or None if it can't be reached."""
    try:
        tr = get_json('https://api.sleeper.app/v1/players/nfl/trending/add?lookback_hours=48&limit=150')
        pl = get_json('https://api.sleeper.app/v1/players/nfl', timeout=120)
    except Exception as e:
        print('Sleeper trending unavailable:', type(e).__name__, str(e)[:120])
        return None
    fix = {'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS', 'LVR': 'LV'}
    out = {}
    for t in tr:
        p = pl.get(str(t.get('player_id'))) or {}
        name = p.get('full_name') or f"{p.get('first_name', '')} {p.get('last_name', '')}"
        if p.get('team'): out[(norm(name), fix.get(p['team'], p['team']))] = int(t.get('count') or 0)
    return out


# ---------- helpers ----------
def last_games(W, pid, n=3):
    return W[W.player_id == pid].sort_values('week').tail(n)


def usage(W, pid, pos, first):
    g = last_games(W, pid)
    if g.empty: return None, None, ''
    if pos in ('WR', 'TE'):
        t = [int(x) for x in g.targets.fillna(0)]
        return ' → '.join(map(str, t)) + ' targets', f'last {len(t)} games', f"{first} has seen {', '.join(map(str, t[:-1]))} and {t[-1]} targets in his last {len(t)} games."
    if pos == 'RB':
        c, t = g.carries.fillna(0).astype(int).tolist(), g.targets.fillna(0).astype(int).tolist()
        tou = [a + b for a, b in zip(c, t)]
        return ' → '.join(map(str, tou)) + ' touches', f'last {len(tou)} games', \
            f"{first} has had {sum(c)} carries and {sum(t)} targets over his last {len(c)} games."
    pts = [round(float(x), 1) for x in g.fantasy_points_ppr.fillna(0)]
    return ', '.join(f'{x:.1f}' for x in pts) + ' pts', f'last {len(pts)} games', \
        f"{first} has scored {', '.join(f'{x:.1f}' for x in pts[:-1])} and {pts[-1]:.1f} points in his last {len(pts)} games."


def pick_n(rows, n, cap):
    out, per = [], {}
    for r in rows:
        if per.get(r['pos'], 0) >= cap.get(r['pos'], n): continue
        out.append(r); per[r['pos']] = per.get(r['pos'], 0) + 1
        if len(out) == n: break
    return out


def check_tiktok(name, slides_text, caption, meas):
    probs = []
    for t, where in ((slides_text, 'slides'), (caption, 'caption')):
        hits = sorted({m.group(0) for m in TIKTOK_BAN.finditer(t)})
        if hits: probs.append(f"{where} use {', '.join(repr(h) for h in hits)}")
    for m in meas:
        if m['bottom'] > SAFE_BOTTOM: probs.append(f"{m['name']}: text reaches {m['bottom']} px (keep above {SAFE_BOTTOM})")
        if m['right'] > SAFE_RIGHT: probs.append(f"{m['name']}: text reaches {m['right']} px from the left (keep inside {SAFE_RIGHT})")
        if m['clipped']: probs.append(f"{m['name']}: clipped text {m['clipped']}")
    return probs


# ---------- sets ----------
USED = set()   # a player shows up in one TikTok set at most


def set_buysell(M, mkt, W, cw):
    rows = [r for r in mkt if r.get('s') and not INJ.search(r.get('flag') or '')]
    buy = pick_n(sorted([r for r in rows if r['diff'] >= 1.5 and r['proj'] >= 9], key=lambda r: -r['diff']), 5, {'QB': 2})
    sell = pick_n(sorted([r for r in rows if r['diff'] <= -1.5 and r['act'] >= 12], key=lambda r: r['diff']), 5, {'QB': 2})
    if len(buy) < 3 or len(sell) < 3: raise RuntimeError(f'not enough players ({len(buy)} buy, {len(sell)} sell)')

    def text(r, buy):
        s, first, pos = r['s'], r['name'].split(' ')[0], r['pos']
        g = max(int(s.get('g') or 1), 1)
        td = (s.get('pass_td', 0) + s.get('rush_td', 0)) if pos == 'QB' else (s.get('rush_td', 0) + s.get('rec_td', 0))
        ypg = ((s.get('pass_yds', 0) + s.get('rush_yds', 0)) if pos == 'QB' else (s.get('rush_yds', 0) + s.get('rec_yds', 0))) / g
        why = r.get('why') or ''
        wl = why.lower()
        m = re.search(r'(\d+) touches a game before, (\d+) in the last two', why)
        if m:
            key, sub = f'{m.group(1)} → {m.group(2)} touches a game', 'before vs. his last two games'
            reason = f"His workload is {'growing' if buy else 'shrinking'}: {m.group(1)} touches a game before, {m.group(2)} in the last two."
        elif 'touchdown' in wl:
            key, sub = f'{td} TDs in {g} games', ('fewer than his workload usually brings' if buy else 'a pace that rarely lasts')
            reason = (f"He has {td} touchdowns in {g} games, fewer than his role usually produces, so the model expects more to land."
                      if buy else f"He has {td} touchdowns in {g} games, a pace that rarely lasts, so the model expects fewer from here.")
        elif 'yardage' in wl:
            key, sub = f'{ypg:.0f} yards a game', ('below his usual efficiency' if buy else 'above his usual efficiency')
            reason = (f"He’s averaging {ypg:.0f} yards a game, less than his role usually produces, and the model expects that to climb."
                      if buy else f"He’s averaging {ypg:.0f} yards a game, more than his role usually produces, and the model expects some of it to fade.")
        else:
            key, sub = f"{r['act']:.1f} → {r['proj']:.1f}", 'PPR points a game, so far vs. projected'
            reason = why.rstrip('.') + '.' if why else ''
        flag = f" {r['flag'].rstrip('.')}." if r.get('flag') else ''
        close = ' A good time to ask what he costs.' if buy else ' Sell only if the offer pays for what he’s done so far.'
        return key, sub, f"{first} is averaging {r['act']:.1f} PPR points a game, and the model projects {r['proj']:.1f} the rest of the way. {reason}{flag}{close}"

    USED.update(r['name'] for r in buy + sell)
    M.BUY = [(r['name'], *text(r, True)) for r in buy]
    M.SELL = [(r['name'], *text(r, False)) for r in sell]
    cap = (f"Fantasy trade targets for Week {cw} 📈📉 {len(buy)} players our model expects to score more the rest of the way, and "
           f"{len(sell)} it expects to cool off. Who are you buying? Full rankings: link in bio\n{TAGS} #buylow #sellhigh #fantasytrade")
    return M.render, cap, [r['name'] for r in buy + sell]


def set_waiver(Wv, waiv, W, cw, trending):
    cut = {'QB': 12, 'RB': 24, 'WR': 30, 'TE': 10} if trending is None else {'QB': 6, 'RB': 12, 'WR': 15, 'TE': 5}
    starter = {'QB': 15, 'RB': 30, 'WR': 40, 'TE': 12}
    risers = {r['id'] for r in waiv.get('risers', [])}
    cands = []
    for r in waiv['ros']:
        w, pos = r.get('wk'), r['pos']
        if not w or not r.get('rk') or r['rk'] <= cut[pos] or INJ.search(w.get('flag') or '') or r['name'] in USED: continue
        adds = trending.get((norm(r['name']), r['team'])) if trending is not None else None
        if trending is not None and not adds: continue
        if trending is None and r['id'] not in risers: continue
        cands.append(dict(r, adds=adds))
    cands.sort(key=lambda r: -(r['pg'] + (0.5 * r['wk']['pts'] if r.get('wk') else 0)))
    picks = pick_n(cands, 6, {'QB': 2, 'TE': 1, 'RB': 2, 'WR': 3})
    if len(picks) < 3: raise RuntimeError(f'only {len(picks)} candidates')
    out = []
    for r in picks:
        first, pos = r['name'].split(' ')[0], r['pos']
        key, sub, use = usage(W, r['id'], pos, first)
        verdict = ('QB streamer' if pos == 'QB' and r['rk'] > 10 else 'Add now') if r['rk'] <= starter[pos] else 'Depth add'
        why = (f"{use} The model projects {r['wk']['pts']:.1f} points this week and {r['pg']:.1f} a game the rest of the way, the {pos}{r['rk']}."
               + (f" He was added in {r['adds']:,} Sleeper leagues in the last two days." if r.get('adds') else ''))
        label = (f"{r['adds'] / 1000:.1f}k adds" if r['adds'] >= 1000 else f"{r['adds']} adds") if r.get('adds') else 'Usage riser'
        out.append((r['name'], label, verdict, key or f"{r['pg']:.1f} pts a game", sub or 'rest of season', why))
    Wv.PICKS = out
    USED.update(p[0] for p in out)
    if trending is not None:
        Wv.FOOT_PICK = 'adds: Sleeper trending, last 48 hours'
        Wv.FOOT_COVER = f'Adds in Sleeper leagues, last 48 hours · Week {cw}'
        Wv.END_NOTE = 'Adds from Sleeper’s trending list and changing fast.'
    else:
        Wv.FOOT_PICK = 'usage risers on our site'
        Wv.FOOT_COVER = f'Usage risers · Week {cw}'
        Wv.END_NOTE = 'Players picked from our usage risers; check your league’s waiver wire.'
    cap = (f"Week {cw} waiver wire 🏈 Players getting added right now, and what our model projects for each one. Who are you grabbing? "
           f"Full rankings: link in bio\n{TAGS} #waiverwire #week{cw}")
    return Wv.render, cap, [p[0] for p in out]


def set_rankings(RK, cw):
    cap = (f"Week {cw} fantasy rankings 🏈 Our model’s top projected players at every position for Sunday and Monday. Who’s your QB1? "
           f"Full rankings: link in bio\n{TAGS} #fantasyrankings #week{cw}")
    return RK.render, cap, [f"{p}1 {RK.TOP[p][0]['name']}" for p, _, _ in RK.POSITIONS if RK.TOP[p]]


def set_startsit(SS, W, cw, played):
    import pandas as pd
    wk = [r for r in SS.WK if r['game'] not in played and not INJ.search(r.get('flag') or '')]
    gp = W.groupby('player_id').size()
    avg = SS.SEASON
    srank = {}
    for pos in ('QB', 'RB', 'WR', 'TE'):
        ids = [r['id'] for r in SS.WK if r['pos'] == pos and gp.get(r['id'], 0) >= 4 and r['id'] in avg.index]
        for i, pid in enumerate(sorted(ids, key=lambda x: -avg[x])): srank[pid] = i + 1
    band = {'QB': (8, 18), 'RB': (13, 30), 'WR': (15, 40), 'TE': (6, 15)}
    top = {'QB': 14, 'RB': 24, 'WR': 30, 'TE': 10}

    def frk(r):
        try: return int(SS.FRK.loc[r['opp'], r['pos']])
        except Exception: return 16
    pool = [r for r in wk if r['id'] in srank and r['name'] not in USED]
    for loose in (0, 6, 99):
        start = [r for r in pool if band[r['pos']][0] <= SS.RANK[r['id']] <= band[r['pos']][1] and r['pts'] - avg[r['id']] >= 2 and frk(r) <= 12 + loose]
        sit = [r for r in pool if srank[r['id']] <= top[r['pos']] and SS.RANK[r['id']] - srank[r['id']] >= 6 and avg[r['id']] - r['pts'] >= 2.5
               and frk(r) >= 20 - loose]
        start = pick_n(sorted(start, key=lambda r: -(r['pts'] - avg[r['id']])), 3, {'QB': 1, 'TE': 1, 'RB': 1, 'WR': 2})
        sit = pick_n(sorted(sit, key=lambda r: -(avg[r['id']] - r['pts'])), 3, {'QB': 1, 'TE': 1, 'RB': 1, 'WR': 2})
        if len(start) >= 3 and len(sit) >= 3: break
    if len(start) < 2 or len(sit) < 2: raise RuntimeError(f'not enough players ({len(start)} start, {len(sit)} sit)')

    def why(r, s):
        first = r['name'].split(' ')[0]
        home = r['game'].endswith('_' + r['team'])
        where = ('at home against the ' if home else 'at ') + SS.NICK[r['opp']]
        _, _, use = usage(W, r['id'], r['pos'], first)
        if s: return f"The model projects {r['pts']:.1f} points {where}, up from his {avg[r['id']]:.1f} average: the {r['pos']}{SS.RANK[r['id']]} this week. {use}"
        return (f"The model projects only {r['pts']:.1f} points {where}, below his {avg[r['id']]:.1f} average: the {r['pos']}{SS.RANK[r['id']]} this week. "
                f"{use} Start him only if your other options are thin.")
    SS.START = [(r['name'], why(r, True)) for r in start]
    SS.SIT = [(r['name'], why(r, False)) for r in sit]
    cap = (f"Week {cw} start ’em / sit ’em 🏈 Players our model projects well above or below their usual numbers this week, and the matchups "
           f"behind it. Who’s in your lineup? Full rankings: link in bio\n{TAGS} #startsit #week{cw}")
    return SS.render, cap, [n for n, _ in SS.START + SS.SIT]


SLOTS = {'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday', 'thu': 'Thursday', 'fri': 'Friday', 'sat': 'Saturday', 'sun': 'Sunday'}
WHEN = {'mon': 'X card around noon, TikTok at 7 PM ET.',
        'tue': 'Substack in the morning, X card + thread around 1 PM, TikTok carousels at 7 PM ET (one or both).',
        'wed': 'X card around 6 PM, TikTok at 7 PM ET. Post one spotlight (the lead is marked) or both.',
        'thu': 'X card and the TikTok fantasy preview between 5 and 7 PM ET, ahead of Thursday night’s kickoff.',
        'fri': 'X picks card around 5 PM, TikTok rankings at 7 PM ET.',
        'sat': 'TikTok start / sit and the X edge card around 11 AM ET, before lineups lock.',
        'sun': 'Substack as soon as the pack lands (around 11:30 AM), X card and TikTok lineup check before 1 PM ET.'}
COLLAB_PACK, COLLAB_SUB = f'{ROOT}/collab/social-pack', f'{ROOT}/collab/substack'


def x_len(t):
    """X's count: links are 23 characters, emoji count double."""
    t = re.sub(r'https?://\S+', 'x' * 23, t)
    return sum(2 if ord(c) >= 0x1F000 else 1 for c in t)


def tiktok_set(key, build):
    """One of the carousel builders above, rendered into tiktok-<key>/."""
    d = os.path.join(OUT, 'tiktok-' + key)
    render, cap, who = build()
    meas, slides = render(d)
    return {'key': key, 'kind': 'tiktok', 'name': key, 'png': sorted(glob.glob(os.path.join(d, '*.png'))), 'caption': cap,
            'slides': slides, 'meas': meas, 'who': who}


def seeds_fn():
    cache = {}
    def get():
        if 'v' not in cache:
            try:
                r = subprocess.run(['node', f'{ROOT}/social/seeds.js', 'now'], capture_output=True, text=True, timeout=120)
                cache['v'] = json.loads(r.stdout) if r.returncode == 0 else None
                if r.returncode: print('seeds.js failed:', (r.stderr or '')[-300:])
            except Exception as ex:
                print('seeds.js unavailable:', type(ex).__name__, ex); cache['v'] = None
        return cache['v']
    return get


def build_slot(slot, ctx):
    """The slot's assets, plus a list of what couldn't be built (the rest still ships)."""
    import slots as SL
    A, errors = [], []

    def attempt(label, fn):
        try:
            r = fn()
            A.extend(r if isinstance(r, list) else [r])
        except Exception as ex:
            traceback.print_exc()
            errors.append(f'{label}: {type(ex).__name__}: {ex}')
    cw = ctx['cw']
    if slot == 'mon':
        attempt('Impact Top 5 & Bottom 5', lambda: SL.monday(ctx, OUT))
    elif slot == 'tue':
        import make_slides as M
        mkt, waiv = export_site()
        trending = sleeper_trending()
        W = M.W
        attempt('buy low / sell high carousel', lambda: tiktok_set('buy-sell', lambda: set_buysell(M, mkt, W, cw)))
        Wv = __import__('make_waiver')
        attempt('waiver carousel', lambda: tiktok_set('waiver', lambda: set_waiver(Wv, waiv, W, cw, trending)))
        info = {r['name']: r for r in mkt}
        info.update({r['name']: r for r in waiv.get('ros', [])})
        waiver, buy, sell = getattr(Wv, 'PICKS', []), getattr(M, 'BUY', []), getattr(M, 'SELL', [])
        if not any(a['key'] == 'buy-sell' for a in A): buy, sell = [], []
        if not any(a['key'] == 'waiver' for a in A): waiver = []

        def text():
            thread, md = SL.tuesday_text(ctx, waiver, buy, sell, info)
            return [{'key': 'x-thread', 'kind': 'text', 'name': 'x_thread', 'text': thread},
                    {'key': 'substack', 'kind': 'substack', 'name': f'tuesday-week-{cw:02d}', 'text': md}]
        attempt('X thread + Tuesday Substack draft', text)

        def card():
            a = SL.tuesday_card(ctx, OUT, waiver, buy, sell, info)
            thread = next((x['text'] for x in A if x['key'] == 'x-thread'), '')
            a['caption'] = (re.split(r'\n\n(?=\d+/ )', thread)[0] if thread else
                            f"Week {cw} fantasy moves 🧵 Waiver targets, buy low and sell high from the Pocket Protector model: {SITE}#fantasy")
            a['note'] = 'Post this image with post 1 of the thread (x/x_thread.txt), then reply with posts 2–5.'
            return a
        attempt('fantasy moves X card', card)
    elif slot == 'wed':
        attempt('Injury impact + Playoff Machine spotlights', lambda: SL.wednesday(ctx, OUT))
    elif slot == 'thu':
        attempt('Thursday-night cards', lambda: SL.thursday(ctx, OUT))
    elif slot == 'fri':
        attempt('picks card', lambda: SL.friday_picks(ctx, OUT))
        attempt('rankings carousel', lambda: tiktok_set('rankings', lambda: set_rankings(__import__('make_rankings'), cw)))
    elif slot == 'sat':
        import make_slides as M
        attempt('start / sit carousel', lambda: tiktok_set('start-sit', lambda: set_startsit(__import__('make_startsit'), M.W, cw, ctx['played'])))
        attempt('model edge picks card', lambda: SL.saturday_edges(ctx, OUT))
    elif slot == 'sun':
        attempt('Sunday cards + Substack draft', lambda: SL.sunday(ctx, OUT))
    return A, errors


def write_slot(slot, cw, A, errors):
    """Captions next to their images, checks, the manifest; text copies under collab/."""
    from render import text_of
    stamp = NOW.strftime('%Y-%m-%d')
    rep = [f'# Social pack: {SLOTS[slot]}, Week {cw} ({NOW.strftime("%a %b %-d, %-I:%M %p ET")})', '',
           f'**When to post:** {WHEN[slot]}', '',
           'Drafts built from the site’s numbers by social/pack.py. Every sentence is filled in from real stats, but read each piece before posting.', '']
    texts = {}   # file name -> text, copied to collab/social-pack
    for a in A:
        probs = []
        if a['kind'] == 'x':
            path = a['png'][0][:-4] + '.txt'
            open(path, 'w').write(a['caption'] + '\n')
            texts[os.path.basename(path)] = a['caption']
            if x_len(a['caption']) > 280: probs.append(f"caption is {x_len(a['caption'])} characters on X (limit 280)")
        elif a['kind'] == 'tiktok':
            d = os.path.dirname(a['png'][0]) if a['png'] else os.path.join(OUT, 'tiktok-' + a['key'])
            open(os.path.join(d, 'caption.txt'), 'w').write(a['caption'] + '\n')
            texts[f"tiktok-{a['key']}-caption.txt"] = a['caption']
            probs = check_tiktok(a['key'], text_of(a['slides']), a['caption'], a['meas'])
            if probs:
                os.rename(d, os.path.join(OUT, 'CHECK-tiktok-' + a['key']))
        elif a['kind'] == 'text':
            os.makedirs(os.path.join(OUT, 'x'), exist_ok=True)
            open(os.path.join(OUT, 'x', a['name'] + '.txt'), 'w').write(a['text'] + '\n')
            texts[a['name'] + '.txt'] = a['text']
            posts = [p for p in re.split(r'\n\n(?=\d+/ )', a['text'])] if a['key'] == 'x-thread' else [a['text']]
            probs = [f'post {i + 1} is {x_len(p)} characters on X (limit 280)' for i, p in enumerate(posts) if x_len(p) > 280]
        elif a['kind'] == 'substack':
            os.makedirs(os.path.join(OUT, 'substack'), exist_ok=True)
            open(os.path.join(OUT, 'substack', a['name'] + '.md'), 'w').write(a['text'])
            os.makedirs(COLLAB_SUB, exist_ok=True)
            open(os.path.join(COLLAB_SUB, a['name'] + '.md'), 'w').write(a['text'])
            texts[a['name'] + '.md'] = a['text']
        a['problems'] = probs
        print(a['key'], a['kind'], 'PROBLEMS: ' + '; '.join(probs) if probs else 'ok')
    for a in A:
        label = {'x': 'X card', 'tiktok': 'TikTok', 'text': 'X text', 'substack': 'Substack draft'}[a['kind']]
        rep += [f"## {label}: {a['name']}" + (' (lead with this)' if a.get('lead') else '') + (' ⚠️' if a['problems'] else ''), '']
        if a.get('note'): rep += [a['note'], '']
        if a.get('png'): rep += [f"{len(a['png'])} image{'s' if len(a['png']) > 1 else ''}: " + ', '.join(os.path.relpath(p, OUT) for p in a['png'])
                                 + (f" · {', '.join(a['who'])}" if a.get('who') else ''), '']
        rep += [f'- ⚠️ {p}' for p in a['problems']] + ([''] if a['problems'] else [])
        if a['kind'] in ('x', 'tiktok'): rep += ['Caption:', '', '```', a['caption'], '```', '']
        elif a['kind'] == 'text': rep += ['```', a['text'], '```', '']
        else: rep += [f"In collab/substack/{a['name']}.md, ready to paste into Substack.", '']
    if errors: rep += ['## Not built', ''] + [f'- ⚠️ {x}' for x in errors] + ['']
    if not A and not errors: rep += ['Nothing to build for this slot.', '']
    text = '\n'.join(rep)
    open(os.path.join(OUT, 'README.md'), 'w').write(text + '\n')
    # committed copies of the words (images stay in the Actions artifact)
    d = os.path.join(COLLAB_PACK, f'{stamp}-{slot}')
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    open(os.path.join(d, 'README.md'), 'w').write(text + f'\n\nImages: Actions tab → this run → Artifacts → social-pack-{slot}.\n')
    for fn, t in texts.items(): open(os.path.join(d, fn), 'w').write(t.rstrip('\n') + '\n')
    cutoff = (NOW - datetime.timedelta(days=35)).strftime('%Y-%m-%d')   # keep five weeks of drafts
    for old in glob.glob(os.path.join(COLLAB_PACK, '20??-??-??-*')):
        if os.path.basename(old)[:10] < cutoff: shutil.rmtree(old, ignore_errors=True)
    os.makedirs(f'{ROOT}/collab/social', exist_ok=True)
    open(f'{ROOT}/collab/social/latest.md', 'w').write(text.replace('# Social pack:', '# Latest social pack:', 1) +
        f'\nThe images are in the GitHub Actions run (Actions tab → the "Update site" run → Artifacts → social-pack-{slot}).\n')
    return text


def main():
    import argparse
    ap = argparse.ArgumentParser(description='Build one day of the social pack.')
    ap.add_argument('--slot', default=os.environ.get('PP_SOCIAL_SLOT') or 'sat', choices=[*SLOTS, 'auto'])
    slot = ap.parse_args().slot
    if slot == 'auto':
        slot = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'][NOW.weekday()]
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    S = json.load(open(f'{ROOT}/data/site_data.json'))
    cw = int(S.get('cw') or min(g['wk'] for g in S['games'] if g['hs'] is None))
    os.environ['PP_WEEK'] = str(cw)
    played = {g['id'] for g in S['games'] if g['wk'] == cw and (g['hs'] is not None or
              datetime.datetime.strptime(f"{g['day']} {g['time'] or '13:00'}", '%Y-%m-%d %H:%M').replace(tzinfo=ET) <= NOW)}
    os.environ['PP_EXCLUDE'] = ','.join(sorted(played))
    load = lambda f, d: json.load(open(f'{ROOT}/data/{f}')) if os.path.exists(f'{ROOT}/data/{f}') else d
    ctx = {'S': S, 'news': load('news.json', {}), 'INJ': load('injury_impact.json', {}), 'IMP': load('player_impact.json', {}),
           'site': SITE, 'cw': cw, 'now': NOW, 'played': played, 'seeds': seeds_fn()}
    print(f'social pack: {SLOTS[slot]}, Week {cw}')
    A, errors = build_slot(slot, ctx)
    write_slot(slot, cw, A, errors)
    print(f"social pack {slot}: {len(A)} pieces, {sum(len(a.get('png') or []) for a in A)} images"
          + (f", {len(errors)} not built" if errors else '') + f' → {OUT}')
    if not A: sys.exit(1)


if __name__ == '__main__':
    main()
