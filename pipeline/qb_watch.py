"""Spot likely starting-QB changes for the coming week and write them up as proposals (data/qb_proposals.json).

A proposal is made when the quarterback the model expects to start is
  - listed Out or Doubtful on the week's official injury report (nflverse), or
  - marked out / doubtful / IR / indefinitely in news.json's watch list, or flagged out for the season in news.json flags,
and no qb_starters entry for that team already covers this week. The replacement is the quarterback the team's news
names as the starter ("Spencer Rattler is QB1", "X will start"), otherwise the team's other quarterback with the most
pass attempts this season. Nothing here edits overrides.json: the GitHub Action opens one pull request per proposal
(branch qb/<team>-wk<week>-<name>), and merging it is the approval. Closing it without merging dismisses it.
"""
import json, os, re, sys, datetime
from zoneinfo import ZoneInfo
import pandas as pd

D = os.path.join(os.path.dirname(__file__), '..', 'data')
ET = ZoneInfo('America/New_York')
SEASON = 2026
FIX = {'SD': 'LAC', 'OAK': 'LV', 'STL': 'LA', 'LAR': 'LA'}
SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')
norm = lambda s: ' '.join(SUFFIX.sub(' ', re.sub(r"[^a-z ]", ' ', str(s or '').lower().replace("'", '').replace('.', ''))).split())
OUTISH = re.compile(r'\bout\b|doubtful|\bIR\b|injured reserve|indefinite|season[- ]ending|out for the (season|year)|torn|will not play|won.t play|ruled out', re.I)
LONG = re.compile(r'season|\bIR\b|injured reserve|torn|indefinite|out for the year|surgery', re.I)
# news notes are filed under the player and leave out the subject: "Starts at QB ..." is about him starting, even when the
# rest of the note mentions someone else's IR stint
STARTS = re.compile(r'^\s*(?:[A-Z][\w.]*\s+){0,2}(starts|starting (?:QB|quarterback)|will start|expected to start|named (the )?starter|remains the starter|is the starter|stays the starter)\b', re.I)
RETURNING = re.compile(r'practice window|designated (for|to) return|activated|return(s|ed)? (to practice|from)|cleared', re.I)
# items in the news feed are written out in full ("... has a multi-week hamstring injury, so QB X will start moving forward")
LONG_ITEM = re.compile(r'multi-week|multiple weeks|several weeks|moving forward|rest of the (season|year)|season-ending|injured reserve|\bIR\b', re.I)
NAMED_START = re.compile(r"\bQB ([A-Z][\w.'-]+(?: [A-Z][\w.'-]+){1,2}) (?:will|is set to|is expected to|gets the|to) start", re.U)
WEEKS = re.compile(r'\bweeks?\s+(\d{1,2})(?:\s*(?:-|to|and|through)\s*(\d{1,2}))?', re.I)
# A starter can change without anyone getting hurt: a benching (ATL started Daniel Jones over a healthy Andy Dalton in
# Week 16 of 2026) or a starter back from injury (MIA's Malik Willis over Kyle McCord). These read a news item for the
# quarterback it says will start; the name has to be one of the team's quarterbacks, or follow "QB" in the item.
_NM = r"((?:QB |quarterback )?[A-Z][\w.'-]+(?: [A-Z][\w.'-]+){0,2})"
START_SAYS = [re.compile(p) for p in (
    r"\b(?:planning|plans?|set|expected|going|decided|opted|chose)\s+to\s+start\s+" + _NM,
    r"\bturn(?:s|ing)?\s+to\s+" + _NM,
    _NM + r"\s+(?:will|is set to|is expected to|is going to|is slated to|gets the (?:call|nod) to|to)\s+start\b",
    _NM + r"\s+(?:has been\s+|was\s+|is\s+)?named\s+(?:the\s+)?(?:starter|starting (?:quarterback|QB)|QB1)",
    r"\bnamed\s+" + _NM + r"\s+(?:the|their|as)\s+(?:starter|starting|QB1)",
    r"\bwill start\s+" + _NM,
    _NM + r"\s+(?:starts\b|is the starter|is (?:the new )?QB1|takes over as (?:the )?(?:starter|QB1))",
)]
IFFY = re.compile(r"\b(if|unless|would|could|might|may|whether)\b", re.I)
TAIL = {'sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'week', 'tonight', 'today', 'against', 'vs'}
MON = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}


