"""Assemble the site from the page template and the exported data files.

Writes two copies of the same page:
  docs/index.html          full HTML document for GitHub Pages (the public site)
  pocket-protector.html    the Claude artifact preview (a complete document; browsers infer <html>/<head>/<body>)
"""
import os, re, json, html as _html

B = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(B, *a)
read = lambda *a: open(P(*a), encoding='utf-8').read()

import gamepages

# ---- site settings (site_config.json): custom domain, newsletter sign-up, partner links ----
SITE_DOMAIN = 'pocketprotector.live'   # the live address (GitHub Pages custom domain). Used if the config and docs/CNAME are both blank.
CFG = json.load(open(P('site_config.json'), encoding='utf-8'))
_cname = open(P('docs', 'CNAME')).read().strip() if os.path.exists(P('docs', 'CNAME')) else ''
DOMAIN = (CFG.get('custom_domain') or '').strip().lower().removeprefix('https://').removeprefix('http://').strip('/') or _cname
DOMAIN = DOMAIN or SITE_DOMAIN
SITE_URL = f'https://{DOMAIN}/'   # every canonical, share card and sitemap URL follows this
TITLE = 'Pocket Protector'
# visit counter for the public site only (the Claude preview blocks outside scripts anyway); cookie-free
ANALYTICS = '''<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "e3ee1336a0f94ec090c00d5f60d35287"}'></script><!-- End Cloudflare Web Analytics -->'''
DESC = ('Free NFL model: weekly fantasy rankings, start/sit and waiver targets, pick’em and survivor pool picks, '
        'and a prediction for every game with win chances and projected scores.')
HEAD_TITLE = f'{TITLE}: NFL Fantasy Rankings, Pick’em & Survivor Picks, Game Predictions'
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Rubik:wght@400;500;600;700;800&display=swap">\n')
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect x='8' y='3.5' width='3.4' height='12' rx='1.7' fill='%23FF5D8F'/%3E"
           "%3Cpath d='M17 15.5V9.5M13.4 9.5h7.2M13.4 9.5V3M20.6 9.5V3' stroke='%233DDC97' stroke-width='2.2' stroke-linecap='round' fill='none'/%3E"
           "%3Crect x='22.4' y='5.5' width='3.4' height='10' rx='1.7' fill='%234DA3FF'/%3E"
           "%3Cpath d='M5.5 13.5h21v11.5a4 4 0 0 1-4 4h-13a4 4 0 0 1-4-4z' fill='%23FFD23F'/%3E%3C/svg%3E")


def page_cfg():
    """The parts of site_config.json the page needs (newsletter + partners with a link)."""
    nl = CFG.get('newsletter', {})
    aff = CFG.get('affiliates', {})
    partners = [{k: p.get(k, '') for k in ('id', 'name', 'tagline', 'cta', 'url', 'tabs')} for p in aff.get('partners', []) if (p.get('url') or '').strip()]
    return {'nl': {'url': (nl.get('form_url') or '').strip(), 'headline': nl.get('headline', ''), 'blurb': nl.get('blurb', '')},
            'aff': {'partners': partners, 'disclosure': aff.get('disclosure', ''), 'responsible': aff.get('responsible', '')}}


