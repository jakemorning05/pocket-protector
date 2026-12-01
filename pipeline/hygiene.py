"""Housekeeping for the hand-kept injury and news entries, plus a weekly review note.

python3 hygiene.py expire   (before the model runs) removes entries that are clearly done:
  - overrides.json players_out: one-game outs ("OUT for Thanksgiving", "ruled out vs SF", "Week 12 injury report: OUT")
    once that game is final; entries with "through_week" once that week's game is final; and any out-listed player who
    has since played (snap counts after the date in his source). Trades, releases and long-term injuries stay.
  - overrides.json returning: once its through_week game is final.
  - news.json watch: once the game is final. news.json flags: game-status notes ("questionable", "not guaranteed",
    "starts again if X can't go", ...) once the player's team has finished a game since the note first appeared
    (tracked in data/news_meta.json), and any note whose newest "Week N" is two or more weeks back.
  Everything removed goes to data/hygiene_log.json. qb_starters is never touched.
python3 hygiene.py report   (after the build) writes collab/news/<date>.md for the current week: what was removed, what
  needs a human look (long-term outs past their stated window, QB mismatches, new official-report outs), from nflverse.
"""
import json, os, re, sys, glob, datetime
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
D = f'{ROOT}/data'
ET = ZoneInfo('America/New_York')
SEASON = 2026
FIX = {'SD': 'LAC', 'OAK': 'LV', 'STL': 'LA', 'LAR': 'LA'}
MONTHS = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}

LONG = re.compile(r"season|\bIR\b|injured reserve|\bweeks?\b(?!\s*\d)|month|surgery|traded|released|waived|indefinite|"
                  r"at least|\d+\s*(?:-|to)\s*\d+\s*weeks|\d+\s+games|multiple|suspend", re.I)
SINGLE = re.compile(r"\bout (?:for|in|on) (?:thanksgiving|thursday|friday|saturday|sunday|monday)\b|\bout (?:vs\.?|against|at) \w|"
                    r"\bruled out\b|\bout week \d+\b|:\s*out\s*(?:\(|$)|not traveling|\binactive\b", re.I)
STATUSY = re.compile(r"questionable|doubtful|game[- ]time|\bgtd\b|limited|did not practice|\bdnp\b|expected to (?:play|start|return)|"
                     r"expected back|ruled out|inactive|day[- ]to[- ]day|not guaranteed|protocol|\bthis week\b|tonight|"
                     r"\bif\b.*\b(?:can.?t go|is out|doesn.?t clear|isn.?t cleared|can.?t play)\b|starts? (?:again|sunday|monday|thursday)", re.I)
ONGOING = re.compile(r"rest of (?:the )?(?:season|way|year)|season|\bstarter\b|\bstarting\b|takes over|took over|traded|signed|"
                     r"released|\bbackup\b|\brole\b|\bIR\b|injured reserve|suspend", re.I)
TRADE = re.compile(r"traded|released|waived|signed with|claimed", re.I)
SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')
norm = lambda s: ' '.join(SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', str(s or '').lower().replace("'", '').replace('.', ''))).split())


def src_date(text):
    m = re.search(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})\b', text or '')
    if not m: return None
    mon = MONTHS[m.group(1)[:3].lower()]
    return datetime.date(SEASON if mon >= 7 else SEASON + 1, mon, int(m.group(2)))


def load_games():
    g = pd.read_csv(f'{D}/games.csv', low_memory=False)
    g = g[(g.season == SEASON) & (g.game_type == 'REG')].copy()
    for c in ('home_team', 'away_team'): g[c] = g[c].replace(FIX)
    g['date'] = pd.to_datetime(g.gameday).dt.date
    g['final'] = g.home_score.notna()
    return g


def team_games(g, team):
    return g[(g.home_team == team) | (g.away_team == team)].sort_values('date')


def current_week(g, now):
    kick = pd.to_datetime(g.gameday + ' ' + g.gametime.fillna('13:00')).dt.tz_localize(ET)
    up = g[~g.final & (kick > now - datetime.timedelta(hours=4))]
    return int(up.week.min()) if not up.empty else int(g.week.max())


