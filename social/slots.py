"""Day-by-day cards and drafts for the social pack (social/pack.py --slot mon|tue|wed|thu|fri|sat|sun): every day has at least
one X post and one TikTok post.

Cards render through social/tiktok/render.py (Playwright) in the site's style: X cards 1080x1350, TikTok cards 1080x1920 with
text kept out of TikTok's bottom 320 px and right 140 px. Every number comes from the built data (data/*.json); captions and
newsletter drafts are filled in from the same numbers, so they're ready-to-review drafts. TikTok wording stays fantasy-only
(social/tiktok/README.md); pack.py checks every TikTok card and caption.

Each builder returns a list of assets: dicts with key, kind ('x' | 'tiktok' | 'text' | 'substack'), name, caption or text,
and for cards: png paths, the slides' HTML and their measurements (for the TikTok safe-area check).
"""
import os, re, sys, json, html, datetime, subprocess, glob
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TT, XD = f'{ROOT}/social/tiktok', f'{ROOT}/social/x'
if TT not in sys.path: sys.path.insert(0, TT)
from render import shoot
from teams import NICK
import make_slides as M

e = html.escape
ET = ZoneInfo('America/New_York')
POS_COLOR = {**M.POS_COLOR, 'DL': '#B48CFF', 'LB': '#B48CFF', 'DB': '#B48CFF', 'OL': '#9AA4C7'}
GOLD, MINT, BLUE, PINK = '#FFD23F', '#3DDC97', '#4DA3FF', '#FF5D8F'
TIER = lambda r: GOLD if r >= 90 else MINT if r >= 75 else BLUE if r >= 50 else PINK
TAGS = '#fantasyfootball #fantasyfootballadvice #nfl #fantasy'
STAT_NAME = {'pass_yds': 'passing yds', 'rush_yds': 'rushing yds', 'rec_yds': 'receiving yds'}
sgn = lambda v, d=1: ('+' if v > 0 else '−' if v < 0 else '') + f'{abs(v):.{d}f}'
load = lambda name, default=None: json.load(open(f'{ROOT}/data/{name}')) if os.path.exists(f'{ROOT}/data/{name}') else default


def low1(t):
    """'Feared torn ACL' -> 'feared torn ACL', but 'ACL tear' stays."""
    w = (t or '').split(' ')[0]
    return t if not t or w.isupper() else t[:1].lower() + t[1:]


def fan_long(r):
    f = r.get('fan')
    if not f: return ''
    if f.get('name') == 'Passing game': return 'a downgrade for the passing game' if f.get('down', True) else 'little change for the passing game'
    return f"{f['name']} ({f['why']})"


def fan_short(r):
    f = r.get('fan')
    if not f: return ''
    return 'passing game downgrade' if f.get('name') == 'Passing game' else f['name']


def kick(g):
    return datetime.datetime.strptime(f"{g['day']} {g['time'] or '13:00'}", '%Y-%m-%d %H:%M').replace(tzinfo=ET)


def when(g):
    k = kick(g)
    return k.strftime('%a ') + k.strftime('%-I:%M %p').replace(':00 ', ' ')


def record(games):
    """Model's straight-up record on finished games (ties left out)."""
    done = [g for g in games if g.get('hs') is not None and g['hs'] != g['as']]
    w = sum((g['p'] >= 0.5) == (g['hs'] > g['as']) for g in done)
    return w, len(done) - w


def line_txt(team, pts):
    """'NYJ −3', 'MIA +6', 'NYJ PK' from a team's point spread (negative = favored)."""
    return f"{team} {'PK' if abs(pts) < 0.25 else ('−' if pts < 0 else '+') + f'{abs(pts):g}'}"


PPR = lambda r: ((r.get('pass_yds') or 0) / 25 + 4 * (r.get('pass_td') or 0) - 2 * (r.get('int') or 0) + (r.get('rush_yds') or 0) / 10
                 + 6 * (r.get('rush_td') or 0) + (r.get('rec_yds') or 0) / 10 + 6 * (r.get('rec_td') or 0) + (r.get('rec') or 0))


def fstat(r):
    """A projected fantasy line: '237 pass yds, 13 rush' / '58 rush yds, 2.4 catches' / '5.1 catches, 64 yds'."""
    if r['pos'] == 'QB': return f"{round(r.get('pass_yds') or 0)} pass yds, {round(r.get('rush_yds') or 0)} rush"
    if r['pos'] == 'RB': return f"{round(r.get('rush_yds') or 0)} rush yds, {(r.get('rec') or 0):.1f} catches"
    return f"{(r.get('rec') or 0):.1f} catches, {round(r.get('rec_yds') or 0)} yds"


def clip(t, n):
    """Shorten to n characters on a word boundary, with an ellipsis, so a line never stops mid-thought."""
    t = ' '.join(t.split())
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0].rstrip(',;:') + '…'


def wv_pts(why):
    """Waiver blurb -> the model's projection this week ('10.1'), or None."""
    m = re.search(r'projects ([\d.]+) points this week', why or '')
    return m.group(1) if m else None


def so_far(text):
    """Buy / sell blurb -> (PPR a game so far, projected the rest of the way), or None."""
    m = re.search(r'averaging ([\d.]+) PPR points a game, and the model projects ([\d.]+)', text or '')
    return (m.group(1), m.group(2)) if m else None


