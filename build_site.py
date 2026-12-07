"""Assemble the site from the page template and the exported data files.

Writes two copies of the same page:
  docs/index.html          full HTML document for GitHub Pages (the public site)
  pocket-protector.html    the Claude artifact preview (a complete document; browsers infer <html>/<head>/<body>)
"""
import os, re, json, glob, hashlib, html as _html

B = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(B, *a)
read = lambda *a: open(P(*a), encoding='utf-8').read()

import gamepages
import legal

# ---- site settings (site_config.json): custom domain, newsletter sign-up, partner links ----
SITE_DOMAIN = 'pocketprotector.live'   # the live address (GitHub Pages custom domain). Used if the config and docs/CNAME are both blank.
CFG = json.load(open(P('site_config.json'), encoding='utf-8'))
_cname = open(P('docs', 'CNAME')).read().strip() if os.path.exists(P('docs', 'CNAME')) else ''
DOMAIN = (CFG.get('custom_domain') or '').strip().lower().removeprefix('https://').removeprefix('http://').strip('/') or _cname
DOMAIN = DOMAIN or SITE_DOMAIN
SITE_URL = f'https://{DOMAIN}/'   # every canonical, share card and sitemap URL follows this
TITLE = 'Pocket Protector'
# Cloudflare Web Analytics site token (Cloudflare dashboard -> Web Analytics -> Manage site). Cookie-free visit counts on the
# public site and every game page. Set to '' to turn the beacon off everywhere; nothing else needs to change.
CF_ANALYTICS_TOKEN = '3d7b61714e7d4626b902b387b0e56a11'

# The beacon loads unless this browser has opted out: localStorage pp_ignore_analytics === '1'. Visiting any page with
# ?ignore_analytics=1 saves the opt-out (?ignore_analytics=0 clears it); the parameter is then dropped from the address bar
# and a short note confirms the change. Use it once on each phone / laptop so your own visits aren't counted.
ANALYTICS_JS = (
    "(function(){var k='pp_ignore_analytics',q=null,ig=false;"
    "try{q=new URLSearchParams(location.search).get('ignore_analytics');}catch(e){}"
    "try{if(q==='1')localStorage.setItem(k,'1');else if(q==='0')localStorage.removeItem(k);ig=localStorage.getItem(k)==='1';}catch(e){}"
    "if(q==='1')ig=true;else if(q==='0')ig=false;"
    "if(q==='1'||q==='0'){try{var u=new URL(location.href);u.searchParams.delete('ignore_analytics');"
    "history.replaceState(history.state,'',u.pathname+u.search+u.hash);}catch(e){}"
    "var n=document.createElement('div');n.setAttribute('role','status');"
    "n.textContent=ig?'Analytics off on this device \u2713':'Analytics back on for this device';"
    "n.style.cssText='position:fixed;left:50%;bottom:calc(92px + env(safe-area-inset-bottom));transform:translateX(-50%);white-space:nowrap;z-index:2147483647;background:#111;color:#fff;"
    "font:600 14px/1.3 system-ui,sans-serif;padding:10px 16px;border-radius:10px;box-shadow:0 4px 18px rgba(0,0,0,.35)';"
    "document.body.appendChild(n);setTimeout(function(){n.remove();},3500);}"
    "if(ig)return;"
    "var s=document.createElement('script');s.defer=true;s.src='https://static.cloudflareinsights.com/beacon.min.js';"
    "s.setAttribute('data-cf-beacon','{\"token\": \"__TOKEN__\"}');document.body.appendChild(s);})();")


def analytics_tag(token=CF_ANALYTICS_TOKEN):
    t = (token or '').strip()
    if not t:
        return ''
    assert re.fullmatch(r'[A-Za-z0-9]{8,64}', t), 'CF_ANALYTICS_TOKEN should be the plain token from Cloudflare'
    return ("<!-- Cloudflare Web Analytics (skipped where localStorage pp_ignore_analytics is '1'; "
            "?ignore_analytics=1 / ?ignore_analytics=0 sets / clears it) --><script>"
            + ANALYTICS_JS.replace('__TOKEN__', t) + "</script><!-- End Cloudflare Web Analytics -->")