def played_since(name, team, since, snaps):
    """Did this player log snaps for this team in a game after `since`?"""
    if since is None or snaps is None: return None
    s = snaps[(snaps.team == team) & (snaps.n == norm(name)) & (snaps.date > since) & ((snaps.offense_snaps > 0) | (snaps.defense_snaps > 0))]
    return None if s.empty else int(s.week.max())


def classify(src):
    if TRADE.search(src or ''): return 'trade'
    if LONG.search(src or ''): return 'long'
    if SINGLE.search(src or ''): return 'single'
    return 'unclear'


def expire(now=None, write=True):
    now = now or datetime.datetime.now(ET)
    today = now.date()
    g = load_games()
    cw = current_week(g, now)
    try:
        sn = pd.read_csv(f'{D}/snap_counts_{SEASON}.csv', low_memory=False)
        sn = sn[sn.season == SEASON].merge(g[['game_id', 'date']], on='game_id', how='left')
        sn['team'] = sn.team.replace(FIX); sn['n'] = sn.player.map(norm)
    except FileNotFoundError:
        sn = None
    ov_path, news_path, meta_path, log_path = f'{D}/overrides.json', f'{D}/news.json', f'{D}/news_meta.json', f'{D}/hygiene_log.json'
    ov = json.load(open(ov_path)); news = json.load(open(news_path))
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {'flags': {}}
    removed = []
    stamp = now.strftime('%Y-%m-%d')

    # players_out
    keep = []
    for o in ov.get('players_out', []):
        team, src = o.get('team'), o.get('source', '')
        kind, d = classify(src), src_date(src)
        why = None
        if kind != 'trade':
            tg = team_games(g, team)
            if o.get('through_week') is not None:
                upto = tg[tg.week <= int(o['through_week'])]
                if not upto.empty and upto.final.all(): why = f"through Week {o['through_week']}, and that game is final"
            elif kind == 'single' and d is not None:
                nxt = tg[tg.date >= d].head(1)
                if not nxt.empty and bool(nxt.final.iloc[0]):
                    why = f"one-game out for Week {int(nxt.week.iloc[0])} ({nxt.game_id.iloc[0]}), which is final"
            if why is None:
                wk = played_since(o.get('name'), team, d, sn)
                if wk is not None: why = f'played in Week {wk} after this note'
        if why:
            removed.append({'date': stamp, 'week': cw, 'what': 'players_out', 'team': team, 'name': o.get('name'), 'why': why, 'source': src})
        else:
            keep.append(o)
    ov_changed = len(keep) != len(ov.get('players_out', []))
    ov['players_out'] = keep

    # returning
    keep = []
    for o in ov.get('returning', []):
        tg = team_games(g, o.get('team'))
        upto = tg[tg.week <= int(o.get('through_week', 99))]
        if o.get('through_week') is not None and not upto.empty and upto.final.all():
            removed.append({'date': stamp, 'week': cw, 'what': 'returning', 'team': o.get('team'), 'name': o.get('name'),
                            'why': f"through Week {o['through_week']}, and that game is final", 'source': o.get('source', '')})
        else:
            keep.append(o)
    ov_changed |= len(keep) != len(ov.get('returning', []))
    ov['returning'] = keep

    # news.json watch list
    final = set(g.game_id[g.final])
    known = set(g.game_id)
    keep = [w for w in news.get('watch', []) if w.get('game') in known and w.get('game') not in final]
    for w in news.get('watch', []):
        if w not in keep:
            removed.append({'date': stamp, 'week': cw, 'what': 'watch', 'team': w.get('team'), 'name': w.get('player'),
                            'why': f"{w.get('game')} is final", 'source': w.get('src', '')})
    news_changed = len(keep) != len(news.get('watch', []))
    news['watch'] = keep

    # news.json flags: remember when each note first appeared, then expire game-status notes once the team has played
    team_of = {}
    try:
        W = pd.read_csv(f'{D}/stats_player_week_{SEASON}.csv', low_memory=False).sort_values('week')
        team_of.update({norm(r.player_display_name): r.team for r in W.itertuples()})
    except FileNotFoundError:
        pass
    try:
        team_of.update({norm(p['name']): p['team'] for p in json.load(open(f'{D}/players.json'))['players']})
    except FileNotFoundError:
        pass
    seen = meta.setdefault('flags', {})
    newflags = {}
    for name, note in news.get('flags', {}).items():
        rec = seen.get(name)
        if not rec or rec.get('note') != note:
            rec = seen[name] = {'note': note, 'seen': stamp}
        why = None
        weeks = [int(x) for x in re.findall(r'\bWeek (\d{1,2})\b', note)]
        if weeks and max(weeks) <= cw - 2 and not ONGOING.search(note):
            why = f'about Week {max(weeks)}'
        elif STATUSY.search(note) and not ONGOING.search(note):
            team = team_of.get(norm(name))
            if team:
                since = datetime.date.fromisoformat(rec['seen'])
                done = team_games(g, team)
                done = done[done.final & (done.date >= since)]
                if not done.empty: why = f"game-status note; {team} has played since ({done.game_id.iloc[-1]})"
        if why:
            removed.append({'date': stamp, 'week': cw, 'what': 'flag', 'team': team_of.get(norm(name)), 'name': name, 'why': why, 'source': note})
            seen.pop(name, None)
        else:
            newflags[name] = note
    for name in list(seen):
        if name not in newflags: seen.pop(name)
    news_changed |= len(newflags) != len(news.get('flags', {}))
    news['flags'] = newflags

    if write:
        if ov_changed: open(ov_path, 'w').write(json.dumps(ov, indent=2, ensure_ascii=False) + '\n')
        if news_changed:
            raw = open(news_path).read()
            open(news_path, 'w').write(json.dumps(news, indent=1, ensure_ascii='\\u' in raw or not any(ord(c) > 127 for c in raw)) + '\n')
        json.dump(meta, open(meta_path, 'w'), indent=1, ensure_ascii=False)
        log = json.load(open(log_path)) if os.path.exists(log_path) else []
        log = [x for x in log if x.get('date', '') >= (today - datetime.timedelta(days=60)).isoformat()] + removed
        json.dump(log, open(log_path, 'w'), indent=1, ensure_ascii=False)
    print(f'hygiene: removed {len(removed)} ({", ".join(sorted({r["what"] for r in removed})) or "nothing"}) | Week {cw}')
    for r in removed: print(f"  - {r['what']}: {r['team']} {r['name']} ({r['why']})")
    return removed