# ---------- card markup ----------
CSS = '''
.slide.x{height:1350px;padding:56px 60px 0}
.slide.x .brand{height:60px;gap:14px}.slide.x .brand svg{width:56px;height:56px}.slide.x .brand .word{font-size:36px}
.slide.x .brand .wk{font-size:22px;padding:6px 16px}
.qk{margin-top:30px;font-weight:800;font-size:24px;letter-spacing:.1em;text-transform:uppercase;color:var(--accent)}
.qt{margin-top:6px;font-family:'Inter Display';font-weight:900;font-size:72px;letter-spacing:-.035em;line-height:1.02}
.qs{margin-top:10px;font-size:25px;font-weight:600;color:var(--ink-2);line-height:1.35}
.qg{margin-top:22px}
.qgh{display:flex;align-items:center;gap:14px;margin-bottom:6px}
.qgh i{font-style:normal;font-family:'Inter Display';font-weight:900;font-size:26px;letter-spacing:.06em;padding:5px 14px;border-radius:10px;color:var(--on-accent);background:var(--gc)}
.qgh span{font-size:20px;font-weight:600;color:var(--muted)}
.qr{display:grid;grid-template-columns:76px minmax(0,1fr) auto;gap:18px;align-items:center;padding:10px 0;border-top:1.5px solid var(--line)}
.qb{height:56px;border-radius:14px;display:grid;place-items:center;font-family:'Inter Display';font-weight:900;font-size:28px;color:#0D1120;background:var(--tc);white-space:nowrap}
.qn{min-width:0}
.qn b{display:block;font-weight:800;font-size:28px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.qn small{display:block;margin-top:2px;font-size:20px;font-weight:600;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.qv{text-align:right;font-weight:700;font-size:22px;color:var(--ink-2);max-width:380px;line-height:1.3}
.qv em{display:block;font-style:normal;font-size:19px;color:var(--muted);font-weight:600}
.qcols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:30px;margin-top:22px}
.qcols .qr{grid-template-columns:56px minmax(0,1fr) auto;gap:12px}
.qcols .qb{height:48px;font-size:26px}.qcols .qn b{font-size:25px}.qcols .qv{font-size:22px}
.qr.hunt .qb{background:transparent;border:2px dashed var(--line);color:var(--muted)}
.qf{position:absolute !important;left:60px;right:60px;bottom:40px;display:flex;justify-content:space-between;align-items:flex-end;gap:24px;font-size:19px;color:var(--muted);font-weight:600;line-height:1.35}
.qf .u{color:var(--accent);font-weight:800;font-size:26px;white-space:nowrap}
.slide.tt .qk{margin-top:40px;font-size:28px}.slide.tt .qt{font-size:88px}.slide.tt .qs{font-size:29px}
.slide.tt .qr{grid-template-columns:84px minmax(0,1fr) auto;padding:13px 0}
.slide.tt .qb{height:62px;font-size:32px}.slide.tt .qn b{font-size:33px}.slide.tt .qn small{font-size:23px}
.slide.tt .qv{font-size:24px;max-width:300px}.slide.tt .qv em{font-size:21px}.slide.tt .qgh i{font-size:30px}
.slide.x .qs{font-size:23px}.slide.x .qr{padding:8px 0}.slide.x .qb{height:52px}.slide.x .qn b{font-size:27px}.slide.x .qv{font-size:21px;max-width:440px}
.slide.tt .qg.qbig{margin-top:34px}.slide.tt .qg.qbig .qr{padding:28px 0;grid-template-columns:96px minmax(0,1fr) auto}
.slide.tt .qg.qbig .qb{height:74px;font-size:38px}.slide.tt .qg.qbig .qn b{font-size:40px}.slide.tt .qg.qbig .qn small{font-size:25px;margin-top:4px}
.slide.tt .qg.qbig .qv{font-size:26px;max-width:330px}
.slide.tt .qcols{gap:24px}.slide.tt .qcols .qr{grid-template-columns:54px minmax(0,1fr) auto;gap:10px;padding:12px 0}
.slide.tt .qcols .qb{height:50px;font-size:26px}.slide.tt .qcols .qn b{font-size:27px}.slide.tt .qcols .qv{font-size:22px}
'''


def brand(pill):
    return f'<div class="brand">{M.LOGO}<span class="word">Pocket <b>Protector</b></span><span class="wk">{e(pill)}</span></div>'


def row(badge, color, name, small='', value='', sub='', cls=''):
    return (f'<div class="qr{" " + cls if cls else ""}"><span class="qb" style="--tc:{color}">{e(str(badge))}</span>'
            f'<span class="qn"><b>{e(name)}</b>{f"<small>{e(small)}</small>" if small else ""}</span>'
            f'<span class="qv">{e(value)}{f"<em>{e(sub)}</em>" if sub else ""}</span></div>')


def group(label, color, note, rows):
    return f'<div class="qg qm"><div class="qgh"><i style="--gc:{color}">{e(label)}</i><span>{e(note)}</span></div>{"".join(rows)}</div>'


def x_card(pill, kicker, title, sub, body, foot_left, url):
    return (f'<section class="slide x">{brand(pill)}<div class="qk qm">{e(kicker)}</div><div class="qt qm">{e(title)}</div>'
            f'<p class="qs qm">{e(sub)}</p>{body}<div class="qf"><span>{e(foot_left)}</span><span class="u">{e(url)}</span></div></section>')


def tt_card(pill, kicker, title, sub, body, foot_url, foot_fine):
    return (f'<section class="slide tt"><div class="glow g1"></div>{brand(pill)}<div class="qk qm">{e(kicker)}</div>'
            f'<div class="qt qm">{e(title)}</div><p class="qs qm">{e(sub)}</p>{body}'
            f'<div class="foot"><span class="url">{e(foot_url)}</span><span class="fine">{e(foot_fine)}</span></div></section>')


def render(out_dir, names, cards, size):
    """One PNG per card (names and cards: a string or matching lists)."""
    names, cards = ([names], [cards]) if isinstance(names, str) else (names, cards)
    css = open(f'{TT}/slides.css').read() + CSS
    meas = shoot(cards, names, out_dir, css, size=size, page_name=f'_{names[0]}.html')
    return [os.path.join(out_dir, n + '.png') for n in names], meas


