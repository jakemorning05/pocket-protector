"""Saturday social pack: every slideshow and X card for the week, rendered from the freshly built site, with captions.

Run after scripts/update.sh (the GitHub Action does this on Saturday mornings and uploads social/pack/out as an artifact):
    python3 social/pack.py
TikTok sets (1080x1920): buy low / sell high, waiver adds, start / sit, rankings. X cards (1080x1350): the week's picks,
recaps of games already final this week, previews of the prime-time games still ahead.

The hand-made scripts in social/tiktok and social/x pick players and write the sentences by hand; here the lists come from
the site's own numbers (buy/sell list, usage risers, projections, matchups) and the sentences are filled in from real stats,
so the pack is a ready-to-review draft. TikTok rules (social/tiktok/README.md) are checked automatically: no web address and
no betting words on slides or captions, and text kept out of the bottom 320 px / right 140 px. A set that fails is kept but
its folder starts with CHECK- and the reason is in the manifest (README.md in the pack, copied to collab/social/latest.md).
"""
import os, sys, re, json, glob, shutil, datetime, subprocess, traceback, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TT, XD = f'{ROOT}/social/tiktok', f'{ROOT}/social/x'
sys.path.insert(0, TT)
OUT = os.environ.get('PP_PACK_OUT') or f'{ROOT}/social/pack/out'
def _site_url():
    """Same rule as build_site.py: the custom domain in site_config.json (or docs/CNAME), else the GitHub Pages address."""
    try:
        dom = (json.load(open(f'{ROOT}/site_config.json')).get('custom_domain') or '').strip().lower()
    except Exception:
        dom = ''
    dom = dom.removeprefix('https://').removeprefix('http://').strip('/')
    if not dom and os.path.exists(f'{ROOT}/docs/CNAME'):
        dom = open(f'{ROOT}/docs/CNAME').read().strip()
    return f'https://{dom}/' if dom else 'https://jakemorning05.github.io/pocket-protector/'