def body():
    try:
        props = read('data', 'prop_log.json')
    except FileNotFoundError:
        props = '[]'
    try:
        picks = read('data', 'pick_log.json')
    except FileNotFoundError:
        picks = '{}'
    try:
        early = read('data', 'early_props.json')
    except FileNotFoundError:
        early = '{}'
    try:
        college = read('data', 'college.json')
    except FileNotFoundError:
        college = '{"games": [], "rank": []}'
    try:
        draft = read('data', 'draft.json')
    except FileNotFoundError:
        draft = '{"board": [], "needs": {}, "trades": {"owner": {}, "earlier_of": {"picks": ["DAL", "GB"], "to": "NYJ", "other_to": "DAL"}, "deals": [], "sources": []}, "boards": [], "needs_source": {"name": "", "url": ""}, "updated": ""}'
    try:
        parlays = read('data', 'parlays.json')
    except FileNotFoundError:
        parlays = '{"runs": [], "slips": []}'
    out = read('src', 'app2_body.html')
    for key, text in [('/*__DATA__*/', read('data', 'site_data.json')), ('/*__PLAYERS__*/', read('data', 'players.json')),
                      ('/*__PROPS__*/', props), ('/*__FAN__*/', read('data', 'fantasy.json')), ('/*__BETS__*/', read('data', 'bet_log.json')),
                      ('/*__TRACK__*/', read('data', 'bet_track.json')), ('/*__NEWS__*/', read('data', 'news.json')), ('/*__PICKS__*/', picks),
                      ('/*__POOLS__*/', read('src', 'pools.js')), ('/*__CFG__*/', json.dumps(page_cfg(), ensure_ascii=False)), ('/*__FANX__*/', read('src', 'fantasy_extra.js')), ('/*__EARLY__*/', early), ('/*__PARLAYS__*/', parlays), ('/*__COLLEGE__*/', college), ('/*__DRAFT__*/', draft)]:
        out = out.replace(key, text)
    assert '/*__' not in out, 'unfilled placeholder'
    return out


def main():
    style, page = read('src', 'style.css.html'), body()
    # artifact fragment
    assert page.count("'__BASE__'") == 1
    frag = (f'<!DOCTYPE html>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{TITLE}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
            + FONTS + style + '\n' + page.replace("'__BASE__'", repr(SITE_URL)).replace("'__SITE__'", repr(SITE_URL)))
    open(P('pocket-protector.html'), 'w', encoding='utf-8').write(frag)
    # standalone document
    e = lambda t: _html.escape(t, quote=True)
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'WebSite', 'name': TITLE, 'url': SITE_URL, 'description': DESC}, ensure_ascii=False)
    head = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'<title>{e(HEAD_TITLE)}</title>\n<meta name="description" content="{e(DESC)}">\n'
            f'<link rel="canonical" href="{SITE_URL}">\n<meta name="theme-color" content="#11162A">\n'
            f'<meta property="og:site_name" content="{TITLE}">\n<meta property="og:title" content="{e(HEAD_TITLE)}">\n'
            f'<meta property="og:description" content="{e(DESC)}">\n<meta property="og:type" content="website">\n'
            f'<meta property="og:url" content="{SITE_URL}">\n<meta property="og:image" content="{SITE_URL}share.png">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{TITLE}: NFL picks, pools and fantasy">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n<meta name="twitter:title" content="{e(HEAD_TITLE)}">\n'
            f'<meta name="twitter:description" content="{e(DESC)}">\n<meta name="twitter:image" content="{SITE_URL}share.png">\n'
            f'<link rel="apple-touch-icon" href="apple-touch-icon.png">\n<link rel="icon" href="{FAVICON}">\n'
            f'<script type="application/ld+json">{ld}</script>\n' + FONTS +
            '<style>[hidden]{display:none!important} img{max-width:100%} :root{padding-top:env(safe-area-inset-top,0px)}</style>\n')
    doc = (head + style + '\n</head>\n<body>\n' + page.replace("'__BASE__'", "''").replace("'__SITE__'", repr(SITE_URL)) + '\n' + ANALYTICS + '\n</body>\n</html>\n')
    os.makedirs(P('docs'), exist_ok=True)
    open(P('docs', 'index.html'), 'w', encoding='utf-8').write(doc)
    open(P('docs', '.nojekyll'), 'w').write('')
    # custom domain: GitHub Pages reads docs/CNAME, and the site falls back to github.io if it ever goes missing.
    # It is rewritten on every build (just the domain, as GitHub writes it) and never deleted.
    open(P('docs', 'CNAME'), 'w').write(DOMAIN)
    open(P('docs', 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n')
    # all inline scripts, for a syntax check with `node --check`
    open(P('build_check.js'), 'w', encoding='utf-8').write('\n;\n'.join(re.findall(r'<script>(.*?)</script>', page, re.S)))
    n = gamepages.build(SITE_URL, ANALYTICS, CFG.get('newsletter', {}))
    print(f'{n} game pages · docs/index.html {len(doc):,} bytes · pocket-protector.html {len(frag):,} bytes')


if __name__ == '__main__':
    main()
