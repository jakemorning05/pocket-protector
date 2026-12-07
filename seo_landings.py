"""Crawlable landing pages and the homepage game list.

The interactive app lives on hash routes (/#fantasy, /#pools, …). Those are not
separate documents, so this module writes real HTML pages under docs/ and a
short list of this week’s games into the homepage. gamepages.build() calls
write_landing_pages() on every site build, so the weekly board, pick’em card
and survivor note follow the current data instead of a frozen snapshot.

Week boards already written stay on disk. The current week is rewritten every
build, and the previous week is rewritten once its file exists, so a Monday
final still lands on last week’s board after the slate rolls forward.
"""
import datetime, json, os, re
import gamepages

ET = gamepages.ET
esc = gamepages.esc
full = gamepages.full
pct = gamepages.pct
slug = gamepages.slug

# Tool pages that are not tied to one week number. A weekly board is named
# nfl-week-N-predictions.html and is listed ahead of these in the sitemap.
CORE_LANDING = [
    'fantasy-rankings.html',
    'fantasy-trade-analyzer.html',
    'fantasy-start-sit.html',
    'waiver-targets.html',
    'nfl-pickem-picks.html',
    'nfl-survivor-picks.html',
    'nfl-playoff-machine.html',
    'nfl-injury-impact.html',
    'college-football-predictions.html',
    'nfl-parlay-picks.html',
    'about.html',
]
# Static pages whose header (and 404 body) should keep pointing at the current board.
STATIC_NAV = [
    'fantasy-trade-analyzer.html',
    'nfl-playoff-machine.html',
    'college-football-predictions.html',
    'about.html',
    '404.html',
]

FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap" onload="this.onload=null;this.rel=\'stylesheet\'">\n'
    '<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap"></noscript>\n'
    '<link rel="stylesheet" href="games/site.css">\n'
)


def load_games_locks():
    site = json.load(open(gamepages.P('data', 'site_data.json'), encoding='utf-8'))
    try:
        locks = json.load(open(gamepages.P('data', 'pick_log.json'), encoding='utf-8'))
    except FileNotFoundError:
        locks = {}
    return site['games'], locks


def load_games():
    return load_games_locks()[0]


def current_week(games):
    left = [g['wk'] for g in games if g.get('hs') is None]
    return min(left) if left else max((g['wk'] for g in games), default=1)


def _kick(g):
    return datetime.datetime.strptime(g['day'] + ' ' + (g.get('time') or '13:00'), '%Y-%m-%d %H:%M').replace(tzinfo=ET)


def _view(g, lock):
    src = lock or g
    pH, m, tot = src['p'], src['m'], src['tot']
    home, away = (tot + m) / 2, (tot - m) / 2
    return {
        'g': g, 'kick': _kick(g),
        'pick': g['h'] if pH >= 0.5 else g['a'],
        'conf': max(pH, 1 - pH),
        'proj_a': round(away), 'proj_h': round(home),
        'done': g.get('hs') is not None,
    }


def _rows(games, locks, wk):
    rows = [_view(g, locks.get(g['id'])) for g in games if g['wk'] == wk]
    rows.sort(key=lambda v: (v['kick'], v['g']['id']))
    return rows


def _when(kick):
    return kick.strftime('%a, %b %-d, %-I:%M %p ET')


def _final(v):
    g = v['g']
    return f'{g["a"]} {g["as"]}–{g["h"]} {g["hs"]}'


def _proj(v):
    g = v['g']
    return f'{g["a"]} {v["proj_a"]}–{g["h"]} {v["proj_h"]}'


def _opponent(v):
    g = v['g']
    return g['a'] if v['pick'] == g['h'] else g['h']


def _same_as():
    try:
        cfg = json.load(open(gamepages.P('site_config.json'), encoding='utf-8'))
        c = cfg.get('contact') or {}
    except Exception:
        c = {}
    out = []
    if (c.get('x') or '').strip():
        out.append('https://x.com/' + c['x'].strip().lstrip('@'))
    if (c.get('substack') or '').strip():
        out.append(c['substack'].strip())
    return out or ['https://x.com/PocketProtect1', 'https://jacobm05.substack.com']