def x_asset(out, name, card, caption, key):
    png, _ = render(os.path.join(out, 'x'), name, card, (1080, 1350))
    return {'key': key, 'kind': 'x', 'name': name, 'png': png, 'caption': caption}


def tt_asset(out, key, names, cards, caption):
    png, meas = render(os.path.join(out, 'tiktok-' + key), names, cards, (1080, 1920))
    return {'key': key, 'kind': 'tiktok', 'name': key, 'png': png, 'caption': caption, 'slides': [cards] if isinstance(cards, str) else cards, 'meas': meas}


# ---------- Monday: Impact Ratings Top 5 & Bottom 5 ----------
def impact_lists(S, IMP):
    thru = int(IMP['thru'])
    rows = sorted(IMP['weeks'].get(str(thru), []), key=lambda r: -(r[4] + r[5] / 10))[:5]   # the site's Top 5: EPA + 10 x WPA
    bottom = (IMP.get('bottom') or {}).get(str(thru))
    if not bottom:   # older player_impact.json: each game's biggest dud
        pre = f"{IMP['season']}_{thru:02d}_"
        bottom = sorted([g['dud'] for k, g in IMP['games'].items() if k.startswith(pre) and g.get('dud')], key=lambda d: (d[4], d[6] + d[7] / 10))
    partial = any(g['wk'] == thru and g['hs'] is None for g in S['games'])
    return thru, rows, bottom[:5], partial


def monday(ctx, out):
    S, IMP, site = ctx['S'], ctx['IMP'], ctx['site']
    thru, top, bot, partial = impact_lists(S, IMP)
    if len(top) < 5 or len(bot) < 3: raise RuntimeError(f'not enough rated players for Week {thru} ({len(top)} top, {len(bot)} bottom)')
    P = IMP['players']
    when_txt = 'Sunday’s games' if partial else f'Week {thru}'
    trow = lambda r: row(r[3], TIER(r[3]), P[r[0]][0], f"{P[r[0]][1]} · {r[1]} vs {r[2]} · {sgn(r[4])} EPA", r[7] or '')
    brow = lambda d: row(d[4], TIER(d[4]), d[1], f"{d[2]} · {d[3]} · {sgn(d[6])} EPA", d[5] or '')
    body = (group('TOP 5', MINT, 'most value added', [trow(r) for r in top]) +
            group('BOTTOM 5', PINK, 'roughest days by featured players', [brow(d) for d in bot]))
    title, sub = 'Who moved the needle', f'Top and bottom 5 from {when_txt} by value added, rated 0–100.'
    x = x_card(f'WEEK {thru} · IMPACT', 'Impact Ratings', title, sub, body,
               'Value added = EPA plus win probability. Rated against every game at the position since 2023.', 'pocketprotector.live/#impact')
    # TikTok: a two-slide carousel (both lists on one 1080x1920 card would run into TikTok's caption area)
    fine = 'Rated 0–100 against every game at the position since 2023'
    tt = [tt_card(f'WEEK {thru}', 'Impact Ratings · 1 of 2', 'Week ' + str(thru) + '’s best', f'The top 5 from {when_txt} by value added: EPA plus win probability.',
                  group('TOP 5', MINT, 'most value added', [trow(r) for r in top]).replace('qg qm', 'qg qm qbig', 1), 'Every player’s rating: link in bio', fine),
          tt_card(f'WEEK {thru}', 'Impact Ratings · 2 of 2', 'Week ' + str(thru) + '’s roughest', f'The bottom 5 from {when_txt}: featured players who hurt their team most.',
                  group('BOTTOM 5', PINK, 'roughest days by featured players', [brow(d) for d in bot]).replace('qg qm', 'qg qm qbig', 1), 'Every player’s rating: link in bio', fine)]
    short = lambda n: n if len(n) <= 18 else n.split(' ')[-1]
    xcap = (f"Week {thru} Impact Ratings 📊\n\nTop 5: {', '.join(short(P[r[0]][0]) for r in top)}\nBottom 5: {', '.join(short(d[1]) for d in bot)}\n\n"
            f"Every player, rated 0–100: {site}#impact")
    tcap = (f"Week {thru}’s best and worst days by our Impact Rating 📊 {P[top[0][0]][0]} led the way at {top[0][3]}, "
            f"while {bot[0][1]} had the roughest day ({bot[0][4]}). Who surprised you? Every player’s rating: link in bio\n{TAGS} #week{thru}")
    return [x_asset(out, f'week{thru}_impact_top_bottom', x, xcap, 'x-impact'),
            tt_asset(out, 'impact', [f'01-week{thru}-impact-top-5', f'02-week{thru}-impact-bottom-5'], tt, tcap)]