ANALYTICS = analytics_tag()
DESC = ('Free NFL model: weekly game predictions, PPR fantasy rankings, a trade analyzer and start/sit tool, '
        'plus pick’em and survivor pool picks. Not betting advice.')
HEAD_TITLE = 'NFL Predictions, Fantasy Rankings & Pick’em Picks | Pocket Protector'
# web fonts load without blocking the first paint (or the page script): text shows in the system font, then swaps
FONT_CSS = 'https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap'
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         f'<link rel="preload" as="style" href="{FONT_CSS}" onload="this.onload=null;this.rel=\'stylesheet\'">\n'
         f'<noscript><link rel="stylesheet" href="{FONT_CSS}"></noscript>\n')
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect x='8' y='3.5' width='3.4' height='12' rx='1.7' fill='%23FF5D8F'/%3E"
           "%3Cpath d='M17 15.5V9.5M13.4 9.5h7.2M13.4 9.5V3M20.6 9.5V3' stroke='%233DDC97' stroke-width='2.2' stroke-linecap='round' fill='none'/%3E"
           "%3Crect x='22.4' y='5.5' width='3.4' height='10' rx='1.7' fill='%234DA3FF'/%3E"
           "%3Cpath d='M5.5 13.5h21v11.5a4 4 0 0 1-4 4h-13a4 4 0 0 1-4-4z' fill='%23FFD23F'/%3E%3C/svg%3E")
ROBOTS = (
    'User-agent: *\n'
    'Allow: /\n'
    '\n'
    '# Crawlable URLs are the home page, /games/*.html previews, and the tool\n'
    '# landing pages listed in the sitemap. Hash routes such as /#fantasy are\n'
    '# not separate pages; use the corresponding .html landing page instead.\n'
    '\n'
    f'Sitemap: {SITE_URL}sitemap.xml\n'
)


def homepage_meta_block():
    """Title, description, canonical, Open Graph, Twitter and JSON-LD for the public homepage.

    Viewport, favicon and font tags stay outside this block. The JSON-LD names the tools as real
    URLs (not hash routes) so a crawler can find them from the home page alone.
    """
    e = lambda t: _html.escape(t, quote=True)
    import seo_landings
    wk = seo_landings.current_week(seo_landings.load_games())
    x = (((CFG.get('contact') or {}).get('x') or 'PocketProtect1').strip().lstrip('@'))
    sub = ((CFG.get('contact') or {}).get('substack') or 'https://jacobm05.substack.com').strip()
    same = [f'https://x.com/{x}'] + ([sub] if sub else [])
    tools = [
        (f'Week {wk} predictions', f'{SITE_URL}nfl-week-{wk}-predictions.html'),
        ('Fantasy rankings', f'{SITE_URL}fantasy-rankings.html'),
        ('Trade analyzer', f'{SITE_URL}fantasy-trade-analyzer.html'),
        ('Start/sit tool', f'{SITE_URL}fantasy-start-sit.html'),
        ('Pick’em picks', f'{SITE_URL}nfl-pickem-picks.html'),
        ('Survivor picks', f'{SITE_URL}nfl-survivor-picks.html'),
        ('Playoff machine', f'{SITE_URL}nfl-playoff-machine.html'),
    ]
    ld = json.dumps({
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'Organization', '@id': f'{SITE_URL}#org', 'name': TITLE, 'url': SITE_URL,
             'description': 'Free NFL model for game predictions, pick’em and survivor pool picks, and fantasy football tools.',
             'sameAs': same, 'logo': f'{SITE_URL}apple-touch-icon.png'},
            {'@type': 'WebSite', '@id': f'{SITE_URL}#website', 'name': TITLE, 'url': SITE_URL,
             'description': DESC, 'publisher': {'@id': f'{SITE_URL}#org'}, 'inLanguage': 'en-US'},
            {'@type': 'ItemList', 'name': 'Pocket Protector tools',
             'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'url': url}
                                 for i, (name, url) in enumerate(tools, 1)]},
        ],
    }, ensure_ascii=False)
    return (
        f'<title>{e(HEAD_TITLE)}</title>\n'
        f'<meta name="description" content="{e(DESC)}">\n'
        f'<link rel="canonical" href="{SITE_URL}">\n'
        '<meta name="theme-color" content="#11162A">\n'
        '<meta name="robots" content="index,follow">\n'
        '<meta property="og:locale" content="en_US">\n'
        f'<meta property="og:site_name" content="{e(TITLE)}">\n'
        f'<meta property="og:title" content="{e(HEAD_TITLE)}">\n'
        f'<meta property="og:description" content="{e(DESC)}">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:url" content="{SITE_URL}">\n'
        f'<meta property="og:image" content="{SITE_URL}share.png">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        f'<meta property="og:image:alt" content="{e(TITLE)}: NFL picks, pools and fantasy">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:site" content="@{e(x)}">\n'
        f'<meta name="twitter:title" content="{e(HEAD_TITLE)}">\n'
        f'<meta name="twitter:description" content="{e(DESC)}">\n'
        f'<meta name="twitter:image" content="{SITE_URL}share.png">\n'
        f'<link rel="apple-touch-icon" href="apple-touch-icon.png">\n<link rel="icon" href="{FAVICON}">\n'
        f'<script type="application/ld+json">{ld}</script>\n'
    )