def _nav(wk, current):
    items = [
        ('/', 'Home', False),
        (f'/nfl-week-{wk}-predictions.html', f'Week {wk} picks', current == f'nfl-week-{wk}-predictions.html'),
        ('/fantasy-rankings.html', 'Fantasy', current == 'fantasy-rankings.html'),
        ('/fantasy-trade-analyzer.html', 'Trade analyzer', current == 'fantasy-trade-analyzer.html'),
        ('/fantasy-start-sit.html', 'Start/sit', current == 'fantasy-start-sit.html'),
        ('/nfl-pickem-picks.html', 'Pick’em', current == 'nfl-pickem-picks.html'),
        ('/nfl-survivor-picks.html', 'Survivor', current == 'nfl-survivor-picks.html'),
        ('/nfl-playoff-machine.html', 'Playoff machine', current == 'nfl-playoff-machine.html'),
    ]
    bits = []
    for href, label, on in items:
        cur = ' aria-current="page"' if on else ''
        bits.append(f'<a href="{href}"{cur}>{label}</a>')
    return ''.join(bits)


def _graph(site_url, title, desc, url):
    org, web = site_url + '#org', site_url + '#website'
    return {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'Organization', '@id': org, 'name': 'Pocket Protector', 'url': site_url,
             'description': 'Free NFL model for game predictions, pick’em and survivor pool picks, and fantasy football tools.',
             'sameAs': _same_as(), 'logo': site_url + 'apple-touch-icon.png'},
            {'@type': 'WebPage', '@id': url + '#page', 'url': url, 'name': title, 'description': desc,
             'isPartOf': {'@id': web}, 'about': {'@id': org}, 'inLanguage': 'en-US'},
            {'@type': 'WebSite', '@id': web, 'name': 'Pocket Protector', 'url': site_url,
             'publisher': {'@id': org}, 'inLanguage': 'en-US'},
        ],
    }


def _write(site_url, title, desc, slug, body, nav_wk):
    url = site_url + slug
    ld = json.dumps(_graph(site_url, title, desc, url), ensure_ascii=False)
    doc = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        f'<title>{esc(title)}</title>\n'
        f'<meta name="description" content="{esc(desc)}">\n'
        f'<link rel="canonical" href="{url}">\n'
        '<meta name="theme-color" content="#11162A">\n'
        '<meta name="robots" content="index,follow">\n'
        '<meta property="og:locale" content="en_US">\n'
        '<meta property="og:site_name" content="Pocket Protector">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(desc)}">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{site_url}share.png">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta property="og:image:alt" content="Pocket Protector: NFL picks, pools and fantasy">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:site" content="{esc(gamepages.TW)}">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(desc)}">\n'
        f'<meta name="twitter:image" content="{site_url}share.png">\n'
        '<link rel="apple-touch-icon" href="apple-touch-icon.png">\n'
        + FONTS +
        f'<script type="application/ld+json">{ld}</script>\n</head>\n<body>\n'
        '<header class="top"><div class="wrap"><div class="brand"><a class="logo" href="/" aria-label="Pocket Protector home">'
        + gamepages.LOGO + '<span class="brandname">Pocket <span>Protector</span></span></a>\n'
        f'<nav class="pagenav">{_nav(nav_wk, slug)}</nav></div></div></header>\n'
        '<main class="wrap gamepage">\n' + body +
        '\n<footer class="foot"><span>Pocket Protector · NFL picks, pools and fantasy by the numbers</span>'
        '<span>Data: nflverse · Not affiliated with the NFL · <a href="privacy.html">Privacy</a> · '
        '<a href="terms.html">Terms</a></span></footer>\n</main>\n</body>\n</html>\n'
    )
    path = gamepages.P('docs', slug)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(doc)


def _result_cell(v, now):
    if v['done']:
        return f'Final {_final(v)}.'
    if v['kick'] <= now:
        return f'Kicked off. Projected {_proj(v)}.'
    return f'Projected {_proj(v)}.'