SITE = _site_url()
ET = ZoneInfo('America/New_York')
NOW = datetime.datetime.now(ET)
TIKTOK_BAN = re.compile(r'https?://|www\.|\.(?:com|io|net|org|app)\b|github|kalshi|\bodds\b|\bbet(?:s|ting|tor)?\b|wager|parlay|'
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


def set_rankings(RK, cw):
    cap = (f"Week {cw} fantasy rankings 🏈 Our model’s top projected players at every position for Sunday and Monday. Who’s your QB1? "
           f"Full rankings: link in bio\n{TAGS} #fantasyrankings #week{cw}")
    return RK.render, cap, [f"{p}1 {RK.TOP[p][0]['name']}" for p, _, _ in RK.POSITIONS if RK.TOP[p]]


def x_cards(cw, S, news, out_dir, played_ids):
    made = []
    env = dict(os.environ, PP_X_OUT=out_dir)
    run = lambda *a: subprocess.run([sys.executable, *a], cwd=XD, env=env, capture_output=True, text=True, timeout=300)
    done = [g for g in S['games'] if g['hs'] is not None and g['hs'] != g['as']]
    won = sum((g['p'] >= 0.5) == (g['hs'] > g['as']) for g in done)
    r = run('make_picks.py', str(cw))
    if r.returncode == 0:
        made.append((f'week{cw}_picks.png', f"Week {cw} picks from the Pocket Protector model: every game, the side it likes and how sure it is. "
                     f"Season record: {won}-{len(done) - won}. Full breakdown: {SITE}"))
    else:
        made.append(('picks', 'FAILED: ' + (r.stderr or r.stdout)[-300:]))
    from teams import NICK
    for g in S['games']:
        if g['wk'] != cw: continue
        a, h = g['a'], g['h']
        if g['hs'] is not None:
            r = run('make_recap.py', g['id'])
            pick, pp = (a, 1 - g['p']) if g['p'] < 0.5 else (h, g['p'])
            right = (pick == h) == (g['hs'] > g['as'])
            fn = f"week{g['wk']}_{a.lower()}_{h.lower()}_recap.png"
            made.append((fn, f"Final: {NICK[a]} {g['as']}, {NICK[h]} {g['hs']}. The model had the {NICK[pick]} at {pp:.0%} {'✅' if right else '❌'}. "
                             f"Season: {won}-{len(done) - won}. Every pick: {SITE}") if r.returncode == 0 else (fn, 'FAILED: ' + (r.stderr or r.stdout)[-300:]))
        elif (g['time'] or '') >= '19:00' and g['id'] not in played_ids:
            notes = [f"{w['player']} ({w['status']}): {w['note']}"[:90] for w in news.get('watch', []) if w.get('game') == g['id']][:2]
            r = run('make_tnf.py', g['id'], *notes)
            pick, pp = (a, 1 - g['p']) if g['p'] < 0.5 else (h, g['p'])
            day = datetime.datetime.strptime(g['day'], '%Y-%m-%d').strftime('%A')
            fn = f"week{g['wk']}_{a.lower()}_{h.lower()}.png"
            made.append((fn, f"{day} night: {NICK[a]} at {NICK[h]}. The model likes the {NICK[pick]} ({pp:.0%}) and projects "
                             f"{round((g['tot'] - g['m']) / 2)}-{round((g['tot'] + g['m']) / 2)}. Full preview: {SITE}")
                        if r.returncode == 0 else (fn, 'FAILED: ' + (r.stderr or r.stdout)[-300:]))
    for f in glob.glob(os.path.join(out_dir, '*.html')): os.remove(f)
    return made


def main():
    stamp = NOW.strftime('%Y-%m-%d')
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    S = json.load(open(f'{ROOT}/data/site_data.json'))
    news = json.load(open(f'{ROOT}/data/news.json'))
    mkt, waiv = export_site()
    cw = int(waiv['cw'])
    os.environ['PP_WEEK'] = str(cw)
    played = {g['id'] for g in S['games'] if g['wk'] == cw and (g['hs'] is not None or
              datetime.datetime.strptime(f"{g['day']} {g['time'] or '13:00'}", '%Y-%m-%d %H:%M').replace(tzinfo=ET) <= NOW)}
    os.environ['PP_EXCLUDE'] = ','.join(sorted(played))
    import pandas as pd
    import make_slides as M
    W = M.W
    trending = sleeper_trending()
    report = [f'# Social pack: Week {cw} ({NOW.strftime("%a %b %-d, %-I:%M %p ET")})', '',
              'Drafts built from the site’s numbers by social/pack.py. Every sentence is filled in from real stats, but read each set before posting.',
              'TikTok: post the PNGs in order as a photo carousel with caption.txt. X: one card per post, caption in the matching .txt.', '']
    sets = []
    for key, build in (('tiktok-buy-sell', lambda: set_buysell(M, mkt, W, cw)),
                       ('tiktok-waiver', lambda: set_waiver(__import__('make_waiver'), waiv, W, cw, trending)),
                       ('tiktok-start-sit', lambda: set_startsit(__import__('make_startsit'), W, cw, played)),
                       ('tiktok-rankings', lambda: set_rankings(__import__('make_rankings'), cw))):
        d = os.path.join(OUT, key)
        try:
            render, cap, who = build()
            meas, slides = render(d)
            probs = check_tiktok(key, __import__('render').text_of(slides), cap, meas)
            open(os.path.join(d, 'caption.txt'), 'w').write(cap + '\n')
            if probs:
                os.rename(d, os.path.join(OUT, 'CHECK-' + key))
            sets.append((key, len(meas), cap, who, probs))
            print(key, len(meas), 'slides', 'PROBLEMS: ' + '; '.join(probs) if probs else 'ok')
        except Exception as ex:
            traceback.print_exc()
            sets.append((key, 0, '', [], [f'not built: {type(ex).__name__}: {ex}']))
            shutil.rmtree(d, ignore_errors=True)
    for key, n, cap, who, probs in sets:
        report += [f'## {key}' + (' ⚠️' if probs else ''), '', f'{n} slides' + (f": {', '.join(who)}" if who else ''), '']
        report += [f'- ⚠️ {p}' for p in probs] + ([''] if probs else [])
        if cap: report += ['Caption:', '', '```', cap, '```', '']
    xd = os.path.join(OUT, 'x')
    os.makedirs(xd, exist_ok=True)
    report += ['## X cards', '']
    for fn, cap in x_cards(cw, S, news, xd, played):
        if cap.startswith('FAILED'):
            report += [f'- {fn}: ⚠️ {cap}']; continue
        open(os.path.join(xd, fn.replace('.png', '.txt')), 'w').write(cap + '\n')
        report += [f'- **{fn}**: {cap}']
    report += ['']
    text = '\n'.join(report)
    open(os.path.join(OUT, 'README.md'), 'w').write(text + '\n')
    os.makedirs(f'{ROOT}/collab/social', exist_ok=True)
    open(f'{ROOT}/collab/social/latest.md', 'w').write(text.replace('# Social pack:', '# Latest social pack:', 1) +
        '\nThe images are in the GitHub Actions run (Actions tab → the Saturday "Update site" run → Artifacts → social-pack).\n')
    print(f'social pack: {sum(1 for s in sets if s[1])} TikTok sets, X cards in {xd}')


if __name__ == '__main__':
    main()