def page_cfg():
    """The parts of site_config.json the page needs (newsletter + partners with a link)."""
    nl = CFG.get('newsletter', {})
    aff = CFG.get('affiliates', {})
    partners = [{k: p.get(k, '') for k in ('id', 'name', 'tagline', 'cta', 'url', 'tabs')} for p in aff.get('partners', []) if (p.get('url') or '').strip()]
    return {'nl': {'url': (nl.get('form_url') or '').strip(), 'headline': nl.get('headline', ''), 'blurb': nl.get('blurb', '')},
            'aff': {'partners': partners, 'disclosure': aff.get('disclosure', ''), 'responsible': aff.get('responsible', '')}}


def load(name, default=None):
    try:
        return json.load(open(P('data', name + '.json'), encoding='utf-8'))
    except FileNotFoundError:
        if default is None:
            raise
        return default


def jdump(o):
    """Compact JSON that is safe inside a <script> block ('<' only ever appears inside strings)."""
    return json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def datasets():
    """(inline, lazy): the data every primary tab needs at load, and the secondary-tab data fetched on first visit."""
    site = load('site_data')
    left = [g['wk'] for g in site['games'] if g.get('hs') is None]
    cur = min(left) if left else 18
    # locked picks: only games that could kick off before the next refresh matter (weeks further out are never "started")
    picks = {k: v for k, v in load('pick_log', {}).items() if v.get('wk', 0) <= cur + 1}
    news = dict(load('news'))
    news_items = news.pop('items', [])
    inline = {'data': site, 'pl': {'bt': load('players').get('bt', {})}, 'props': load('prop_log', []), 'early': load('early_props', {}),
              'fan': load('fantasy'), 'bets': load('bet_log'), 'track': load('bet_track'), 'news': news, 'picks': picks}
    lazy = {'college': load('college', {'games': [], 'rank': []}),
            'draft': load('draft', {'board': [], 'needs': {}, 'trades': {'owner': {}, 'earlier_of': {'picks': ['DAL', 'GB'], 'to': 'NYJ', 'other_to': 'DAL'}, 'deals': [], 'sources': []},
                                    'boards': [], 'needs_source': {'name': '', 'url': ''}, 'updated': ''}),
            'parlays': load('parlays', {'runs': [], 'slips': []}), 'news_items': news_items}
    # Player Impact Ratings (pipeline/player_impact.py): the leaderboard for Stats, and the per-game top 3 for Games cards
    imp = load('player_impact', {'season': 2026, 'thru': 0, 'asof': '', 'ref': '2023–2025', 'tiers': [], 'weights': {'off': {}, 'def': {}}, 'min_game': {},
                                 'min_season': {}, 'players': {}, 'weeks': {}, 'season_rows': [], 'games': {}})
    lazy['impact_games'] = imp.pop('games', {})
    imp.pop('bottom', None)   # weekly Bottom 5 candidates: for the social pack only
    lazy['impact'] = imp
    # Play tab (pipeline/play_data.py): player details, the daily-guess pool and its answers
    lazy['play'] = load('play', {'season': 2026, 'start': '', 'roster': False, 'bio': {}, 'pool': [], 'daily': {}})
    # News > Injury impact (pipeline/injury_impact.py)
    lazy['injuries'] = load('injury_impact', {'asof': '', 'report_week': 0, 'k': {'off': 0, 'def': 0, 'qb': 0}, 'games': [], 'rows': []})
    lazy['edges'] = load('edges', {'schema': 1, 'week': None, 'generated_et': None, 'prices_et': None, 'stale': False, 'games': [], 'props': [], 'skipped': [],
                                   'config': {'game_gap_pts': 3.0, 'last_n': 8, 'shrink_k': 10, 'min_n_warn': 8, 'min_n_hide': 4, 'prop_edge_B': 5.0,
                                              'prop_edge_A': 10.0, 'thin_spread': 0.05, 'thin_volume': 10, 'model_disagree_pts': 2.0, 'polymarket': True, 'wilson_z': 1.2816},
                                   'sources': {}, 'track': {'all': {'n': 0}, 'too_few': True, 'open': 0, 'void': 0, 'entries': []}})
    return inline, lazy