def _week_body(wk, rows, now):
    trs = []
    for v in rows:
        g = v['g']
        href = f'games/{slug(g)}.html'
        trs.append(
            f'<tr><td class="l"><a href="{href}">{esc(full(g["a"]))} at {esc(full(g["h"]))}</a>'
            f'<div class="muted small">{_when(v["kick"])}</div></td>'
            f'<td><b>{v["pick"]}</b></td><td>{pct(v["conf"])}</td><td class="l">{_result_cell(v, now)}</td></tr>'
        )
    return (
        f'<div><p class="label"><a href="/">Pocket Protector</a> · NFL Week {wk} predictions and picks</p>'
        f'<h1>NFL Week {wk} predictions and picks</h1></div>\n'
        '<div class="panel prose">\n'
        f'<p>Free computer-model picks for every NFL game in Week {wk} of the 2026 season. Each line is the Pocket Protector '
        'model’s win chance and projected score, updated with injury and starter news until kickoff, then locked.</p>\n'
        '<p>These are estimates for information and entertainment, not betting advice. Open any game for the full preview, '
        'the factors behind the pick, injuries, and fantasy projections.</p>\n</div>\n'
        '<div class="panel">\n'
        f'<h2>Week {wk} model picks</h2>\n'
        '<div class="tablewrap"><table><thead><tr><th class="l">Game</th><th>Pick</th><th>Win chance</th>'
        '<th class="l">Score / result</th></tr></thead><tbody>\n'
        + ''.join(trs) +
        '\n</tbody></table></div>\n</div>\n'
        '<p class="notice">Want pick’em confidence ranks or a survivor path? See the '
        '<a href="/nfl-pickem-picks.html">NFL pick’em picks</a> and '
        '<a href="/nfl-survivor-picks.html">survivor pool picks</a>. The live interactive slate is also on the '
        '<a href="/#week">Games tab</a>.</p>'
    )


def _pickem_body(wk, rows, now):
    ranked = sorted(rows, key=lambda v: (-v['conf'], v['kick'], v['g']['id']))
    n = len(ranked)
    trs = []
    for i, v in enumerate(ranked):
        g = v['g']
        href = f'games/{slug(g)}.html'
        if v['done']:
            chance = f'Final {_final(v)}.'
        elif v['kick'] <= now:
            chance = f'{pct(v["conf"])} to win · kicked off'
        else:
            chance = f'{pct(v["conf"])} to win'
        trs.append(
            f'<tr><td>{i + 1}</td><td class="l"><a href="{href}">{esc(full(g["a"]))} at {esc(full(g["h"]))}</a></td>'
            f'<td><b>{v["pick"]}</b></td><td class="l">{chance}</td><td>{n - i}</td></tr>'
        )
    return (
        f'<div><p class="label"><a href="/">Pocket Protector</a> · NFL pick’em picks, Week {wk}</p>'
        f'<h1>NFL pick’em picks, Week {wk}</h1></div>\n'
        '<div class="panel prose">\n'
        f'<p>Free NFL pick’em and confidence-pool picks for Week {wk}, ranked by the Pocket Protector model’s win chance. '
        'In a classic confidence pool you put the most points on the game you are most sure of; the table below uses that order.</p>\n'
        '<p>The live tool on the <a href="/#pools">Pools tab</a> also scores the model (and a market and blend source) across the season, '
        'and keeps your own card if you want to track it.</p>\n</div>\n'
        '<div class="panel">\n'
        f'<h2>Week {wk} confidence order</h2>\n'
        '<div class="tablewrap"><table><thead><tr><th>#</th><th class="l">Game</th><th>Pick</th>'
        '<th class="l">Win chance</th><th>Suggested pts</th></tr></thead><tbody>\n'
        + ''.join(trs) +
        '\n</tbody></table></div>\n'
        '<p class="muted small">Suggested points assume a standard “16, 15, 14…” confidence card for this week’s games. '
        'If your pool uses a different scale, keep the same order. Finished games stay in the order so you can see what the model locked.</p>\n'
        '</div>\n'
        '<p class="notice">Playing survivor instead? Use the <a href="/nfl-survivor-picks.html">survivor pool planner</a>. '
        f'Full write-ups are on each <a href="/nfl-week-{wk}-predictions.html">Week {wk} game page</a>.</p>'
    )