def item_date(src, now):
    """The date in a news item's source line ("Adam Schefter, Dec 22"), or None."""
    ms = re.findall(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? (\d{1,2})\b', src or '')
    if not ms: return None
    mon, day = MON[ms[-1][0].lower()], int(ms[-1][1])
    try: d = datetime.date(now.year, mon, day)
    except ValueError: return None
    return d.replace(year=now.year - 1) if d > now.date() + datetime.timedelta(days=1) else d


def named_starter(text, known):
    """The quarterback a news item says will start, as (full name, how it was found), or None.

    `known` is the team's quarterbacks' full names. A name not in it counts only when it is a full name written right
    after "QB" ("planning to start QB Daniel Jones"), the way a newly signed or never-used quarterback shows up."""
    for sent in re.split(r'(?<=[.;])\s+', text or ''):
        if IFFY.search(sent): continue   # "Dalton starts if Penix can't go" is not a decision
        for pat in START_SAYS:
            for m in pat.finditer(sent):
                raw = m.group(1)
                tagged = bool(re.match(r'(QB|quarterback) ', raw))
                cand = norm(re.sub(r'^(QB|quarterback) ', '', raw)).split()
                while cand and cand[-1] in TAIL: cand.pop()   # "QB Daniel Jones Sunday"
                if not cand: continue
                hits = [k for k in known if (lambda kn: cand[-len(kn):] == kn or (len(cand) == 1 and cand[0] == kn[-1]))(norm(k).split())]
                if len(hits) == 1: return hits[0], sent
                if not hits and tagged and len(cand) >= 2:
                    return ' '.join(re.sub(r'^(QB|quarterback) ', '', raw).split()[:len(cand)]), sent
    return None


def note_says_out(note, cw):
    """(out, long_term) for a news note filed under the quarterback the model expects to start in week `cw`.

    Out means the note says he won't play: an IR / season-ending / indefinite note, or an out-ish note that names this week.
    Not out: a note saying he starts, a note about returning from IR (a person decides that one), or a note that only
    mentions weeks that are already over ("through Week 13" in Week 14)."""
    if not note or not OUTISH.search(note) or STARTS.search(note) or RETURNING.search(note):
        return False, False
    wks = [int(x) for m in WEEKS.finditer(note) for x in m.groups() if x]
    if wks and max(wks) < cw:
        return False, False
    long_term = bool(LONG.search(note))
    if long_term or cw in wks or re.search(r'\bthis week\b', note, re.I):
        return True, long_term
    return False, False


def main(now=None, write=True):
    now = now or datetime.datetime.now(ET)
    site = json.load(open(f'{D}/site_data.json'))
    news = json.load(open(f'{D}/news.json'))
    ov = json.load(open(f'{D}/overrides.json'))
    up = [g for g in site['games'] if g['hs'] is None]
    if not up:
        return []
    cw = min(g['wk'] for g in up)
    starters = {}
    for g in up:
        if g['wk'] == cw:
            starters[g['a']] = (g['qa'], g['id']); starters[g['h']] = (g['qh'], g['id'])
    W = pd.read_csv(f'{D}/stats_player_week_{SEASON}.csv', low_memory=False)
    W = W[W.position == 'QB'].copy(); W['team'] = W.team.replace(FIX)
    try:
        inj = pd.read_csv(f'{D}/injuries_{SEASON}.csv'); inj['team'] = inj.team.replace(FIX)
        rep = inj[(inj.week == cw) & (inj.position == 'QB')]
    except FileNotFoundError:
        rep = pd.DataFrame(columns=['team', 'full_name', 'report_status', 'report_primary_injury'])
    # the day of each team's latest finished game: a news item from before it is about an earlier week
    last_game = {}
    try:
        gm = pd.read_csv(f'{D}/games.csv', usecols=['season', 'gameday', 'away_team', 'home_team', 'away_score'])
        gm = gm[(gm.season == SEASON) & gm.away_score.notna()]
        for t in set(gm.away_team) | set(gm.home_team):
            last_game[FIX.get(t, t)] = datetime.date.fromisoformat(gm[(gm.away_team == t) | (gm.home_team == t)].gameday.max())
    except (FileNotFoundError, ValueError):
        pass
    for g in site['games']:   # finals the site already has (overrides.json results) but nflverse may not yet
        if g.get('hs') is not None and g.get('date'):
            for t in (g['a'], g['h']): last_game[t] = max(last_game.get(t, datetime.date.min), datetime.date.fromisoformat(g['date'][:10]))
    names_all = W.groupby('player_display_name').player_name.last().to_dict()
    out = []
    # A team already in qb_starters is still checked: the starter named there can get hurt too (PHI's and PIT's override
    # starters were both ruled out in Week 16 of 2026 and nothing was proposed).
    outs_n = {norm(o) for o in news.get('outs', [])}
    for team, (qb, gid) in sorted(starters.items()):
        if not qb: continue
        why, long_term = [], False
        r = rep[(rep.team == team) & (rep.full_name.map(norm) == norm(qb)) & rep.report_status.isin(['Out', 'Doubtful'])]
        if not r.empty:
            inj_txt = r.report_primary_injury.iloc[0] if isinstance(r.report_primary_injury.iloc[0], str) else ''
            why.append(f"official Week {cw} injury report: {r.report_status.iloc[0]}" + (f' ({inj_txt})' if inj_txt else ''))
        texts = []
        for w in news.get('watch', []):
            if w.get('team') == team and norm(w.get('player')) == norm(qb):
                out_, long_ = note_says_out(f"{w.get('status', '')}: {w.get('note', '')}", cw)
                if out_:
                    why.append(f"news watch: {w.get('status')} — {w.get('note', '')} ({w.get('src', '')})")
                    long_term |= long_
            if w.get('team') == team: texts.append(f"{w.get('status', '')}: {w.get('note', '')}")
        note = next((v for k, v in news.get('flags', {}).items() if norm(k) == norm(qb)), None)
        out_, long_ = note_says_out(note, cw)
        if out_:
            why.append(f'news flag: {note}'); long_term |= long_
        team_items = [i for i in news.get('items', []) if i.get('team') == team]
        if norm(qb) in outs_n:   # the news feed's list of players out for this week
            last = qb.split()[-1] if qb.split()[-1].lower() not in ('jr.', 'jr', 'sr.', 'ii', 'iii', 'iv') else qb.split()[-2]
            item = next((i for i in team_items if last in i.get('text', '')), None)
            why.append('news: listed out' + (f" — {item['text']} ({item.get('src', '')})" if item else ''))
            long_term |= bool(item and LONG_ITEM.search(item.get('text', '')))
        if not why:
            # nobody is hurt, but the newest news since the team's last game may name a different starter
            since = last_game.get(team, (now - datetime.timedelta(days=6)).date())
            known = list(W[W.team == team].player_display_name.unique()) + [qb]
            fresh = [(d, i) for i in team_items for d in [item_date(i.get('src'), now)] if d and since < d <= now.date()]
            for d, i in sorted(fresh, key=lambda x: x[0], reverse=True):   # newest first; the feed's order breaks ties
                hit = named_starter(i.get('text', ''), known)
                if not hit: continue
                name, sent = hit
                if norm(name) != norm(qb):
                    short = names_all.get(name) or f"{name.split()[0][0]}.{name.split()[-1]}"
                    lt = bool(LONG_ITEM.search(i.get('text', '')))
                    out.append({'team': team, 'week': cw, 'game': gid, 'out': qb, 'qb': short, 'name': name, 'through_week': 18 if lt else cw,
                                'why': [f"news names {name} as the starter: {i.get('text', '')} ({i.get('src', '')})"],
                                'how': 'named as the starter in the team news on file',
                                'source': f"Auto-proposal {now:%b %-d}: news names {name} as {team}'s Week {cw} starter over {qb} ({i.get('src', '')})" + (' (long-term)' if lt else ''),
                                'branch': f"qb/{team.lower()}-wk{cw}-{re.sub(r'[^a-z0-9]+', '-', norm(name))}"})
                break   # the newest item that names a starter decides, even when it names the model's own
            continue
        # who replaces him: a QB the team's news names as the starter, else the other QB with the most attempts
        qbs = W[(W.team == team) & (W.player_display_name.map(norm) != norm(qb))]
        cands = qbs.groupby(['player_display_name', 'player_name']).attempts.sum().sort_values(ascending=False)
        texts += [i.get('text', '') for i in news.get('items', []) if i.get('team') == team][:6]
        texts += [v for k, v in news.get('flags', {}).items() if norm(k) in {norm(n) for n, _ in cands.index}]
        flags_n = {norm(k): v for k, v in news.get('flags', {}).items()}
        named = next(((full, short) for (full, short) in cands.index if STARTS.search(flags_n.get(norm(full), ''))), None)
        for t in ([] if named else texts):
            for (full, short) in cands.index:
                if re.search(re.escape(full) + r"[^.;]{0,40}\b(QB1|starter|start|starting|takes over|under center)", t, re.I) or \
                   re.search(r"\b(QB1|starter|start|starting)\b[^.;]{0,25}" + re.escape(full), t, re.I):
                    named = (full, short); break
            if named: break
        if not named:   # a starter the news names who hasn't thrown a pass yet (no stats row): rated from his draft slot
            for i in team_items:
                m = NAMED_START.search(i.get('text', ''))
                if m and norm(m.group(1)) != norm(qb):
                    full = m.group(1); named = (full, f"{full.split()[0][0]}.{full.split()[-1]}"); break
        if named:
            rep_name, rep_short, how = named[0], named[1], 'named as the starter in the team news on file'
        elif len(cands):
            (rep_name, rep_short), att = cands.index[0], int(cands.iloc[0])
            how = f'the other QB with the most pass attempts this season ({att})'
        else:
            continue
        if not r.empty and ((rep.team == team) & (rep.full_name.map(norm) == norm(rep_name)) & rep.report_status.isin(['Out', 'Doubtful'])).any():
            continue   # the backup is hurt too: leave it to a person
        through = 18 if long_term else cw
        out.append({'team': team, 'week': cw, 'game': gid, 'out': qb, 'qb': rep_short, 'name': rep_name, 'through_week': through,
                    'why': why, 'how': how,
                    'source': f"Auto-proposal {now:%b %-d}: {qb} — {why[0]}; {rep_name} is {how}" + (' (long-term)' if long_term else ''),
                    'branch': f"qb/{team.lower()}-wk{cw}-{re.sub(r'[^a-z0-9]+', '-', norm(rep_name))}"})
    if write:
        json.dump({'asof': now.strftime('%a, %b %-d, %-I:%M %p ET'), 'week': cw, 'proposals': out}, open(f'{D}/qb_proposals.json', 'w'), indent=1, ensure_ascii=False)
    print(f'qb watch: {len(out)} proposal(s) for Week {cw}' + ''.join(f"\n  - {p['team']}: {p['out']} -> {p['name']} ({p['why'][0]})" for p in out))
    return out


def apply(branch):
    """Add the proposal for `branch` to overrides.json (used by the Action on the proposal branch)."""
    props = json.load(open(f'{D}/qb_proposals.json'))['proposals']
    p = next(x for x in props if x['branch'] == branch)
    path = f'{D}/overrides.json'
    ov = json.load(open(path))
    ov['qb_starters'].append({'team': p['team'], 'qb': p['qb'], 'name': p['name'], 'through_week': p['through_week'], 'source': p['source']})
    open(path, 'w').write(json.dumps(ov, indent=2, ensure_ascii=False) + '\n')
    body = [f"**{p['team']}: {p['name']} for {p['out']}**, Week {p['week']}" + (' through Week 18' if p['through_week'] == 18 else ' only'), '',
            'Why:'] + [f'- {w}' for w in p['why']] + ['', f"Replacement: {p['name']} ({p['qb']}), {p['how']}.", '',
            'Merging adds this to `qb_starters` in data/overrides.json and the site rebuilds. Close the pull request to ignore it.',
            'Check the source first: if the starter is cleared, or a different backup gets the start, close this or edit the file in the PR.',
            '', '_Opened by the Update site Action (pipeline/qb_watch.py)._']
    open('/tmp/qb_pr_body.md', 'w').write('\n'.join(body) + '\n')
    status = 'doubtful' if all(re.search(r'doubtful', w, re.I) and not re.search(r'\bout\b|\bIR\b|injured reserve|season', w, re.I) for w in p['why']) else 'out'
    title = f"QB change: {p['team']} start {p['name']} in Week {p['week']} ({p['out']} {status})"
    print(title)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'apply':
        apply(sys.argv[2])
    else:
        try:
            main()
        except Exception as e:   # proposals are a convenience: never stop the update
            print('qb watch failed:', type(e).__name__, e)