def body(inline, lazy_map, lazy_inline=None, mods=None):
    """The page body. lazy_map: name -> URL of its static JSON file (public site). lazy_inline: the same data embedded
    instead (Claude preview, which is a single file and can't fetch neighbors). mods: name -> URL of the lazy code modules
    (docs/play.js, machine.js, injuries.js), loaded on first use; without them (the preview) the modules are inlined at the end."""
    blocks = ''.join(f'<script type="application/json" id="j-{k}">{jdump(v)}</script>\n' for k, v in inline.items())
    blocks += ''.join(f'<script type="application/json" id="lz-{k}">{jdump(v)}</script>\n' for k, v in (lazy_inline or {}).items())
    out = read('src', 'app2_body.html')
    for key, text in [('<!--__JSON__-->', blocks), ('/*__LAZY__*/', json.dumps(lazy_map)), ('/*__POOLS__*/', read('src', 'pools.js')),
                      ('/*__CFG__*/', json.dumps(page_cfg(), ensure_ascii=False)), ('/*__FANX__*/', read('src', 'fantasy_extra.js')), ('/*__LIVE__*/', read('src', 'live.js')), ('/*__IMPACT__*/', read('src', 'impact.js'))]:
        assert out.count(key) == 1, key
        out = out.replace(key, text)
    assert out.count("'__MODS__'") == 1 and out.count('<!--__PLAYSRC__-->') == 1
    out = out.replace("'__MODS__'", json.dumps(mods or {})).replace('<!--__PLAYSRC__-->', '' if mods else ''.join('<script>\n' + t + '</script>\n' for t in modules().values()))
    assert out.count('<!--__CRAWLABLE__-->') == 1, 'crawlable placeholder'
    import seo_landings
    out = out.replace('<!--__CRAWLABLE__-->', seo_landings.crawlable_section())
    assert '/*__' not in out and '<!--__' not in out, 'unfilled placeholder'
    return out


def mini_css(path):
    css = re.sub(r'/\*.*?\*/', '', read(*path), flags=re.S)
    css = re.sub(r'\s*([{};,>])\s*', r'\1', re.sub(r'\s+', ' ', css)).replace(';}', '}').strip()
    assert '`' not in css and '${' not in css and '\\' not in css
    return css


def with_css(js, css):
    """A module whose styles travel with it: injected once when the module loads."""
    return ("(() => { const s = document.createElement('style'); s.textContent = `" + mini_css(('src', css)) + "`; document.head.appendChild(s); })();\n"
            + read('src', js))


def play_js():
    """The Play tab's code: src/play.js with the cartoon players (src/play_fig.js) and its styles (src/play.css, minified) folded in."""
    css = mini_css(('src', 'play.css'))
    text = read('src', 'play.js')
    assert text.count('`__PLAYCSS__`') == 1 and text.count('/*__PLAYFIG__*/') == 1
    text = text.replace('`__PLAYCSS__`', '`' + css + '`').replace('/*__PLAYFIG__*/', read('src', 'play_fig.js'))
    assert '</script' not in text and '__PLAY' not in text
    return text