def _survivor_copy(wk, rows, now):
    ranked = sorted(rows, key=lambda v: (-v['conf'], v['kick'], v['g']['id']))
    waiting = [v for v in ranked if not v['done'] and v['kick'] > now]
    if waiting:
        b = waiting[0]
        opp = _opponent(b)
        lead = (
            f'<p>For Week {wk}, the model’s strongest side that has not kicked off yet is the '
            f'<strong>{esc(full(b["pick"]))}</strong> ({pct(b["conf"])} to beat the {esc(full(opp))}). '
            'That is a starting suggestion, not an automatic click: if you expect to need this team later, '
            'or your pool is still huge, open the planner and compare alternatives.</p>'
        )
        desc = (
            f'Free NFL survivor pool picks and a season path planner. For Week {wk} the strongest side '
            f'still to kick is the {full(b["pick"])} ({pct(b["conf"])} to win).'
        )
    elif ranked:
        b = ranked[0]
        lead = (
            f'<p>Week {wk}’s games have kicked off. The model’s strongest side this week was the '
            f'<strong>{esc(full(b["pick"]))}</strong> ({pct(b["conf"])}). Open the planner on the Pools tab '
            'for a path through the weeks still ahead.</p>'
        )
        desc = f'Free NFL survivor pool picks and a season path planner for Week {wk} 2026, ranked by the model’s win chance.'
    else:
        lead = '<p>Open the Pools tab for a season path that does not reuse a team.</p>'
        desc = 'Free NFL survivor pool picks and a season path planner built on the Pocket Protector model’s win chances.'
    items = []
    for v in ranked[:6]:
        g = v['g']
        href = f'games/{slug(g)}.html'
        extra = f' · Final {_final(v)}' if v['done'] else (' · kicked off' if v['kick'] <= now else '')
        items.append(
            f'<li><a href="{href}">{esc(full(v["pick"]))}</a> over {esc(full(_opponent(v)))} — {pct(v["conf"])}{extra} '
            f'(<a href="{href}">preview</a>)</li>'
        )
    body = (
        f'<div><p class="label"><a href="/">Pocket Protector</a> · NFL survivor pool picks, Week {wk}</p>'
        f'<h1>NFL survivor pool picks, Week {wk}</h1></div>\n'
        '<div class="panel prose">\n'
        '<p>A free NFL survivor pool planner built on the Pocket Protector model’s win chances. Survivor pools make you pick '
        'one team to win each week and you cannot reuse a team. The live tool on the <a href="/#pools">Pools tab</a> maps a '
        'path through the remaining weeks so you do not burn a strong team too early.</p>\n'
        + lead + '\n</div>\n'
        '<div class="panel">\n<h2>This week’s other high-confidence sides</h2>\n<ul>\n'
        + ''.join(items) + '\n</ul>\n</div>\n'
        '<p class="notice">Also see <a href="/nfl-pickem-picks.html">pick’em confidence ranks</a> and the full '
        f'<a href="/nfl-week-{wk}-predictions.html">Week {wk} slate</a>.</p>'
    )
    return body, desc


