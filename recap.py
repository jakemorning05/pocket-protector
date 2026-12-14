"""League Recap page: docs/recap/ (index.html, players.json, proj.json, demo.json).

The page itself runs in the visitor's browser against Sleeper's public API. This script only writes:
  docs/recap/index.html    the page (src/recap.js + src/recap.css inside the site's header and footer)
  docs/recap/players.json  Sleeper id -> [name, position, team] from data/sleeper_players.json (pipeline/sleeper_players.py)
  docs/recap/proj.json     the model's projected stat lines for this week and next, keyed by Sleeper id (from data/fantasy.json)
  docs/recap/demo.json     a made-up 10-team league built from real players, for the "See a demo league" button

Sleeper's API is free for non-commercial use, so the recap page carries no partner links or ads.
Run on its own: python3 recap.py  (build_site.py also calls build()).
"""
import os, json, html, random, re, unicodedata

B = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(B, *a)
esc = html.escape
SEASON = '2026'   # moves with the rest of the repo each season (see README, "Next season")
STATS = ('pass_yds', 'pass_td', 'int', 'rush_yds', 'rush_td', 'rec', 'rec_yds', 'rec_td')


def _load(*a, default=None):
    try:
        return json.load(open(P(*a), encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        return default


def _key(name, team=''):
    n = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', n)
    return re.sub(r'[^a-z]', '', n) + '|' + (team or '')


def player_map():
    """data/sleeper_players.json -> {sleeper_id: [name, pos, team]} and a gsis/name index for joining projections."""
    sp = (_load('data', 'sleeper_players.json', default={}) or {}).get('p', {})
    by_gsis, by_name = {}, {}
    for sid, (name, pos, team, gsis) in sp.items():
        if gsis:
            by_gsis[gsis] = sid
        by_name.setdefault(_key(name, team), sid)
    return {sid: v[:3] for sid, v in sp.items()}, by_gsis, by_name


def projections(by_gsis, by_name):
    """The model's projected stat lines for each week in data/fantasy.json, keyed by Sleeper id. Players ruled out are left off."""
    fan = _load('data', 'fantasy.json', default={}) or {}
    outs = set((_load('data', 'news.json', default={}) or {}).get('outs', []))
    weeks, missed = {}, 0
    for g in fan.get('games', []):
        if g.get('name') in outs:
            continue
        sid = by_gsis.get(g.get('id')) or by_name.get(_key(g.get('name', ''), g.get('team', '')))
        if not sid:
            missed += 1
            continue
        weeks.setdefault(str(g['wk']), {})[sid] = [round(g.get(k) or 0, 2) for k in STATS]
    return {'season': SEASON, 'weeks': weeks}, missed


def ppr(r):
    return ((r.get('pass_yds') or 0) / 25 + 4 * (r.get('pass_td') or 0) - 2 * (r.get('int') or 0) + (r.get('rush_yds') or 0) / 10
            + 6 * (r.get('rush_td') or 0) + (r.get('rec_yds') or 0) / 10 + 6 * (r.get('rec_td') or 0) + (r.get('rec') or 0))


DEMO_TEAMS = ['Pocket Aces', 'Mahomes Alone', 'Bijan Mustard', 'Hurts Donut', 'Waddle Waddle',
              'Kittle Mermaid', 'Lamb Chops', 'The Chubb Club', 'Taco Tuesday', 'Bench Mob']
DEMO_POS = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'FLEX', 'DEF', 'BN', 'BN', 'BN', 'BN', 'BN', 'BN']


def demo_week():
    """The demo league's current week: the week the model projects the most players for (the coming week), so the demo's
    start/sit always has a full slate. Falls back to 14."""
    n = {}
    for g in (_load('data', 'fantasy.json', default={}) or {}).get('games', []):
        n[g['wk']] = n.get(g['wk'], 0) + 1
    return max(n, key=lambda w: (n[w], -w)) if n else 14


def demo_league(cur_wk=None):
    """A made-up 10-team PPR league in the exact shapes Sleeper's API returns, built from real players' season averages.
    Weeks before cur_wk are final; cur_wk is half played. Same output every run (fixed random seed)."""
    import gamepages
    cur_wk = cur_wk or demo_week()
    rnd = random.Random(2026)
    fan = _load('data', 'fantasy.json', default={}) or {}
    season, games = fan.get('season', {}), fan.get('games', [])
    info = {}
    for g in games:
        info.setdefault(g['id'], (g['name'], g['pos'], g['team']))
    pool = []
    for gid, (name, pos, team) in info.items():
        s = season.get(gid) or {}
        if (s.get('g') or 0) >= 4:
            pool.append((gid, pos, ppr(s) / s['g']))
    pool.sort(key=lambda x: -x[2])
    players = {gid: [n, p, t] for gid, (n, p, t) in info.items()}
    defs = sorted(gamepages.NAMES)
    for t in defs:
        players[t] = [f'{gamepages.NAMES[t][1]} D/ST', 'DEF', t]
    # snake draft: fill starters first, then the best left
    need = {'QB': 1, 'RB': 2, 'WR': 2, 'TE': 1}
    teams = [{'players': [], 'cnt': {}} for _ in DEMO_TEAMS]
    avg = {gid: a for gid, _, a in pool}
    left = pool[:]
    for rd in range(14):
        order = range(10) if rd % 2 == 0 else range(9, -1, -1)
        for i in order:
            t = teams[i]
            pick = next((x for x in left if t['cnt'].get(x[1], 0) < need.get(x[1], 0)), None)
            if pick is None or rd >= 8:
                pick = next((x for x in left if t['cnt'].get(x[1], 0) < {'QB': 2, 'TE': 2}.get(x[1], 5)), left[0])
            left.remove(pick)
            t['players'].append(pick[0]); t['cnt'][pick[1]] = t['cnt'].get(pick[1], 0) + 1
    rnd.shuffle(defs)
    for i, t in enumerate(teams):
        t['players'].append(defs[i]); avg[defs[i]] = 7.5
    pos = lambda pid: players[pid][1]

    def lineup(pids, sloppy):
        ranked = sorted(pids, key=lambda p: -(avg[p] * (rnd.uniform(0.55, 1.45) if sloppy else 1)))
        out, used = [], set()
        for slot in DEMO_POS:
            if slot == 'BN':
                continue
            ok = ['RB', 'WR', 'TE'] if slot == 'FLEX' else [slot]
            p = next((x for x in ranked if x not in used and pos(x) in ok), None)
            if p:
                used.add(p); out.append(p)
        return out

    sched = list(range(10))
    weeks = {}
    for wk in range(1, cur_wk + 1):
        pairs = [(sched[i], sched[9 - i]) for i in range(5)]
        sched = [sched[0]] + [sched[-1]] + sched[1:-1]   # round robin
        rows = []
        for m, (a, b) in enumerate(pairs, 1):
            for rid0 in (a, b):
                t = teams[rid0]
                starters = lineup(t['players'], sloppy=True)
                pp = {}
                for p in t['players']:
                    if wk == cur_wk and rnd.random() < 0.55:
                        continue   # this week's game hasn't been played yet
                    if pos(p) == 'DEF':
                        pts = max(-4, round(rnd.gauss(7.5, 5)))
                    else:
                        pts = max(0.0, avg[p] * rnd.lognormvariate(0, 0.55) - rnd.uniform(0, 2))
                        if rnd.random() < 0.06:
                            pts = 0.0   # a dud or a surprise inactive
                    pp[p] = round(pts, 2)
                rows.append({'roster_id': rid0 + 1, 'matchup_id': m, 'starters': starters, 'players': t['players'],
                             'players_points': pp, 'points': round(sum(pp.get(s, 0) for s in starters), 2)})
        weeks[str(wk)] = rows
    users, rosters = [], []
    for i, name in enumerate(DEMO_TEAMS):
        rid, uid = i + 1, f'demo{i + 1}'
        w = l = 0; pf = pa = 0.0
        for wk in range(1, cur_wk):
            rows = weeks[str(wk)]
            me = next(r for r in rows if r['roster_id'] == rid)
            op = next(r for r in rows if r['matchup_id'] == me['matchup_id'] and r['roster_id'] != rid)
            pf += me['points']; pa += op['points']
            w += me['points'] > op['points']; l += me['points'] < op['points']
        users.append({'user_id': uid, 'display_name': 'you' if i == 0 else name.lower().replace(' ', ''), 'metadata': {'team_name': name}})
        rosters.append({'roster_id': rid, 'owner_id': uid, 'players': teams[i]['players'], 'starters': lineup(teams[i]['players'], sloppy=True),
                        'reserve': [], 'settings': {'wins': w, 'losses': l, 'ties': 0, 'fpts': round(pf * 100) // 100, 'fpts_decimal': round(pf * 100) % 100,
                                                    'fpts_against': round(pa * 100) // 100, 'fpts_against_decimal': round(pa * 100) % 100}})
    proj = {'season': SEASON, 'weeks': {}}
    for g in games:
        if g['id'] in players:
            proj['weeks'].setdefault(str(g['wk']), {})[g['id']] = [round(g.get(k) or 0, 2) for k in STATS]
    league = {'league_id': 'demo', 'name': 'Demo League', 'total_rosters': 10, 'status': 'in_season', 'season': SEASON,
              'roster_positions': DEMO_POS, 'settings': {'playoff_week_start': 15},
              'scoring_settings': {'pass_yd': 0.04, 'pass_td': 4, 'pass_int': -2, 'rush_yd': 0.1, 'rush_td': 6, 'rec': 1, 'rec_yd': 0.1, 'rec_td': 6}}
    return {'user': {'user_id': 'demo1', 'username': 'demo', 'display_name': 'you'}, 'leagues': [league], 'users': users,
            'rosters': rosters, 'matchups': weeks, 'state': {'week': cur_wk, 'season': SEASON, 'season_type': 'regular'},
            'players': players, 'proj': proj, 'bracket': []}


LOGO_SVG = None


def page(site_url, analytics, cfg, preview=False):
    import gamepages
    css = open(P('src', 'recap.css'), encoding='utf-8').read()
    js = open(P('src', 'recap.js'), encoding='utf-8').read()
    title = 'Sleeper League Recap, Start/Sit and Fantasy Wrapped | Pocket Protector'
    desc = ('Type your Sleeper username for a free weekly league recap, start/sit calls from the Pocket Protector model, '
            'power rankings with luck, and a shareable season Fantasy Wrapped card.')
    url = site_url + 'recap/'
    sitecss = ('<style>' + open(P('src', 'style.css.html'), encoding='utf-8').read().replace('<style>', '').replace('</style>', '')
               + gamepages.EXTRA_CSS + '</style>') if preview else '<link rel="stylesheet" href="../games/site.css">'
    home = site_url if preview else '../'
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Pocket Protector League Recap',
                     'url': url, 'applicationCategory': 'SportsApplication', 'operatingSystem': 'Any', 'description': desc,
                     'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'}}, ensure_ascii=False)
    cfg_js = json.dumps(cfg, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    search = ('<meta name="claude:search" content="Preview of the Pocket Protector league recap page for Sleeper fantasy football leagues. '
              'A demo league shows a weekly recap with awards, start/sit calls, power rankings and a shareable season Wrapped card, '
              'in a dark app style with a yellow accent.">\n') if preview else ''
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
{search}<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:site_name" content="Pocket Protector">
<meta property="og:title" content="Free Sleeper league recaps and Fantasy Wrapped">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site_url}share.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{site_url}share.png">
<link rel="apple-touch-icon" href="{home}apple-touch-icon.png">
<meta name="theme-color" content="#11162A">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap">
{sitecss}
<style>{css}</style>
<script type="application/ld+json">{ld}</script>
</head>
<body>
<header class="top"><div class="wrap"><div class="brand"><a class="logo" href="{home}" aria-label="Pocket Protector home">{gamepages.LOGO}<span class="brandname">Pocket <span>Protector</span></span></a>
<nav class="pagenav"><a href="{home}#fantasy">Fantasy</a><a href="{home}#pools">Pools</a><a href="{home}#week">All games</a></nav></div></div></header>
<main class="wrap recap">
<section id="rc-start" class="hero">
  <p class="label">Free for Sleeper leagues</p>
  <h1>Your league's week, recapped</h1>
  <p>Type your Sleeper username. You get a recap to drop in the group chat, start/sit calls from our model, power rankings that show who's been lucky, and your season Wrapped card.</p>
  <form id="rc-form" class="rc-form"><input id="rc-user" name="u" autocomplete="username" autocapitalize="off" spellcheck="false" placeholder="Sleeper username" aria-label="Sleeper username"><button class="btn primary" type="submit">Get my recap</button></form>
  <p><button class="btn ghost small" id="rc-demo" type="button">See a demo league</button></p>
  <p id="rc-status" role="status" hidden></p>
  <div id="rc-leagues" hidden></div>
  <div class="rc-feats">
    <div><b>Weekly recap</b><span class="muted small">Top dog, blowout, nail-biter, bench blunder and more, ready to paste.</span></div>
    <div><b>Start/sit</b><span class="muted small">Your best lineup by the model's projections, scored with your league's settings.</span></div>
    <div><b>Power rankings</b><span class="muted small">All-play records show who's good and who's just lucky.</span></div>
    <div><b>Fantasy Wrapped</b><span class="muted small">Your season on one card: record, MVP, worst week, nemesis.</span></div>
  </div>
  <p class="muted rc-fine">Sleeper leagues only for now. Uses Sleeper's public data, so there's no sign-in and nothing is saved. Not affiliated with Sleeper.</p>
</section>
<section id="rc-out" hidden>
  <div class="rc-top"><div><h2 id="rc-lname"></h2><span class="muted small" id="rc-lmeta"></span></div><button class="btn small ghost" id="rc-back" type="button">Change league</button></div>
  <div class="rc-tabs" role="tablist"><button data-tab="recap" role="tab">Recap</button><button data-tab="team" role="tab">Start/sit</button><button data-tab="power" role="tab">Power rankings</button><button data-tab="wrapped" role="tab">Wrapped</button></div>
  <p id="rc-weekrow"><select id="rc-week" aria-label="Week"></select></p>
  <div class="rc-pane" id="pane-recap"></div>
  <div class="rc-pane" id="pane-team" hidden></div>
  <div class="rc-pane" id="pane-power" hidden></div>
  <div class="rc-pane" id="pane-wrapped" hidden></div>
</section>
<p class="notice">Projections are estimates. <a href="{home}#about">About the model</a></p>
<footer class="foot"><span>Pocket Protector · NFL picks, pools and fantasy by the numbers</span><span>League data: Sleeper · Not affiliated with Sleeper or the NFL · <a href="{home}privacy.html">Privacy</a> · <a href="{home}terms.html">Terms</a></span></footer>
</main>
<script>window.PP_RECAP={cfg_js};</script>
<script>{js}</script>
{analytics}
</body>
</html>
'''


def build(site_url, analytics=''):
    out = P('docs', 'recap'); os.makedirs(out, exist_ok=True)
    pmap, by_gsis, by_name = player_map()
    proj, missed = projections(by_gsis, by_name)
    dump = lambda name, v: json.dump(v, open(os.path.join(out, name), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    if pmap:   # keep the last players.json if the Sleeper list is missing; the page falls back to Sleeper's own list
        dump('players.json', {'p': pmap})
    dump('proj.json', proj)
    dump('demo.json', demo_league())
    cfg = {'season': SEASON, 'site': site_url, 'players': 'players.json', 'proj': 'proj.json', 'demo': 'demo.json'}
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page(site_url, analytics, cfg))
    return {'players': len(pmap), 'proj': sum(len(v) for v in proj['weeks'].values()), 'missed': missed}


def preview(site_url, path):
    """One self-contained file (demo league inside) for a preview outside the site."""
    cfg = {'season': SEASON, 'site': site_url, 'players': '', 'proj': '', 'demo': '', 'demoData': demo_league(), 'autoDemo': True}
    open(path, 'w', encoding='utf-8').write(page(site_url, '', cfg, preview=True))


if __name__ == '__main__':
    import sys
    site = 'https://pocketprotector.live/'
    if len(sys.argv) > 2 and sys.argv[1] == '--preview':
        preview(site, sys.argv[2]); print('preview written to', sys.argv[2])
    else:
        print(build(site))