# ---------- Tuesday: X thread + Substack draft (the TikTok carousels come from pack.py's waiver and buy/sell sets) ----------
def tuesday_text(ctx, waiver, buy, sell, info):
    """waiver: [(name, label, verdict, key, sub, why)], buy/sell: [(name, key, sub, text)], info: name -> {pos, team}."""
    S, IMP, INJ, site, cw = ctx['S'], ctx['IMP'], ctx['INJ'], ctx['site'], ctx['cw']
    tag = lambda n: f" ({info[n]['pos']}, {info[n]['team']})" if n in info else ''

    def wv(n, label, why):
        pts, adds = wv_pts(why), (f", {label}" if label.endswith('adds') else '')
        return f"• {n}{tag(n)}: {pts} pts this week{adds}" if pts else f"• {n}{tag(n)}"

    def bs(n, text):
        sf = so_far(text)
        return f"• {n}: {sf[0]} → {sf[1]}" if sf else f"• {n}"

    thread = [f"Week {cw} fantasy moves 🧵\n\nWaiver targets, plus who to buy low and sell high, straight from the Pocket Protector model. 👇",
              '2/ Waiver targets (model projection, PPR)\n\n' + '\n'.join(wv(n, label, why) for n, label, _, _, _, why in waiver[:5]),
              '3/ Buy low: PPR points a game so far → what the model projects from here\n\n' + '\n'.join(bs(n, t) for n, _, _, t in buy[:5]),
              '4/ Sell high: so far → projected\n\n' + '\n'.join(bs(n, t) for n, _, _, t in sell[:5]),
              f"5/ Full rankings, the trade calculator and who every injury helps: {site}#fantasy"]
    w, l = record([g for g in S['games'] if g['wk'] == cw - 1])
    sw, sl = record(S['games'])
    thru, top, _, _ = impact_lists(S, IMP)
    P = IMP['players']
    seeds = ctx['seeds']()
    out_rows = [r for r in INJ.get('rows', []) if r.get('counted')]
    skill = [r for r in out_rows if r['pos'] in ('RB', 'WR', 'TE')] + [r for r in out_rows if r['pos'] not in ('QB', 'RB', 'WR', 'TE')]
    inj = [r for r in out_rows if r['pos'] == 'QB'][:2] + skill[:3]   # fantasy readers: quarterbacks, then skill players
    md = [f"# Week {cw}: waiver targets, trade moves and the injuries that matter", '',
          f"*Free every Tuesday from the Pocket Protector model. Everything below is live at [pocketprotector.live]({site}).*", '',
          f"Week {cw - 1} is in the books. The model went {w}-{l} picking winners last week and is {sw}-{sl} on the season. "
          f"Here’s what to do before your waivers run.", '',
          f"## The Week {thru} Impact Top 5", '',
          'Ranked by value added (EPA plus win probability). The Impact Rating grades each game 0–100 against every game at the position since 2023.', '']
    md += [f"{i + 1}. **{P[r[0]][0]}** ({P[r[0]][1]}, {r[1]}): {r[7]} (Impact Rating {r[3]})" for i, r in enumerate(top)] + ['']
    md += ['## Waiver targets', ''] + [f"**{n}**{tag(n)}, {verdict.lower()}: {why}\n" for n, _, verdict, _, _, why in waiver]
    md += ['## Buy low', ''] + [f"**{n}**{tag(n)}: {text}\n" for n, _, _, text in buy]
    md += ['## Sell high', ''] + [f"**{n}**{tag(n)}: {text}\n" for n, _, _, text in sell]
    if inj:
        md += [f'## Injuries that move Week {cw}', '']
        for r in inj:
            fan = f" Fantasy: {fan_long(r)}." if r.get('fan') else ''
            bk = f" {r['backup']['name']} steps in." if r.get('backup') else ''
            md.append(f"- **{r['name']}** ({r['pos']}, {r['team']}, {r['status']}): costs the {NICK.get(r['team'], r['team'])} about "
                      f"{r['pts']:.1f} points in the model.{bk}{fan}")
        md += ['', f"Every injured starter, backup and fantasy pickup: [Injury impact]({site}#injuries)", '']
    if seeds:
        md += [f"## Playoff picture if the season ended today", '']
        for c in ('AFC', 'NFC'):
            md.append(f"**{c}:** " + ', '.join(f"{i + 1}. {t} ({seeds['rec'][t]})" for i, t in enumerate(seeds[c]['seeds'])))
            md.append('')
        md += [f"Pick every remaining game and see the seeds change in the [Playoff Machine]({site}#machine).", '']
    md += ['---', '', f"Pocket Protector is a free NFL model: projections, Impact Ratings, injuries and pools at [pocketprotector.live]({site}). "
           'Projections are estimates, not guarantees.']
    return '\n\n'.join(thread), '\n'.join(md) + '\n'


def tuesday_card(ctx, out, waiver, buy, sell, info):
    """X image for post 1 of the Tuesday thread: waiver targets on top, buy low / sell high side by side."""
    cw = ctx['cw']
    if not (waiver or buy or sell): raise RuntimeError('no waiver or trade targets to show')
    pos = lambda n: (info.get(n) or {}).get('pos', '')
    team = lambda n: (info.get(n) or {}).get('team', '')
    body = ''
    if waiver:
        body += group('WAIVER TARGETS', MINT, 'model projection this week, PPR', [
            row(pos(n) or '·', POS_COLOR.get(pos(n), MINT), n, f"{team(n)} · {label}" if label.endswith('adds') else team(n),
                f"{wv_pts(why)} pts" if wv_pts(why) else verdict, verdict if wv_pts(why) else '') for n, label, verdict, _, _, why in waiver[:4]])

    short = lambda n: n if len(n) <= 16 else f"{n.split()[0][0]}. {' '.join(n.split()[1:])}"   # 'J. Smith-Njigba'

    def col(label, color, rows):
        return group(label, color, '', [row(pos(n) or '·', POS_COLOR.get(pos(n), color), short(n), team(n), f"{so_far(t)[0]} → {so_far(t)[1]}" if so_far(t) else '')
                                        for n, _, _, t in rows[:4]])
    if buy or sell:
        body += (f'<div class="qgh qm" style="margin-top:26px"><span>Trade targets · PPR points a game so far → what the model projects from here</span></div>'
                 f'<div class="qcols" style="margin-top:4px">{col("BUY LOW", BLUE, buy)}{col("SELL HIGH", PINK, sell)}</div>')
    x = x_card(f'WEEK {cw} · FANTASY', 'Fantasy moves', f'Week {cw} fantasy moves', 'Who to add, who to buy low and who to sell high, from our model.',
               body, 'Projections are estimates, not guarantees.', 'pocketprotector.live/#fantasy')
    return x_asset(out, f'week{cw}_fantasy_moves', x, None, 'x-moves')


