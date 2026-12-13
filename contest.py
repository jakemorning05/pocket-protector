"""Beat the Model: docs/contest/ (index.html and games.json).

Pick the winner of every game for the rest of the regular season and see whether you beat the Pocket Protector model.
Picks lock at each game's kickoff. Bragging rights only: no entry fee and no prize.

  docs/contest/index.html  the page (src/contest.js + src/contest.css inside the site's header and footer)
  docs/contest/games.json  the contest's games: kickoff, the model's pick (locked at kickoff, from data/pick_log.json),
                           and the result once the game is final (from data/site_data.json)

Picks live in the visitor's browser (localStorage) unless site_config.json "contest" -> "api" is set. That is the address
of the leaderboard service in contest_api/ (a Cloudflare Worker); with it, picks are saved there too and a public
leaderboard shows. Run on its own: python3 contest.py  (build_site.py also calls build()).
"""
import os, json, html, datetime
from zoneinfo import ZoneInfo

B = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(B, *a)
esc = html.escape
ET = ZoneInfo('America/New_York')
SEASON = '2026'
FIRST_WEEK = 15   # the contest opened in Week 15 of 2026; earlier weeks are left out
LAST_WEEK = 18    # regular season only until the model predicts playoff games


def _load(*a, default=None):
    try:
        return json.load(open(P(*a), encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        return default


def kickoff(g):
    return datetime.datetime.strptime(g['day'] + ' ' + (g.get('time') or '13:00'), '%Y-%m-%d %H:%M').replace(tzinfo=ET)


def games(now=None, first=None):
    """The contest's games, earliest kickoff first. The model's pick is the locked one once a game has started."""
    now = now or datetime.datetime.now(ET)
    site = _load('data', 'site_data.json', default={}) or {}
    locks = _load('data', 'pick_log.json', default={}) or {}
    out = []
    for g in site.get('games', []):
        if not (first or FIRST_WEEK) <= g['wk'] <= LAST_WEEK:
            continue
        k = kickoff(g)
        lock = locks.get(g['id'])
        p = lock['p'] if lock and k <= now else g['p']
        done = g.get('hs') is not None and g.get('as') is not None
        win = None
        if done:
            win = g['h'] if g['hs'] > g['as'] else g['a'] if g['as'] > g['hs'] else 'TIE'
        out.append({'id': g['id'], 'wk': g['wk'], 'k': k.isoformat(), 'a': g['a'], 'h': g['h'],
                    'mp': g['h'] if p >= 0.5 else g['a'], 'pp': round(max(p, 1 - p) * 100), 'lk': bool(lock and k <= now),
                    'as': g['as'] if done else None, 'hs': g['hs'] if done else None, 'w': win})
    out.sort(key=lambda x: (x['wk'], x['k'], x['id']))
    return out


def model_record():
    """The model's straight-up record on every pick it locked this season (data/pick_log.json)."""
    w = l = 0
    wks = []
    for x in (_load('data', 'pick_log.json', default={}) or {}).values():
        if x.get('won') is True:
            w += 1
        elif x.get('won') is False:
            l += 1
        if 'wk' in x:
            wks.append(x['wk'])
    return [w, l, min(wks) if wks else 0]


def page(site_url, analytics, cfg, preview=False):
    import gamepages
    css = open(P('src', 'contest.css'), encoding='utf-8').read()
    js = open(P('src', 'contest.js'), encoding='utf-8').read()
    title = 'Beat the Model: Free NFL Pick’em Contest | Pocket Protector'
    desc = ('Pick every NFL game against the Pocket Protector computer model. Free, no sign-up: picks lock at kickoff, '
            'and you get a shareable card when you beat the model.')
    url = site_url + 'contest/'
    sitecss = ('<style>' + open(P('src', 'style.css.html'), encoding='utf-8').read().replace('<style>', '').replace('</style>', '')
               + gamepages.EXTRA_CSS + '</style>') if preview else '<link rel="stylesheet" href="../games/site.css">'
    home = site_url if preview else '../'
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Beat the Model by Pocket Protector',
                     'url': url, 'applicationCategory': 'GameApplication', 'operatingSystem': 'Any', 'description': desc,
                     'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'}}, ensure_ascii=False)
    cfg_js = json.dumps(cfg, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    search = ('<meta name="claude:search" content="Preview of Beat the Model, a free NFL pick\'em contest on Pocket Protector. '
              'Visitors pick each game\'s winner, then see the computer model\'s pick, and track their record against the model, '
              'in a dark app style with a yellow accent.">\n') if preview else ''
    nl = cfg.get('nl') or {}
    signup = (f'<a class="btn" href="{esc(nl["url"])}" target="_blank" rel="noopener">Get the email</a>') if nl.get('url') else ''
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
{search}<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:site_name" content="Pocket Protector">
<meta property="og:title" content="Can you beat the model? Free NFL pick’em">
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
<main class="wrap contest">
<section class="hero">
  <p class="label">Free pick’em · Weeks {FIRST_WEEK} to {LAST_WEEK}</p>
  <h1>Can you beat the model?</h1>
  <p>Pick the winner of every game. After each pick you see the model’s call. Picks lock at kickoff, and every week you find out who was right.</p>
  <div class="ct-score" id="ct-score"></div>
</section>
<section class="panel" id="ct-board-wrap"></section>
<section>
  <div class="ct-weeks" id="ct-weeks" role="tablist"></div>
  <p class="muted small" id="ct-weeknote"></p>
  <div class="ct-games" id="ct-games"></div>
  <div class="ct-tb" id="ct-tb"></div>
</section>
<section class="panel ct-share" id="ct-share" hidden>
  <h2>Your card</h2>
  <canvas id="ct-card" width="1080" height="1350" aria-label="Your Beat the Model card"></canvas>
  <div class="ct-acts"><button class="btn primary" id="ct-save" type="button">Save image</button><button class="btn" id="ct-sharebtn" type="button">Share</button><button class="btn ghost" id="ct-copy" type="button">Copy link</button></div>
</section>
<section class="panel nlrow"><div><b>Weekly picks in your inbox</b><span class="muted small">The model’s picks and the week’s results, free. Unsubscribe anytime.</span></div>{signup}</section>
<p class="muted rc-fine">Bragging rights only: free to play, no entry fee and no prize. Your picks are saved on this device. The model’s pick can change with injury news until kickoff, then it locks too. Ties count for nobody.</p>
<p class="notice">Picks are estimates, not betting advice. <a href="{home}#about">About the model</a></p>
<footer class="foot"><span>Pocket Protector · NFL picks, pools and fantasy by the numbers</span><span>Not affiliated with the NFL · <a href="{home}privacy.html">Privacy</a> · <a href="{home}terms.html">Terms</a></span></footer>
</main>
<script>window.PP_CONTEST={cfg_js};</script>
<script>{js}</script>
{analytics}
</body>
</html>
'''


def _cfg(site_url):
    sc = _load('site_config.json', default={}) or {}
    nl = (sc.get('newsletter') or {}).get('form_url') or (sc.get('contact') or {}).get('substack') or ''
    return {'season': SEASON, 'site': site_url, 'first': FIRST_WEEK, 'last': LAST_WEEK,
            'api': ((sc.get('contest') or {}).get('api') or '').strip().rstrip('/'), 'nl': {'url': nl.strip()}}


def build(site_url, analytics=''):
    out = P('docs', 'contest'); os.makedirs(out, exist_ok=True)
    gs = games()
    data = {'season': SEASON, 'built': datetime.datetime.now(ET).isoformat(timespec='minutes'), 'model': model_record(), 'games': gs}
    json.dump(data, open(os.path.join(out, 'games.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    cfg = {**_cfg(site_url), 'games': 'games.json'}
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page(site_url, analytics, cfg))
    return {'games': len(gs), 'final': sum(1 for g in gs if g['w'])}


def preview(site_url, path, first=13):
    """One self-contained file with the games inside, for a preview outside the site. It starts at Week 13 so a finished
    week shows, with sample picks for that week (a real visitor can't pick a game after kickoff)."""
    now = datetime.datetime.now(ET)
    gs = games(now, first)
    demo = {}
    for i, g in enumerate(x for x in gs if x['wk'] == first and x['w']):
        demo[g['id']] = g['mp'] if i % 4 else (g['h'] if g['mp'] == g['a'] else g['a'])   # agree with the model mostly, fade it now and then
    data = {'season': SEASON, 'built': now.isoformat(timespec='minutes'), 'model': model_record(), 'games': gs}
    cfg = {**_cfg(site_url), 'games': '', 'gamesData': data, 'preview': True, 'demoPicks': demo, 'startWeek': first}
    open(path, 'w', encoding='utf-8').write(page(site_url, '', cfg, preview=True))


if __name__ == '__main__':
    import sys
    site = 'https://pocketprotector.live/'
    if len(sys.argv) > 2 and sys.argv[1] == '--preview':
        preview(site, sys.argv[2]); print('preview written to', sys.argv[2])
    else:
        print(build(site))