def report(now=None):
    """collab/news/<date>.md for the current week (rewritten on each run that week)."""
    now = now or datetime.datetime.now(ET)
    g = load_games(); cw = current_week(g, now)
    ov = json.load(open(f'{D}/overrides.json')); news = json.load(open(f'{D}/news.json'))
    log = json.load(open(f'{D}/hygiene_log.json')) if os.path.exists(f'{D}/hygiene_log.json') else []
    site = json.load(open(f'{D}/site_data.json'))
    L = [f'# Injury and QB check: Week {cw} (auto)', '',
         f"Updated {now.strftime('%a %b %-d, %-I:%M %p ET')} by pipeline/hygiene.py on each site update. It never edits qb_starters; "
         'anything under "Needs a look" is for a person to confirm (sources, then overrides.json / news.json).', '']

    # QB check
    rows = []
    nxt = {}
    for x in site['games']:
        if x['wk'] == cw and x['hs'] is None:
            nxt[x['a']] = (x['qa'], x['id']); nxt[x['h']] = (x['qh'], x['id'])
    inj = None
    try:
        inj = pd.read_csv(f'{D}/injuries_{SEASON}.csv'); inj['team'] = inj.team.replace(FIX)
    except FileNotFoundError:
        pass
    rep = inj[inj.week == cw] if inj is not None else pd.DataFrame()
    over = {}
    for q in ov.get('qb_starters', []):
        if q.get('through_week', 0) >= cw and (q['team'] not in over or q['through_week'] < over[q['team']]['through_week']):
            over[q['team']] = q
    for team in sorted(nxt):
        model_qb, gid = nxt[team]
        tg = team_games(g, team); last = tg[tg.final].tail(1)
        last_qb = None
        if not last.empty:
            r = last.iloc[0]; last_qb = r.home_qb_name if r.home_team == team else r.away_qb_name
        notes = []
        if last_qb and model_qb and norm(last_qb) != norm(model_qb):
            notes.append(f'last start: {last_qb}')
        if not rep.empty and model_qb:
            hit = rep[(rep.team == team) & (rep.full_name.map(norm) == norm(model_qb)) & rep.report_status.isin(['Out', 'Doubtful', 'Questionable'])]
            if not hit.empty: notes.append(f"official report: {hit.report_status.iloc[0]}")
        w = next((w for w in news.get('watch', []) if w.get('game') == gid and norm(w.get('player')) == norm(model_qb)), None)
        if w and re.search(r'out|doubt|protocol|question|dnp|limited|indefinite', w.get('status', ''), re.I):
            notes.append(f"news watch: {w['status']} ({w.get('src', '')})")
        q = over.get(team)
        if q and q['through_week'] == cw: notes.append(f"override ({q['name']}) ends after this week")
        if notes:
            rows.append(f"| {team} | {model_qb} | {'; '.join(notes)} | {q['name'] + ' through Wk ' + str(q['through_week']) if q else ''} |")
    L += ['## QB check', '']
    if rows:
        L += ['| Team | Model starts | Why look | Override |', '|---|---|---|---|'] + rows
    else:
        L += ['Every team\'s projected starter matches its last start, and none is on the injury report.']
    L += ['']

    # QB change proposals (pipeline/qb_watch.py); the Action opens a pull request for each one
    try:
        qp = json.load(open(f'{D}/qb_proposals.json'))
        props = qp['proposals'] if qp.get('week') == cw else []
    except (FileNotFoundError, ValueError, KeyError):
        props = []
    repo = os.environ.get('GITHUB_REPOSITORY', 'jakemorning05/pocket-protector')
    L += ['## QB change proposals', '']
    L += [f"- **{p['team']}: {p['name']} for {p['out']}** (through Week {p['through_week']}). {p['why'][0]}. "
          f"Pull request: branch `{p['branch']}` ([open it](https://github.com/{repo}/compare/main...{p['branch']}?expand=1) if the Action couldn't)."
          for p in props] or ['None this week.']
    L += ['']

    # needs a look: players_out
    look = []
    for o in ov.get('players_out', []):
        src = o.get('source', ''); d = src_date(src); kind = classify(src)
        if kind == 'trade' or d is None: continue
        age = (now.date() - d).days
        m = re.search(r'(\d+)\s*(?:-|to)?\s*(\d+)?\s*weeks', src)
        span = int(m.group(2) or m.group(1)) * 7 if m else (30 if 'month' in src.lower() else None)
        if kind == 'long' and span and age > span:
            look.append(f"- {o['team']} {o['name']}: listed out since {d:%b %-d} ({src.split(':', 1)[-1].strip()}); that window has passed")
        elif kind == 'unclear' and age > 14:
            look.append(f"- {o['team']} {o['name']}: listed out since {d:%b %-d} with no return timeline ({src})")
    outs = news.get('outs', [])
    if outs:
        try:
            sn = pd.read_csv(f'{D}/snap_counts_{SEASON}.csv', low_memory=False)
            rec = sn[(sn.season == SEASON) & (sn.week >= cw - 2) & ((sn.offense_snaps > 0) | (sn.defense_snaps > 0))]
            played = rec.assign(n=rec.player.map(norm)).groupby('n').week.max()
        except FileNotFoundError:
            played = pd.Series(dtype=int)
        back = [f"{n} (played Week {int(played[norm(n)])})" for n in outs if norm(n) in played.index]
        look.append(f"- news.json `outs` (the Fantasy tab leaves these players out; no dates on file): {', '.join(outs)}"
                    + (f". **Logged snaps in the last two weeks (check whether the injury came after):** {', '.join(back)}" if back else ''))
    L += ['## Needs a look', ''] + (look or ['Nothing stale found.']) + ['']

    # official report: new Out / Doubtful players who matter, not yet in players_out
    L += [f'## Official injury report, Week {cw} (nflverse)', '']
    if rep.empty:
        L += ['No report for this week yet (teams file them Wednesday through Friday).', '']
    else:
        try:
            sn = pd.read_csv(f'{D}/snap_counts_{SEASON}.csv', low_memory=False); sn['team'] = sn.team.replace(FIX)
            recent = sn[sn.week >= cw - 3]
            share = recent.assign(n=recent.player.map(norm), s=recent[['offense_pct', 'defense_pct']].max(axis=1)).groupby(['team', 'n']).s.max()
        except FileNotFoundError:
            share = pd.Series(dtype=float)
        prev = inj[(inj.week == cw - 1) & inj.report_status.isin(['Out', 'Doubtful'])] if inj is not None else pd.DataFrame()
        was = set(zip(prev.team, prev.full_name.map(norm))) if not prev.empty else set()
        listed = {(o['team'], norm(o['name'])) for o in ov.get('players_out', [])}
        out = rep[rep.report_status.isin(['Out', 'Doubtful'])].copy()
        out['n'] = out.full_name.map(norm)
        out['share'] = [float(share.get((t, n), 0)) for t, n in zip(out.team, out.n)]
        out = out[(out.share >= 0.5) | out.position.isin(['QB', 'RB', 'WR', 'TE']) & (out.share >= 0.25)]
        out = out.sort_values(['team', 'share'], ascending=[True, False])
        if out.empty:
            L += ['No regulars listed Out or Doubtful yet.', '']
        else:
            L += ['| Team | Player | Pos | Status | Injury | Snap share (last 3) | |', '|---|---|---|---|---|---|---|']
            for r in out.itertuples():
                tag = 'new' if (r.team, r.n) not in was else ''
                tag += (' · in players_out' if (r.team, r.n) in listed else '')
                L.append(f"| {r.team} | {r.full_name} | {r.position} | {r.report_status} | {r.report_primary_injury if isinstance(r.report_primary_injury, str) else ''} | {r.share:.0%} | {tag.strip(' ·')} |")
            L += ['', 'Official Out/Doubtful players already count in the model (pipeline/features.py); players_out is only for news the report misses.', '']

    # removed this week
    mine = [x for x in log if x.get('week') == cw]
    L += [f'## Removed automatically this week ({len(mine)})', '']
    L += [f"- {x['date']} · {x['what']}: {x.get('team') or ''} {x['name']} ({x['why']})" for x in mine] or ['Nothing yet.']
    L += ['']
    text = '\n'.join(L)

    os.makedirs(f'{ROOT}/collab/news', exist_ok=True)
    path = None
    for p in sorted(glob.glob(f'{ROOT}/collab/news/*.md')):
        first = open(p).readline()
        if first.startswith(f'# Injury and QB check: Week {cw} (auto)'):
            path = p
    path = path or f"{ROOT}/collab/news/{now.strftime('%Y-%m-%d')}.md"
    old = open(path).read() if os.path.exists(path) else None
    # rewrite only when something besides the time stamp changed
    strip = lambda t: re.sub(r'^Updated .*? by pipeline', '', t or '', flags=re.M)
    if strip(old) != strip(text):
        open(path, 'w').write(text + '\n')
    print('hygiene report:', os.path.relpath(path, ROOT), '(unchanged)' if strip(old) == strip(text) else '')
    return path


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'expire'
    try:
        expire(write='--dry' not in sys.argv) if cmd == 'expire' else report()
    except Exception as e:   # housekeeping must never stop the update
        print(f'hygiene {cmd} failed:', type(e).__name__, e)