# ---------- Wednesday: Injury impact and Playoff Machine spotlights ----------
def wednesday(ctx, out):
    S, INJ, site, cw = ctx['S'], ctx['INJ'], ctx['site'], ctx['cw']
    assets = []
    rows = (INJ or {}).get('rows', [])
    if rows:
        # biggest swings first, but at most 4 quarterbacks so other positions make the card too
        qbs = [r for r in rows if r['pos'] == 'QB'][:4]
        top = sorted(qbs + [r for r in rows if r['pos'] != 'QB'][:9 - len(qbs)], key=lambda r: -r['pts'])
        st = lambda r: f"{r['pos']} · {r['team']} · {r['status']}" + (f" ({low1(r['injury'])})" if r.get('injury') and len(r['injury']) < 16 else '')
        body = group('BIGGEST SWINGS', PINK, 'points his team loses in the model', [
            row(sgn(-r['pts']), PINK if r['counted'] else BLUE, r['name'], st(r), f"Next up: {(r.get('backup') or {}).get('name') or '—'}",
                f"Fantasy: {fan_short(r)}" if r.get('fan') else '') for r in top])
        x = x_card(f'WEEK {cw} · INJURIES', 'Injury impact', f'Injuries moving Week {cw}',
                   'How many points each injury costs his team in our model, who steps in, and who gains in fantasy.', body,
                   'Out and doubtful players are in the model’s lines; questionable ones show the cost if they sit.', 'pocketprotector.live/#injuries')
        r0 = top[0]
        xcap = (f"Week {cw} injuries that move the needle 🚑\n\n{r0['name']} ({r0['status'].lower()}) costs the {NICK.get(r0['team'], r0['team'])} about "
                f"{r0['pts']:.1f} points in our model" + (f"; {r0['backup']['name']} steps in" if r0.get('backup') else '') + '.\n\n'
                f"Every injured starter, backup and fantasy pickup: {site}#injuries")
        assets.append(x_asset(out, f'week{cw}_injury_impact', x, xcap, 'x-injuries'))
        skill = [r for r in rows if r['pos'] in ('RB', 'WR', 'TE') and r.get('fan')]
        fan_rows = (skill[:4] + [r for r in rows if r['pos'] == 'QB'][:6 - min(4, len(skill))])[:6] or rows[:6]
        body = group('WHO STEPS UP', MINT, 'and who gets a fantasy boost', [
            row(r['pos'], POS_COLOR.get(r['pos'], BLUE), r['name'], f"{r['team']} · {r['status']}", f"Next up: {(r.get('backup') or {}).get('name') or '—'}",
                ('Passing game downgrade' if r['fan'].get('name') == 'Passing game' else 'Fantasy boost: him' if r['fan']['name'] == (r.get('backup') or {}).get('name')
                 else f"Boost: {r['fan']['name']}") if r.get('fan') else '') for r in fan_rows])
        tt = tt_card(f'WEEK {cw}', 'Injury fallout', f'Week {cw} injury fallout', 'Who’s out, who steps in, and who gets a fantasy boost.', body,
                     'Every injured starter: link in bio', 'Statuses from the official injury report and late news')
        tcap = (f"Week {cw} injury fallout 🚑 Who’s out, who steps in, and who gets a fantasy boost. Who are you adding? Every injured starter: link in bio\n"
                f"{TAGS} #injuryreport #week{cw}")
        assets.append(tt_asset(out, 'injuries', f'week{cw}-injury-fallout', tt, tcap))
    seeds = ctx['seeds']()
    if seeds:
        def col(c):
            s = seeds[c]
            rs = [row(i + 1, GOLD if i == 0 else MINT if i < 4 else BLUE, NICK.get(t, t), '', seeds['rec'][t], 'Bye' if i == 0 else 'Div' if i < 4 else 'Wild card')
                  for i, t in enumerate(s['seeds'])]
            rs += [row('·', 'transparent', NICK.get(t, t), '', seeds['rec'][t], 'in the hunt', cls='hunt') for t in s['hunt']]
            return group(c, BLUE, '', rs)
        body = f'<div class="qcols">{col("AFC")}{col("NFC")}</div>'
        thru = seeds['thru']
        x = x_card(f'THROUGH WEEK {thru}', 'Playoff Machine', 'If the season ended today',
                   'Seeds with every NFL tiebreaker, from our Playoff Machine.', body,
                   'Pick every remaining game and watch the seeds change.', 'pocketprotector.live/#machine')
        line = lambda c: ' '.join(f"{i + 1} {t}" for i, t in enumerate(seeds[c]['seeds']))
        xcap = (f"If the season ended today 🏈\n\nAFC: {line('AFC')}\nNFC: {line('NFC')}\n\n"
                f"Pick every game left and watch the seeds change, with every tiebreaker: {site}#machine")
        assets.append(x_asset(out, f'week{cw}_playoff_picture', x, xcap, 'x-machine'))
        tt = tt_card(f'WEEK {cw}', 'Playoff picture', 'If the season ended today', 'These 14 teams are in, with every NFL tiebreaker.', body,
                     'Build your own bracket: link in bio', f'Records through Week {thru}')
        tcap = (f"If the season ended today, these 14 teams are in 🏈 Is your team safe? Build your own bracket with our Playoff Machine: link in bio\n"
                f"#nfl #nflplayoffs #football #week{cw}")
        assets.append(tt_asset(out, 'playoffs', f'week{cw}-playoff-picture', tt, tcap))
    if not assets: raise RuntimeError('no injury rows and no seeds')
    # lead with the injuries when one moves a line 3+ points, otherwise with the playoff picture
    lead = ('x-injuries', 'injuries') if rows and rows[0]['pts'] >= 3 else ('x-machine', 'playoffs')
    for a in assets: a['lead'] = a['key'] in lead
    return assets


