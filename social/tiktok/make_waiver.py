"""Weekly waiver wire TikTok carousel, same style as the buy low / sell high slides.
Run `node export_waiver.js` first (needs a fresh site build), then edit WEEK, ROST_SRC and PICKS below."""
import json, os, html
import pandas as pd
import make_slides as M
from make_slides import LOGO, POS_COLOR, chart, brand, URL, W, LAST_WEEK, e  # reuses the chart and brand bar

WEEK = M.WEEK = 13
ROST_SRC = 'Yahoo, Week 13 waiver article'
OUT = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(OUT, 'waiv.json')))
assert D['cw'] == WEEK, f"waiv.json is for week {D['cw']}; rebuild the site and rerun export_waiver.js"
R = {r['name']: r for r in D['ros']}
TEAM = {'PHI': 'Philadelphia Eagles', 'TEN': 'Tennessee Titans', 'NYG': 'New York Giants', 'JAX': 'Jacksonville Jaguars', 'CIN': 'Cincinnati Bengals'}
NICK = {'ARI': 'Cardinals', 'WAS': 'Commanders', 'SF': '49ers', 'CHI': 'Bears', 'CLE': 'Browns'}
HOME = {'Joe Milton III': False, 'Makai Lemon': False, 'Cam Ward': True, 'Malachi Fields': True, 'Josh Cameron': False, 'Samaje Perine': False}
NOTE = {}  # name -> custom opponent text

# name, Yahoo rostered %, verdict, key stat, key sub, why (every sentence from real stats or a sourced report)
PICKS = [
    ('Joe Milton III', 10, 'Add now', '331 yards, 3 TDs', 'plus a rushing TD in Week 12',
     "Milton has Philadelphia’s job for the rest of the season with Jalen Hurts out. On Thanksgiving in Dallas he threw for 331 yards "
     "and three touchdowns and ran in a fourth for 30.7 points. The model projects 17.9 this week and 16.1 a game after that, the QB15."),
    ('Makai Lemon', 40, 'Add now', '50+ yards in 4 of 5', 'his last five games',
     "The first-round rookie has topped 50 yards in four of his last five games, on 6 to 9 targets each time, and scored in Dallas on "
     "Thanksgiving. The model has him at 9.7 points this week and 9.3 a game the rest of the way, the WR43: a steady flex."),
    ('Cam Ward', 44, 'QB streamer', '19+ points, 4 straight', 'averaging 23.0 in that stretch',
     "Ward has scored 19 or more in four straight games, with at least two total touchdowns in each, and he’s run for 39 to 43 yards "
     "in three of them. The model projects 16.2 points at home this week and 16.1 a game the rest of the way, the QB14."),
    ('Malachi Fields', 6, 'Deep add', '4 catches, 140 yards, 1 TD', 'on a team-high 8 targets in Week 12',
     "Fields broke out against Indianapolis, out-targeting Malik Nabers 8 to 6, and he’s seen at least four targets in every game "
     "since Week 6. The model has him at 8.2 points this week and 8.3 a game the rest of the way, the WR50: a deep-league flex."),
    ('Josh Cameron', 27, 'Flex add', '3 → 7 → 6 targets', 'last three games',
     "With Parker Washington out with a shoulder sprain, Cameron has seen 3, 7 and 6 targets the last three weeks and caught 5 for 58 "
     "yards against Tennessee. The model is cautious at 6.8 points this week, so he’s a bye-week flex while Washington is out."),
    ('Samaje Perine', 43, 'RB depth', '14 carries to Brown’s 12', 'Week 12 vs the Saints',
     "Cincinnati’s backfield is a real split now: Perine out-carried Chase Brown 14 to 12 against New Orleans after scoring 13+ points "
     "in Weeks 10 and 11. The model has him at 8.0 points a game, the RB42, so he’s depth for byes and injuries, not a weekly starter."),
]