def modules():
    """Code loaded on first use: the Play tab, the Playoff Machine and News > Injury impact."""
    out = {'play': play_js(), 'machine': with_css('machine.js', 'machine.css'), 'injuries': with_css('injuries.js', 'injuries.css'),
           'edges': with_css('edges.js', 'edges.css')}
    for k, t in out.items():
        assert '</script' not in t, k
    return out


def write_modules():
    """docs/<module>.js; returns name -> URL with a content hash."""
    urls = {}
    for k, text in modules().items():
        open(P('docs', k + '.js'), 'w', encoding='utf-8').write(text)
        urls[k] = k + '.js?v=' + hashlib.sha1(text.encode()).hexdigest()[:10]
    return urls


def write_lazy(lazy):
    """docs/data/<name>.json for the secondary tabs; the ?v= content hash makes browsers refetch only when the data changed."""
    d = P('docs', 'data')
    os.makedirs(d, exist_ok=True)
    keep, urls = set(), {}
    for k, v in lazy.items():
        text = jdump(v)
        open(os.path.join(d, k + '.json'), 'w', encoding='utf-8').write(text)
        keep.add(k + '.json')
        urls[k] = f'data/{k}.json?v=' + hashlib.sha1(text.encode()).hexdigest()[:10]
    for f in glob.glob(os.path.join(d, '*.json')):
        if os.path.basename(f) not in keep:
            os.remove(f)
    return urls


def main():
    style = read('src', 'style.css.html')
    inline, lazy = datasets()
    urls = write_lazy(lazy)
    page, preview = body(inline, urls, mods=write_modules()), body(inline, {}, lazy)
    # artifact fragment
    assert page.count("'__BASE__'") == 1
    frag = (f'<!DOCTYPE html>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{TITLE}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
            + FONTS + style + '\n' + preview.replace("'__BASE__'", repr(SITE_URL)).replace("'__SITE__'", repr(SITE_URL)))
    open(P('pocket-protector.html'), 'w', encoding='utf-8').write(frag)
    # standalone document
    head = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + homepage_meta_block() + FONTS +
            '<style>[hidden]{display:none!important} img{max-width:100%} :root{padding-top:env(safe-area-inset-top,0px)}</style>\n')
    doc = (head + style + '\n</head>\n<body>\n' + page.replace("'__BASE__'", "''").replace("'__SITE__'", repr(SITE_URL)) + '\n' + ANALYTICS + '\n</body>\n</html>\n')
    os.makedirs(P('docs'), exist_ok=True)
    open(P('docs', 'index.html'), 'w', encoding='utf-8').write(doc)
    open(P('docs', '.nojekyll'), 'w').write('')
    # custom domain: GitHub Pages reads docs/CNAME, and the site falls back to github.io if it ever goes missing.
    # It is rewritten on every build (just the domain, as GitHub writes it) and never deleted.
    open(P('docs', 'CNAME'), 'w').write(DOMAIN)
    open(P('docs', 'robots.txt'), 'w').write(ROBOTS)
    # all inline scripts, for a syntax check with `node --check`
    open(P('build_check.js'), 'w', encoding='utf-8').write('\n;\n'.join(re.findall(r'<script>(.*?)</script>', preview, re.S)))
    n = gamepages.build(SITE_URL, ANALYTICS, CFG.get('newsletter', {}))
    legal.build(SITE_URL, ANALYTICS, CFG.get('contact', {}))   # docs/privacy.html + docs/terms.html
    lz = sum(os.path.getsize(P('docs', 'data', k + '.json')) for k in lazy) + sum(os.path.getsize(P('docs', k + '.js')) for k in modules())
    print(f'{n} game pages · docs/index.html {len(doc.encode()):,} bytes (+{lz:,} loaded on demand) · pocket-protector.html {len(frag.encode()):,} bytes')


if __name__ == '__main__':
    main()