def _evergreen(cur):
    """Pages whose copy names the current week. Bodies follow the SEO patch, with the week filled in."""
    board = f'/nfl-week-{cur}-predictions.html'
    return [
        (
            'fantasy-rankings.html',
            'Free Fantasy Football Rankings (PPR) | Pocket Protector',
            'Free weekly PPR, half-PPR, and standard fantasy football rankings, plus start/sit, waiver targets, and a trade calculator from the Pocket Protector NFL model.',
            '<div><p class="label"><a href="/">Pocket Protector</a> · Free fantasy football rankings</p>'
            '<h1>Free fantasy football rankings</h1></div>\n'
            '<div class="panel prose">\n'
            '<p>Free weekly PPR, half-PPR, and standard fantasy football rankings from the same statistical model that picks every NFL game. '
            'The rankings sit alongside start/sit comparisons, waiver targets, rest-of-season values, and a trade calculator.</p>\n'
            f'<p>This page is the crawlable hub for those tools. The live, sortable rankings for Week {cur} are on the '
            '<a href="/#fantasy">Fantasy tab</a> (JavaScript). Use the links below for the specific tools people search for.</p>\n'
            '</div>\n<div class="panel">\n<h2>Free fantasy tools on Pocket Protector</h2>\n<ul>\n'
            '<li><a href="/fantasy-start-sit.html">Start/sit tool</a> — compare 2–4 players for this week’s lineup.</li>\n'
            '<li><a href="/fantasy-trade-analyzer.html">Fantasy football trade analyzer</a> — rest-of-season values for a 12-team league, no sign-up.</li>\n'
            '<li><a href="/waiver-targets.html">Waiver wire targets</a> — weekly adds the model likes after Sunday.</li>\n'
            '<li><a href="/nfl-injury-impact.html">Injury impact</a> — how injuries move this week’s lines and usage.</li>\n'
            '</ul>\n</div>\n<div class="panel prose">\n<h2>How the rankings are built</h2>\n'
            '<p>Player projections come from the Pocket Protector game model: each week’s projected passing, rushing, and receiving, plus touchdown chances, '
            'in the scoring format you choose. Injured players who are out of the projections are dropped. Rankings refresh with official injury reports '
            '(the site rebuilds several times a week).</p>\n'
            '<p>They are a starting point for a 12-team league, not a claim that they will beat every expert board. Pair them with the start/sit tool when two names are close.</p>\n'
            '</div>\n'
            f'<p class="notice">This week’s game-level fantasy projections also live on each preview, for example the current slate on <a href="{board}">Week {cur} predictions</a>.</p>',
        ),
        (
            'fantasy-start-sit.html',
            'Free Fantasy Football Start/Sit Tool | Pocket Protector',
            f'Free start/sit comparer for Week {cur} fantasy football. Line up 2–4 players in PPR, half-PPR, or standard and see this week’s projected points.',
            '<div><p class="label"><a href="/">Pocket Protector</a> · Free fantasy football start/sit tool</p>'
            '<h1>Free fantasy football start/sit tool</h1></div>\n'
            '<div class="panel prose">\n'
            f'<p>A free fantasy football start/sit tool for Week {cur} and the rest of the 2026 season. Put two to four players side by side and see this week’s '
            'projected points in PPR, half-PPR, or standard scoring, plus a short call on whether the decision is a toss-up or a clear start.</p>\n'
            '<p>The comparison uses the same weekly projections as the Pocket Protector rankings: opponent, game script, and the model’s passing, rushing, '
            'receiving, and touchdown chances. It will not know your league’s custom scoring or return-yard rules.</p>\n</div>\n'
            '<div class="panel prose">\n<h2>Open the live comparer</h2>\n'
            '<p>The interactive start/sit board is on the <a href="/#startsit">Fantasy tab</a>. You can also share a comparison link once you have picked players. '
            'For weekly rankings and adds, see <a href="/fantasy-rankings.html">fantasy rankings</a> and <a href="/waiver-targets.html">waiver targets</a>.</p>\n'
            f'<p>Each game preview also lists top fantasy projections for that matchup — start from <a href="{board}">Week {cur} predictions</a>.</p>\n</div>',
        ),
        (
            'waiver-targets.html',
            'Fantasy Football Waiver Wire Targets | Pocket Protector',
            f'Free weekly fantasy football waiver targets for a 12-team league, rebuilt after Sunday and again with Thursday and Saturday injury reports. Week {cur} 2026.',
            '<div><p class="label"><a href="/">Pocket Protector</a> · Fantasy football waiver wire targets</p>'
            '<h1>Fantasy football waiver wire targets</h1></div>\n'
            '<div class="panel prose">\n'
            '<p>Free weekly fantasy football waiver-wire targets from the Pocket Protector model. After Sunday’s games (and the next site rebuild), the Fantasy tab '
            'highlights players the projections like as adds in a typical 12-team league.</p>\n'
            '<p>Targets move with injuries, surprise workloads, and quarterback changes logged in the news file. They are a short list, not a full waiver FAQ: '
            'always check snap counts and your league’s faab/waiver order.</p>\n</div>\n'
            '<div class="panel">\n<h2>Where to find this week’s adds</h2>\n'
            f'<p>Open the <a href="/#fantasy">live Fantasy tab</a> for Week {cur} waiver names, or get the Tuesday email with waiver targets and the Sunday injury-lock note '
            'from the sign-up card on that same tab.</p>\n<ul>\n'
            '<li><a href="/fantasy-rankings.html">Weekly rankings</a></li>\n'
            '<li><a href="/fantasy-start-sit.html">Start/sit tool</a></li>\n'
            '<li><a href="/nfl-injury-impact.html">Injury impact</a></li>\n</ul>\n</div>',
        ),
        (
            'nfl-injury-impact.html',
            'NFL Injury Impact on Lines and Fantasy | Pocket Protector',
            f'See how Week {cur} injuries and quarterback changes move Pocket Protector’s game lines and fantasy projections. Updated with official reports.',
            '<div><p class="label"><a href="/">Pocket Protector</a> · NFL injury impact</p><h1>NFL injury impact</h1></div>\n'
            '<div class="panel prose">\n'
            '<p>How injuries and quarterback changes move this week’s NFL lines and fantasy usage, according to the Pocket Protector model. '
            'The injury-impact view estimates the point value of missing regulars and who benefits in the depth chart.</p>\n'
            f'<p>Open the live <a href="/#injuries">Injury impact</a> board for Week {cur}. Game previews also list injured regulars who took a large share of snaps — '
            f'start from <a href="{board}">this week’s games</a>.</p>\n'
            '<p>Official injury reports are the source of truth on game day. The model is an estimate and not betting advice.</p>\n</div>',
        ),
        (
            'nfl-parlay-picks.html',
            'NFL Parlay Picks and Model vs. the Line | Pocket Protector',
            'NFL parlay ideas and a public, pre-kickoff log of the Pocket Protector model versus betting lines and player props. Estimates only, not betting advice.',
            '<div><p class="label"><a href="/">Pocket Protector</a> · NFL parlay picks and model vs. the line</p>'
            '<h1>NFL parlay picks and model vs. the line</h1></div>\n'
            '<div class="panel prose">\n'
            '<p>Model-based NFL parlay ideas and a public log of sides, totals, and player props against real prices (including Kalshi markets where they are logged). '
            'The Parlays and Betting tabs show what the model liked before kickoff and how those tickets graded.</p>\n'
            '<p>Open <a href="/#parlays">Parlays</a> or <a href="/#betting">Betting</a> for the live boards. Past results do not mean future tickets will win; '
            'the site’s own record is posted so you can judge it. Must be of legal age in an eligible state if you use a sportsbook. Gambling problem? Call 1-800-GAMBLER.</p>\n'
            f'<p>For straight winner picks, use <a href="{board}">Week {cur} predictions</a> instead of stacking legs.</p>\n</div>',
        ),
    ]


