"""Shared Playwright renderer for the slideshows: one HTML page, one PNG per <section class="slide">.

shoot() shrinks .fit names until they fit, screenshots each slide and reports how far down each slide's text reaches,
so callers can enforce TikTok's safe area (nothing in the bottom ~320 px or the right ~140 px)."""
import os, re, html as _html

FIT = '''() => document.fonts.ready.then(() => { for (const el of document.querySelectorAll('.fit')) { let s = parseFloat(getComputedStyle(el).fontSize);
    while (el.scrollWidth > el.clientWidth && s > 60) { s -= 2; el.style.fontSize = s + 'px'; } } })'''
MEASURE = '''(sel) => [...document.querySelectorAll('section.slide')].map(s => { const t = s.getBoundingClientRect().top, l = s.getBoundingClientRect().left;
    let b = 0, r = 0; for (const el of s.querySelectorAll(sel)) { const q = el.getBoundingClientRect(); if (!q.width) continue;
    b = Math.max(b, q.bottom - t); r = Math.max(r, q.right - l); }
    const clip = [...s.querySelectorAll('.nm b,.ptitle,.tagrow,.nm small,.fit')].filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent.trim().slice(0, 30));
    return {bottom: Math.round(b), right: Math.round(r), clipped: clip}; })'''
TEXT = '.brand .word,.tagrow,.name,.meta,.card,.key,.why,.cols,.swipe,.endbox,.sub,h2,.wlist,.plist,.ptitle,.kicker,.qm'   # .qm: text blocks on the day-by-day cards (social/slots.py)


def shoot(slides, names, out_dir, css, size=(1080, 1920), page_name='_slides.html'):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    page = os.path.join(out_dir, page_name)
    open(page, 'w').write(f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{"".join(slides)}</body></html>')
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=1)
        pg.goto('file://' + os.path.abspath(page))
        pg.evaluate(FIT)
        m = pg.evaluate(MEASURE, TEXT)
        for el, n in zip(pg.query_selector_all('section.slide'), names):
            el.screenshot(path=os.path.join(out_dir, n + '.png'))
        b.close()
    os.remove(page)
    return [dict(x, name=n) for x, n in zip(m, names)]


def text_of(slides):
    """Visible text of the slides (for the wording check)."""
    t = re.sub(r'<style.*?</style>|<svg.*?</svg>', ' ', ' '.join(slides), flags=re.S)
    return _html.unescape(re.sub(r'<[^>]+>', ' ', t))


slug = lambda n: re.sub(r'[^a-z0-9]+', '-', n.lower().replace('é', 'e').replace('.', '')).strip('-')