# ---------- Thursday: TNF model pick + top prop lean ----------
def thursday(ctx, out):
    S, news, site, cw, now = ctx['S'], ctx['news'], ctx['site'], ctx['cw'], ctx['now']
    games = [g for g in S['games'] if g['wk'] == cw and g['hs'] is None and kick(g).weekday() == 3 and kick(g) > now]
    if not games: raise RuntimeError(f'no Thursday game left in Week {cw}')
    ep = {x['id']: x for x in (load('early_props.json', {}) or {}).get('games', [])}
    pl = [x for x in (load('prop_log.json', []) or []) if isinstance(x.get('won'), bool)]
    prec = f"{sum(x['won'] for x in pl)}-{sum(not x['won'] for x in pl)}" if pl else ''
    sw, sl = record(S['games'])
    assets = []
    for g in games:
        a, h = g['a'], g['h']
        # injury watch for this game, one line per status (ruled out first), e.g. 'Ruled out: Trey Smith (KC), Jaylon Moore (KC)'
        RANK = {'out': 0, 'ruled out': 0, 'doubtful': 1, 'questionable': 2, 'game-time decision': 2, 'limited': 3, 'good to go': 4, 'active': 4}
        by = {}
        for w in news.get('watch', []):
            if w.get('game') == g['id'] and w.get('player'):
                by.setdefault(w.get('status') or 'Watch', []).append(f"{w['player']}" + (f" ({w['team']})" if w.get('team') else ''))
        notes = [clip(f"{st}: {', '.join(ps)}", 74) for st, ps in sorted(by.items(), key=lambda kv: RANK.get(kv[0].lower(), 3))][:2]
        env = dict(os.environ, PP_X_OUT=os.path.join(out, 'x'))
        r = subprocess.run([sys.executable, 'make_tnf.py', g['id'], *notes], cwd=XD, env=env, capture_output=True, text=True, timeout=300)
        if r.returncode != 0: raise RuntimeError('make_tnf.py failed: ' + (r.stderr or r.stdout)[-300:])
        for f in glob.glob(os.path.join(out, 'x', '*.html')): os.remove(f)
        png = os.path.join(out, 'x', f"week{g['wk']}_{a.lower()}_{h.lower()}.png")
        pick, pp = (a, 1 - g['p']) if g['p'] < 0.5 else (h, g['p'])
        sa, sh = round((g['tot'] - g['m']) / 2), round((g['tot'] + g['m']) / 2)
        leans = (ep.get(g['id']) or {}).get('leans') or []
        lean = max(leans, key=lambda l: l['conf']) if leans else None
        lean_txt = (f"\nTop prop lean: {lean['player']} {lean['side']} {lean['line']:g} {STAT_NAME.get(lean['stat'], lean['stat'])} "
                    f"(model {lean['proj']:.0f})" if lean else '')
        night = kick(g).strftime('%A') + (' night' if kick(g).hour >= 17 else '')
        cap = (f"{night}: {NICK[a]} at {NICK[h]} 🏈\n\nModel: {NICK[pick]} {pp:.0%}, projects {a} {sa}-{sh} {h}{lean_txt}\n"
               f"Model this season: {sw}-{sl}" + (f" · logged props {prec}" if prec else '') + f"\n\nFull preview: {site}")
        assets.append({'key': 'x-tnf', 'kind': 'x', 'name': os.path.basename(png)[:-4], 'png': [png], 'caption': cap})
        # TikTok: the same game as a fantasy preview (no pick, no line: fantasy-only wording)
        fr = sorted([r for r in (load('fantasy.json', {}) or {}).get('games', []) if r['game'] == g['id']], key=lambda r: -PPR(r))[:7]
        if len(fr) >= 4:
            k = kick(g)
            body = group('TOP PROJECTIONS', GOLD, 'projected PPR points tonight', [
                row(r['pos'], POS_COLOR.get(r['pos'], BLUE), r['name'], f"{r['team']} · {fstat(r)}", f"{PPR(r):.1f}", 'pts') for r in fr])
            tt = tt_card(f'WEEK {g["wk"]}', f"{k.strftime('%A')} night fantasy", f"{NICK[a]} @ {NICK[h]}",
                         f"{k.strftime('%A %-I:%M %p').replace(':00 ', ' ')} ET. Who our model projects to score the most tonight.", body,
                         'Full rankings: link in bio', 'Model projections, not guarantees')
            tcap = (f"{NICK[a]} @ {NICK[h]} fantasy preview 🏈 Our model’s top projected players for {k.strftime('%A')} night. Who are you starting? "
                    f"Full rankings: link in bio\n{TAGS} #{'tnf' if k.weekday() == 3 else 'nfl' + k.strftime('%A').lower()} #week{g['wk']}")
            assets.append(tt_asset(out, 'tnf' if len(games) == 1 else f"tnf-{a.lower()}-{h.lower()}",
                                   f"week{g['wk']}-{a.lower()}-{h.lower()}-fantasy", tt, tcap))
    return assets


# ---------- Friday: the model's picks card for X (the rankings carousel comes from pack.py) ----------
def friday_picks(ctx, out):
    S, site, cw = ctx['S'], ctx['site'], ctx['cw']
    env = dict(os.environ, PP_X_OUT=os.path.join(out, 'x'), PP_EXCLUDE=','.join(sorted(ctx['played'])))
    r = subprocess.run([sys.executable, 'make_picks.py', str(cw)], cwd=XD, env=env, capture_output=True, text=True, timeout=300)
    if r.returncode != 0: raise RuntimeError('make_picks.py failed: ' + (r.stderr or r.stdout)[-300:])
    for f in glob.glob(os.path.join(out, 'x', '*.html')): os.remove(f)
    sw, sl = record(S['games'])
    lw, ll = record([g for g in S['games'] if g['wk'] == cw - 1])
    cap = (f"Week {cw} picks from the Pocket Protector model 🏈 Every game left, the side it likes and how sure it is.\n\n"
           f"Last week: {lw}-{ll} · Season: {sw}-{sl}\n\nFull breakdown: {site}")
    return [{'key': 'x-picks', 'kind': 'x', 'name': f'week{cw}_picks', 'png': [os.path.join(out, 'x', f'week{cw}_picks.png')], 'caption': cap}]