def _retarget_static_nav(cur):
    """Point evergreen pages and the 404 at the current weekly board without touching older week files."""
    docs = gamepages.P('docs')
    href = f'/nfl-week-{cur}-predictions.html'
    for fn in STATIC_NAV:
        path = os.path.join(docs, fn)
        if not os.path.exists(path):
            continue
        text = open(path, encoding='utf-8').read()
        new = re.sub(r'/nfl-week-\d+-predictions\.html', href, text)
        new = re.sub(r'Week \d+ picks', f'Week {cur} picks', new)
        new = re.sub(r'NFL Week \d+ predictions', f'NFL Week {cur} predictions', new)
        if new != text:
            open(path, 'w', encoding='utf-8').write(new)


def landing_files():
    """Sitemap order: weekly boards (week number), then the standing tool pages that exist on disk."""
    docs = gamepages.P('docs')
    weeks = []
    if os.path.isdir(docs):
        for fn in os.listdir(docs):
            m = re.match(r'nfl-week-(\d+)-predictions\.html$', fn)
            if m:
                weeks.append((int(m.group(1)), fn))
    weeks.sort()
    out = [fn for _, fn in weeks]
    for fn in CORE_LANDING:
        if fn not in out and os.path.exists(os.path.join(docs, fn)):
            out.append(fn)
    return out