def pick_slide(i, name, pct, verdict, key, key_sub, why):
    r = R[name]; w = r['wk']
    first, _, last = name.partition(' ')
    opp = ('vs ' if HOME[name] else 'at ') + NICK[w['opp']]
    opp = NOTE.get(name, opp)
    return f'''
<section class="slide waiv">
  <div class="glow"></div>
  {brand()}
  <div class="tagrow"><span class="tag">#{i} PICKUP</span><span class="count">{e(verdict)}</span><span class="rost"><b>{pct}%</b> rostered</span></div>
  <div class="name"><span class="first">{e(first)}</span><span class="last fit">{e(last)}</span></div>
  <div class="meta"><span class="pos" style="--pc:{POS_COLOR[r['pos']]}">{r['pos']}</span>{e(TEAM[r['team']])}</div>
  <div class="card">
    <div class="nums">
      <div><div class="lab">Week {WEEK}</div><div class="big">{w['pts']:.1f}</div></div>
      <div class="arrow" style="visibility:hidden">→</div>
      <div><div class="lab">Rest of season</div><div class="big">{r['pg']:.1f}</div></div>
      <div class="chg">{r['pos']}{r['rk']}<small>rest of season</small></div>
    </div>
    <div class="clab"><span>Fantasy points by week</span><span class="pl"><i></i>Projected {r['pg']:.1f}</span></div>
    {chart(name, r['pg'], '#FFD23F')}
  </div>
  <div class="key"><b>{e(key)}</b><span>{e(key_sub)} · Week {WEEK} {e(opp)}</span></div>
  <p class="why">{e(why)}</p>
  <div class="foot"><span class="url">{URL}</span><span class="fine">PPR projections · rostered % from {ROST_SRC}</span></div>
</section>'''


def cover():
    rows = ''.join(f'<div class="wl"><span class="n">{i}</span><span class="p" style="--pc:{POS_COLOR[R[n]["pos"]]}">{R[n]["pos"]}</span>{e(n)}<span class="r">{pct}%</span></div>'
                   for i, (n, pct, *_) in enumerate(PICKS, 1))
    return f'''
<section class="slide cover waiv">
  <div class="glow g1" style="background:radial-gradient(circle,var(--accent),transparent 65%)"></div>
  {brand()}
  <div class="kicker">Week {WEEK} fantasy football</div>
  <h2><span>TOP 6</span><span class="y">WAIVER</span><span class="y">PICKUPS</span></h2>
  <p class="sub">Six players on most waiver wires, and what our model thinks of each one.</p>
  <div class="wlist">{rows}</div>
  <div class="swipe">Swipe for the why →</div>
  <div class="foot"><span class="url">{URL}</span><span class="fine">% rostered in Yahoo leagues, Week {WEEK}</span></div>
</section>'''


def end():
    return f'''
<section class="slide end waiv">
  <div class="glow g1" style="background:radial-gradient(circle,var(--accent),transparent 65%)"></div>
  {brand()}
  <div class="endbox">
    <div class="logo-big">{LOGO}</div>
    <h3>Pocket <b>Protector</b></h3>
    <p class="lead">Weekly rankings, usage risers, RB handcuffs and a trade calculator, updated three times a week.</p>
    <div class="urlbox">{URL}</div>
    <p class="fine2">Follow for weekly fantasy moves</p>
  </div>
  <p class="disc">Model projections, not guarantees. PPR scoring; stats through Week {LAST_WEEK}. Rostered % from Yahoo this week and changing fast.</p>
</section>'''


CSS = open(os.path.join(OUT, 'slides.css')).read()
slides = [cover()] + [pick_slide(i, *p) for i, p in enumerate(PICKS, 1)] + [end()]
open(os.path.join(OUT, 'waiver.html'), 'w').write(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(slides)}</body></html>')

from playwright.sync_api import sync_playwright
names = ['00-cover'] + [f'{i:02d}-{n.lower().replace(" ", "-").replace("é", "e")}' for i, (n, *_) in enumerate(PICKS, 1)] + [f'{len(PICKS) + 1:02d}-end']
os.makedirs(os.path.join(OUT, 'waiver'), exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
    pg.goto('file://' + os.path.join(OUT, 'waiver.html'))
    pg.evaluate('''() => document.fonts.ready.then(() => { for (const el of document.querySelectorAll('.fit')) { let s = parseFloat(getComputedStyle(el).fontSize);
        while (el.scrollWidth > el.clientWidth && s > 60) { s -= 2; el.style.fontSize = s + 'px'; } } })''')
    print(pg.evaluate('''() => [...document.querySelectorAll('section.slide')].map((s, i) => { const t = s.getBoundingClientRect().top; let m = 0;
        for (const el of s.querySelectorAll('.why,.swipe,.endbox,.wlist,.key')) m = Math.max(m, el.getBoundingClientRect().bottom - t); return i + ':' + Math.round(m); })'''))
    for el, n in zip(pg.query_selector_all('section.slide'), names):
        el.screenshot(path=os.path.join(OUT, 'waiver', n + '.png'))
    b.close()
print(names)