# ---------- Saturday: model edge picks (the start/sit carousel comes from pack.py) ----------
def edges(S, cw, now, n=5):
    out = []
    for g in S['games']:
        if g['wk'] != cw or g['hs'] is not None or g.get('mk_spread') is None or kick(g) <= now: continue
        gap = g['m'] - g['mk_spread']   # home margin: model vs. market (positive: the model likes the home side against the line)
        side, spread = (g['h'], -g['mk_spread']) if gap > 0 else (g['a'], g['mk_spread'])
        m = round(g['m'], 1)
        fav_m = (g['h'], -m) if m >= 0 else (g['a'], m)
        fav_l = (g['h'], -g['mk_spread']) if g['mk_spread'] >= 0 else (g['a'], g['mk_spread'])
        out.append(dict(g=g, edge=abs(gap), side=line_txt(side, spread), model=line_txt(*fav_m), line=line_txt(*fav_l)))
    return sorted(out, key=lambda x: -x['edge'])[:n]


def saturday_edges(ctx, out):
    S, site, cw, now = ctx['S'], ctx['site'], ctx['cw'], ctx['now']
    top = edges(S, cw, now)
    if len(top) < 3: raise RuntimeError(f'only {len(top)} games with a betting line left')
    body = group('BIGGEST GAPS', GOLD, 'model vs. the betting line, in points', [
        row(f"{x['edge']:.1f}", GOLD, f"{NICK[x['g']['a']]} @ {NICK[x['g']['h']]}", when(x['g']), f"Edge: {x['side']}", f"Model {x['model']} · line {x['line']}")
        for x in top])
    x = x_card(f'WEEK {cw} · EDGES', 'Model edge picks', 'Where our model disagrees', 'The 5 games where our spread is furthest from the betting line.',
               body, 'Over nine past seasons the model’s sides won about 49% against closing lines. For entertainment.', 'pocketprotector.live/#betting')
    cap = (f"Week {cw} model edge picks 📈 Biggest gaps between our model and the line:\n\n" +
           '\n'.join(f"• {x['side']} ({x['edge']:.1f} pts)" for x in top) + f"\n\nFor fun, not advice. Full board: {site}#betting")
    return [x_asset(out, f'week{cw}_edge_picks', x, cap, 'x-edges')]


# ---------- Sunday: injury locks + survivor pick (Substack draft and an X reminder) ----------
def sunday_text(ctx):
    S, INJ, site, cw, now = ctx['S'], ctx['INJ'], ctx['site'], ctx['cw'], ctx['now']
    left = [g for g in S['games'] if g['wk'] == cw and g['hs'] is None and kick(g) > now]
    sun = [g for g in left if kick(g).weekday() == 6]
    if not sun: raise RuntimeError(f'no Sunday games left in Week {cw}')
    ids = {g['id'] for g in left}
    rows = [r for r in (INJ or {}).get('rows', []) if r.get('game') in ids]
    outs = [r for r in rows if r.get('counted')]
    gtd = [r for r in rows if not r.get('counted')]
    surv = sorted(left, key=lambda g: -max(g['p'], 1 - g['p']))[:3]
    fav = lambda g: (g['h'], g['a'], g['p'], 'vs') if g['p'] >= 0.5 else (g['a'], g['h'], 1 - g['p'], 'at')
    # how often the model's favorites at this confidence have won this season
    done = [g for g in S['games'] if g['hs'] is not None and g['hs'] != g['as']]
    thr = round(max(surv[0]['p'], 1 - surv[0]['p']) - 0.05, 2) if surv else 0.75
    while thr > 0.55 and sum(max(g['p'], 1 - g['p']) >= thr for g in done) < 15: thr = round(thr - 0.05, 2)   # enough games to mean something
    sure = [g for g in done if max(g['p'], 1 - g['p']) >= thr]
    sw = sum((g['p'] >= 0.5) == (g['hs'] > g['as']) for g in sure)
    first = min(kick(g) for g in sun)
    lock_t = first.strftime('%-I:%M %p').replace(':00 ', ' ') + ' ET'

    def line(r):
        bk = f" {r['backup']['name']} steps in." if r.get('backup') else ''
        fan = f" Fantasy: {fan_long(r)}." if r.get('fan') else ''
        return f"- **{r['name']}** ({r['pos']}, {r['team']}) {r['status'].lower()}{(', ' + low1(r['injury'])) if r.get('injury') else ''}.{bk}{fan}"
    t, o, p, vs = fav(surv[0])
    md = [f"# Sunday, Week {cw}: injury locks and a survivor pick", '',
          f"*Your last check before lineups lock at {lock_t}. From the Pocket Protector model; live at [pocketprotector.live]({site}).*", '',
          '## Injury locks: ruled out', '']
    md += [line(r) for r in outs[:10]] or ['- No regular starters ruled out for today’s games yet.']
    md += ['', '## Game-time decisions', '']
    md += [line(r) + ' Have a backup plan.' for r in gtd[:8]] or ['- No regular starters listed as questionable.']
    md += ['', '## Survivor pick', '',
           f"**{NICK[t]}** ({p:.0%} to beat the {NICK[o]}) is the model’s safest pick of the week. Teams the model gives {thr:.0%} or better "
           f"are {sw}-{len(sure) - sw} this season.", '',
           'Also safe: ' + ', '.join(f"{NICK[fav(g)[0]]} ({fav(g)[2]:.0%})" for g in surv[1:]) + '. Already used them? Plan the rest of your season in '
           f"[Pools]({site}#pools).", '',
           '---', '', f"Every projection, injury swing and pick for today: [pocketprotector.live]({site}). Projections are estimates, not guarantees."]
    names = ', '.join(r['name'] for r in outs[:3])
    x = (f"Lineups lock at {lock_t} 🔒\n\n" + (f"Ruled out: {names}{' and more' if len(outs) > 3 else ''}\n" if outs else '') +
         f"Survivor: the model’s safest pick is the {NICK[t]} ({p:.0%})\n\nEvery injury swing and projection: {site}#injuries")
    return '\n'.join(md) + '\n', x