def write_landing_pages(site_url, games, locks):
    gamepages.TW = gamepages._twitter_handle()
    now = datetime.datetime.now(ET)
    cur = current_week(games)
    boards = [cur]
    prev = cur - 1
    if prev >= 1 and os.path.exists(gamepages.P('docs', f'nfl-week-{prev}-predictions.html')):
        boards.append(prev)
    for wk in boards:
        rows = _rows(games, locks, wk)
        if not rows:
            continue
        _write(
            site_url,
            f'NFL Week {wk} Predictions and Picks 2026 | Pocket Protector',
            f'Free model picks for every NFL Week {wk} game in 2026, with win chances, projected scores, and a preview for each matchup. Updated until kickoff.',
            f'nfl-week-{wk}-predictions.html',
            _week_body(wk, rows, now),
            cur,
        )
    rows = _rows(games, locks, cur)
    _write(
        site_url,
        f'Free NFL Pick’em Picks, Week {cur} 2026 | Pocket Protector',
        f'Free NFL pick’em and confidence-pool picks for Week {cur} 2026, ranked by model win chance, plus a season-long pick’em tool. Not betting advice.',
        'nfl-pickem-picks.html',
        _pickem_body(cur, rows, now),
        cur,
    )
    body, desc = _survivor_copy(cur, rows, now)
    _write(
        site_url,
        f'NFL Survivor Pool Picks, Week {cur} 2026 | Pocket Protector',
        desc,
        'nfl-survivor-picks.html',
        body,
        cur,
    )
    for slug, title, desc, body in _evergreen(cur):
        _write(site_url, title, desc, slug, body, cur)
    _retarget_static_nav(cur)


def crawlable_section():
    """Homepage HTML (no JavaScript) linking this week’s game pages and the tool landings."""
    games, locks = load_games_locks()
    now = datetime.datetime.now(ET)
    wk = current_week(games)
    items = []
    for v in _rows(games, locks, wk):
        g = v['g']
        if v['done']:
            tail = f'Final: {_final(v)}. Model pick: {v["pick"]} ({pct(v["conf"])})'
        elif v['kick'] <= now:
            tail = f'Kicked off. Model pick: {v["pick"]} ({pct(v["conf"])}) · proj. {_proj(v)}'
        else:
            tail = f'Model pick: {v["pick"]} ({pct(v["conf"])}) · proj. {_proj(v)}'
        items.append(
            f'<li><a href="games/{slug(g)}.html">{esc(full(g["a"]))} at {esc(full(g["h"]))}</a> — {_when(v["kick"])}. {tail}</li>'
        )
    tools = (
        '<a href="fantasy-rankings.html">fantasy rankings</a> · '
        '<a href="fantasy-trade-analyzer.html">trade analyzer</a> · '
        '<a href="fantasy-start-sit.html">start/sit</a> · '
        '<a href="nfl-pickem-picks.html">pick’em</a> · '
        '<a href="nfl-survivor-picks.html">survivor</a> · '
        '<a href="nfl-playoff-machine.html">playoff machine</a> · '
        f'<a href="nfl-week-{wk}-predictions.html">full Week {wk} board</a>'
    )
    return (
        '<section id="crawl-week" class="panel prose" aria-label="This week’s model picks">\n'
        f'<h2>Week {wk} model picks</h2>\n'
        '<p>Pocket Protector is a free NFL model for weekly fantasy rankings, a trade analyzer and start/sit tool, '
        'pick’em and survivor pool picks, and a prediction for every game. This week’s slate:</p>\n'
        '<ul>\n' + '\n'.join(items) + '\n</ul>\n'
        f'<p>More tools: {tools}.</p>\n'
        '</section>'
    )