def sunday(ctx, out):
    """Substack draft, the X reminder (now with a card) and a fantasy-only TikTok lineup check."""
    S, INJ, cw, now = ctx['S'], ctx['INJ'], ctx['cw'], ctx['now']
    md, xcap = sunday_text(ctx)
    left = [g for g in S['games'] if g['wk'] == cw and g['hs'] is None and kick(g) > now]
    ids = {g['id'] for g in left}
    rows = [r for r in (INJ or {}).get('rows', []) if r.get('game') in ids]
    skill = lambda rs: [r for r in rs if r['pos'] in ('QB', 'RB', 'WR', 'TE')]
    mix = lambda rs, qb, n: [r for r in rs if r['pos'] == 'QB'][:qb] + [r for r in rs if r['pos'] in ('RB', 'WR', 'TE')][:n - min(qb, sum(r['pos'] == 'QB' for r in rs))]
    outs, gtd = [r for r in rows if r.get('counted')], [r for r in rows if not r.get('counted')]
    first = min(kick(g) for g in left if kick(g).weekday() == 6)
    t1 = first.strftime('%-I:%M %p').replace(':00 ', ' ') + ' ET'
    fav = lambda g: (g['h'], g['a'], g['p'], 'vs') if g['p'] >= 0.5 else (g['a'], g['h'], 1 - g['p'], '@')
    surv = sorted(left, key=lambda g: -max(g['p'], 1 - g['p']))[:3]
    nxt = lambda r: f"Next up: {(r.get('backup') or {}).get('name') or '—'}"
    # X: ruled out (biggest swings, quarterbacks capped) + survivor
    xo = sorted(mix(outs, 3, 5) or outs[:5], key=lambda r: -r['pts'])[:5]
    body = ''
    if xo:
        body += group('RULED OUT', PINK, 'points his team loses in the model', [
            row(sgn(-r['pts']), PINK, r['name'], f"{r['pos']} · {r['team']}" + (f" · {low1(r['injury'])}" if r.get('injury') and len(r['injury']) < 16 else ''),
                nxt(r), ('Fantasy boost: him' if r['fan'].get('name') == (r.get('backup') or {}).get('name') else f"Fantasy: {fan_short(r)}") if r.get('fan') else '') for r in xo])
    if gtd:
        body += group('GAME-TIME DECISIONS', GOLD, 'questionable', [
            row(r['pos'], POS_COLOR.get(r['pos'], GOLD), r['name'], f"{r['team']} · {r['status']}", nxt(r)) for r in (mix(gtd, 1, 3) or gtd[:3])])
    body += group('SURVIVOR', MINT, 'the model’s safest teams today', [
        row(f"{fav(g)[2]:.0%}", MINT, NICK[fav(g)[0]], f"{fav(g)[3]} {NICK[fav(g)[1]]} · {when(g)}") for g in surv])
    x = x_card(f'WEEK {cw} · SUNDAY', 'Before kickoff', f'Lineups lock at {t1}', 'Who’s out, who’s a game-time call, and the safest survivor teams.', body,
               'Statuses from the official injury report and late news.', 'pocketprotector.live/#injuries')
    assets = [{'key': 'substack', 'kind': 'substack', 'name': f'sunday-week-{cw:02d}', 'text': md},
              x_asset(out, f'week{cw}_sunday', x, xcap, 'x-sunday')]
    # TikTok: fantasy-only lineup check (skill players out with their fantasy pivot, game-time calls)
    to = mix(outs, 2, 6)
    tg = mix(gtd, 1, max(0, 7 - len(to)))
    if to or tg:
        piv = lambda r: ('Passing game downgrade' if r['fan'].get('name') == 'Passing game' else 'Fantasy boost: him' if r['fan']['name'] == (r.get('backup') or {}).get('name')
                         else f"Pivot: {r['fan']['name']}") if r.get('fan') else ''
        body = ''
        if to: body += group('OUT TODAY', PINK, 'and who to pivot to', [row(r['pos'], POS_COLOR.get(r['pos'], PINK), r['name'], f"{r['team']} · Out", nxt(r), piv(r)) for r in to])
        if tg: body += group('GAME-TIME CALLS', GOLD, 'have a backup ready', [row(r['pos'], POS_COLOR.get(r['pos'], GOLD), r['name'], f"{r['team']} · {r['status']}", nxt(r)) for r in tg])
        tt = tt_card(f'WEEK {cw}', 'Sunday lineup check', 'Before you set your lineup',
                     f"Who’s out and who’s a game-time call before the {t1} games.", body, 'Every injury: link in bio', 'Statuses from the official injury report and late news')
        tcap = (f"Sunday lineup check 🚨 Who’s out for Week {cw}, who to pivot to, and who’s a game-time call. Who are you starting? Every injury: link in bio\n"
                f"{TAGS} #injuryreport #week{cw}")
        assets.append(tt_asset(out, 'sunday', f'week{cw}-sunday-lineup-check', tt, tcap))
    return assets
