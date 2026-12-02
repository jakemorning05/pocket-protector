"""Injury Impact tracker (News tab) -> data/injury_impact.json.

For every team's next game: the injured or questionable regulars (50%+ of snaps over their last 3 games, plus starting
QBs), who steps in, how many points the model moves the line, and who gains in fantasy.

How the numbers are built (all from data the site already uses):
- Who counts: the same rules as the model (features.py). Out and Doubtful players on the team's report for its next game
  count; if that report isn't out yet, the previous week's carries forward; late outs come from overrides.json players_out.
  Questionable players are assumed to play, so their swing is shown as "if he sits" and isn't in the line.
- Points: a non-QB out costs his team (his snap share) x the model's injury coefficient (offense and defense separately).
  A quarterback change costs (d_qb + 35 x d_qb_x) x (starter's rating - backup's rating), the model's QB terms.
- Backup: the teammate at the same position with the most snaps among non-starters (<50%) over the last 3 games; for QBs,
  the model's current starter (or the team's next QB by dropbacks).
- Fantasy: teammates' usage in games the player missed this season (targets, or carries + targets for RBs) when there are
  any; otherwise the next back or pass-catcher in line. Defensive injuries point to the opponent: a DB out helps the
  opposing WR1, a front-seven player the opposing RB1. Projections come from data/fantasy.json.
"""
import json, os, re, datetime
from zoneinfo import ZoneInfo
import pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
SEASON = 2026
FIX = {'SD': 'LAC', 'OAK': 'LV', 'STL': 'LA', 'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS', 'LVR': 'LV'}
STARTER = 0.5
GROUP = {'QB': 'QB', 'RB': 'RB', 'HB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'T': 'OL', 'G': 'OL', 'C': 'OL', 'OL': 'OL', 'OT': 'OL', 'OG': 'OL',
         'DE': 'DL', 'DT': 'DL', 'NT': 'DL', 'DL': 'DL', 'OLB': 'LB', 'ILB': 'LB', 'MLB': 'LB', 'LB': 'LB', 'CB': 'DB', 'S': 'DB', 'SS': 'DB', 'FS': 'DB', 'DB': 'DB', 'SAF': 'DB'}
OFF = {'QB', 'RB', 'WR', 'TE', 'OL'}
HURT = re.compile(r'injur|\bACL\b|concussion|\bIR\b|fractur|sprain|torn|surgery|hamstring|ankle|knee|shoulder|protocol|fibula|achilles|broken|\bhurt', re.I)


def norm(n):
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", re.sub(r"[^a-z ]", "", str(n).lower())).strip()


def ppr(r):
    g = lambda k: float(r.get(k) or 0)
    return 0.04 * g('pass_yds') + 4 * g('pass_td') - 2 * g('int') + 0.1 * g('rush_yds') + 6 * g('rush_td') + g('rec') + 0.1 * g('rec_yds') + 6 * g('rec_td')


def main():
    site = json.load(open(f'{D}/site_data.json'))
    cur = json.load(open(f'{D}/current.json'))
    ov = json.load(open(f'{D}/overrides.json'))
    news = json.load(open(f'{D}/news.json'))
    fan = json.load(open(f'{D}/fantasy.json'))
    C = site['coef']
    K_OFF, K_DEF = abs(C.get('d_inj_off', 0)), abs(C.get('d_inj_def', 0))
    K_QB = C.get('d_qb', 0) + 35 * C.get('d_qb_x', 0)

    inj = pd.read_csv(f'{D}/injuries_{SEASON}.csv'); inj['team'] = inj.team.replace(FIX)
    inj = inj[inj.game_type == 'REG']
    sn = pd.read_csv(f'{D}/snap_counts_{SEASON}.csv'); sn['team'] = sn.team.replace(FIX)
    sn = sn[sn.game_type == 'REG'].copy(); sn['key'] = sn.player.map(norm); sn['grp'] = sn.position.map(GROUP)
    st = pd.read_csv(f'{D}/stats_player_week_{SEASON}.csv', low_memory=False)
    st = st[st.season_type == 'REG'].copy(); st['team'] = st.team.replace(FIX); st['key'] = st.player_display_name.map(norm)
    st['grp'] = st.position.map(GROUP)
    for c in ('targets', 'carries', 'attempts'):
        st[c] = st[c].fillna(0)
    try:
        ros = pd.read_csv(f'{D}/roster_{SEASON}.csv'); ros['team'] = ros.team.replace(FIX)
    except FileNotFoundError:
        ros = None
    proj = {}   # this week's fantasy projection by player id (PPR points)
    for r in fan.get('games', []):
        proj.setdefault(r['id'], round(ppr(r), 1))
    watch = {norm(w['player']): w for w in news.get('watch', [])}

    games = [g for g in site['games'] if g.get('hs') is None]
    nxt = {}
    for g in sorted(games, key=lambda g: (g['wk'], g['day'], g['time'])):
        for t, o, home in ((g['a'], g['h'], False), (g['h'], g['a'], True)):
            nxt.setdefault(t, (g, o, home))

    def recent(team, week, key=None):
        x = sn[(sn.team == team) & (sn.week < week) & (sn.week >= week - 3)]
        return x if key is None else x[x.key == key]

    def share_of(team, week, key, peak=False):
        x = recent(team, week, key)
        if not len(x):
            return 0.0, 0.0, ''
        f = (lambda s: float(s.max())) if peak else (lambda s: float(s.mean()))
        return f(x.offense_pct.fillna(0)), f(x.defense_pct.fillna(0)), x.sort_values('week').position.iloc[-1]

    def backup(team, week, c, out_keys):
        """Next man up: same position, the most snaps among non-starters over the last 3 games."""
        side = 'offense_pct' if c['pos'] in OFF else 'defense_pct'
        x = recent(team, week)
        x = x[(x.grp == c['pos']) & ~x.key.isin(out_keys)]
        if not len(x):
            return None
        sh = x.groupby(['key', 'player'])[side].mean().reset_index().sort_values(side, ascending=False)
        bench = sh[sh[side] < STARTER]
        b = (bench if len(bench) else sh).iloc[0]
        return {'name': b.player, 'pos': c['pos'], 'snap': round(float(b[side]), 2)}

    def top_user(team, week, grps, vol, skip=()):
        x = st[(st.team == team) & st.grp.isin(grps) & (st.week < week) & (st.week >= week - 3) & ~st.key.isin(skip)]
        if not len(x):
            return None
        u = x.groupby(['player_id', 'player_display_name', 'grp'])[vol].sum().sum(axis=1).reset_index(name='v').sort_values('v', ascending=False)
        r = u.iloc[0]
        return {'id': r.player_id, 'name': r.player_display_name, 'pos': r.grp, 'team': team, 'per_g': round(float(r.v) / max(1, x.week.nunique()), 1)}

    def beneficiary(team, opp, week, c, out_keys):
        pos = c['pos']
        if pos in ('DB', 'DL', 'LB'):   # the matchup gets easier for the other offense
            u = top_user(opp, week, ['WR'] if pos == 'DB' else ['RB'], ['targets'] if pos == 'DB' else ['carries'])
            if not u:
                return None
            return {'name': u['name'], 'pos': u['pos'], 'team': opp, 'why': 'matchup boost: ' + team + (' secondary' if pos == 'DB' else ' front seven') + ' is down a starter', 'proj': proj.get(u['id'])}
        if pos == 'OL':
            return {'name': opp + ' D/ST', 'pos': 'DST', 'team': opp, 'why': 'facing a backup lineman', 'proj': None}
        vol = ['carries', 'targets'] if pos == 'RB' else ['targets']
        grps = ['RB'] if pos == 'RB' else ['WR', 'TE']
        unit = 'touches' if pos == 'RB' else 'targets'
        # his recent volume: what's up for grabs
        me = st[(st.team == team) & (st.key == c['key']) & (st.week < week) & (st.week >= week - 3)]
        vac = round(float(me[vol].sum().sum()) / max(1, me.week.nunique()), 1) if len(me) else None
        # games he missed this season (team played, he didn't), after his first game with the team
        tw = sorted(st[st.team == team].week.unique())
        mine = sorted(sn[(sn.team == team) & (sn.key == c['key']) & ((sn.offense_pct.fillna(0) > 0) | (sn.defense_pct.fillna(0) > 0))].week.unique())
        if mine:
            missed = [w for w in tw if w > mine[0] and w not in mine and w < week]
            played = [w for w in mine if w < week]
            if missed and len(played) >= 2:
                x = st[(st.team == team) & st.grp.isin(grps) & (st.key != c['key'])]
                best = None
                for (pid, nm, gp), y in x.groupby(['player_id', 'player_display_name', 'grp']):
                    a = y[y.week.isin(missed)]; b = y[y.week.isin(played)]
                    if len(a) < 1 or len(b) < 2:
                        continue
                    gain = a[vol].sum(axis=1).mean() - b[vol].sum(axis=1).mean()
                    if best is None or gain > best[0]:
                        best = (gain, pid, nm, gp, len(a))
                if best and best[0] >= 1.5:
                    return {'name': best[2], 'pos': best[3], 'team': team, 'why': '+' + str(round(best[0], 1)) + ' ' + unit + ' a game in the ' + str(best[4]) + ' game' + ('s' if best[4] > 1 else '') + ' without him',
                            'proj': proj.get(best[1]), 'vac': vac}
        u = top_user(team, week, grps, vol, skip=out_keys)
        if not u:
            return None
        return {'name': u['name'], 'pos': u['pos'], 'team': team, 'why': ('RB2 next in line' if pos == 'RB' else 'next in line') + (' for his ~' + str(vac) + ' ' + unit + ' a game' if vac else ''),
                'proj': proj.get(u['id']), 'vac': vac}

    rows = []
    for team, (g, opp, home) in sorted(nxt.items()):
        nw = g['wk']
        rep = inj[(inj.team == team) & (inj.week == nw)]
        od = rep[rep.report_status.isin(['Out', 'Doubtful'])]
        carried = False
        if not len(od):   # the model carries last week's outs forward until this week's report lists any
            od = inj[(inj.team == team) & (inj.week == nw - 1) & inj.report_status.isin(['Out', 'Doubtful'])]
            carried = len(od) > 0
        qs = rep[rep.report_status == 'Questionable']
        listed = {}
        for r in od.itertuples():
            listed[norm(r.full_name)] = (r, r.report_status, True)
        for r in qs.itertuples():
            listed.setdefault(norm(r.full_name), (r, 'Questionable', False))
        cand = []
        for key, (r, status, counted) in listed.items():
            if r.position == 'QB':
                continue   # quarterbacks are handled below
            o_, d_, pos = share_of(team, nw, key)
            if max(o_, d_) < STARTER:
                continue
            cand.append({'name': r.full_name, 'key': key, 'gsis': r.gsis_id, 'pos': GROUP.get(r.position, GROUP.get(pos, r.position)), 'status': status, 'counted': counted,
                         'carried': counted and carried, 'injury': r.report_primary_injury if isinstance(r.report_primary_injury, str) else '', 'off': o_, 'def': d_})
        for o in ov.get('players_out', []):   # late news the model already counts
            if o.get('team') != team or str(o.get('source', '')).startswith('Traded') or norm(o['name']) in listed:
                continue
            key = norm(o['name'])
            x = recent(team, nw, key)
            if len(x) and (x.position == 'QB').any():
                continue
            o_, d_, pos = share_of(team, nw, key)
            pk_o, pk_d, _ = share_of(team, nw, key, peak=True)
            if max(pk_o, pk_d) < STARTER:
                continue
            why = re.search(r'\(([^)]+)\)', o.get('source', ''))
            note = why.group(1) if why else o.get('source', '').split(':', 1)[-1].strip().split(',')[0]
            sid = st[(st.team == team) & (st.key == key)].player_id
            cand.append({'name': o['name'], 'key': key, 'gsis': sid.iloc[-1] if len(sid) else None, 'pos': GROUP.get(pos, pos), 'status': 'Out', 'counted': True, 'carried': False,
                         'injury': (note[:1].upper() + note[1:]) if note else 'Late news', 'off': o_ if o.get('side', 'off') == 'off' else 0.0, 'def': d_ if o.get('side') == 'def' else 0.0, 'news': True})
        out_keys = {c['key'] for c in cand} | set(listed)

        for c in cand:
            pts = c['off'] * K_OFF + c['def'] * K_DEF
            row = {'team': team, 'opp': opp, 'game': g['id'], 'wk': nw, 'home': home, 'name': c['name'], 'pos': c['pos'], 'status': c['status'], 'injury': c['injury'],
                   'snap': round(max(c['off'], c['def']), 2), 'counted': c['counted'], 'carried': c['carried'], 'news': c.get('news', False), 'pts': round(pts, 2)}
            row['backup'] = backup(team, nw, c, out_keys)
            row['fan'] = beneficiary(team, opp, nw, c, out_keys)
            w = watch.get(c['key'])
            if w:
                row['note'], row['src'] = w.get('note', ''), w.get('src', '')
            rows.append(row)

        # ---------- quarterbacks ----------
        qlist = cur.get('team_qbs', {}).get(team, [])
        id2disp = st.groupby('player_id').player_display_name.last().to_dict()
        now = cur['qb'].get(team, {})
        now_name, now_q = now.get('qb'), now.get('q')
        now_id = next((q['id'] for q in qlist if id2disp.get(q['id']) == now_name), None)
        reg = qlist[0] if qlist and qlist[0]['db'] >= 100 else None
        prior = cur.get('qb_prior', -0.14)
        rep_any = inj[(inj.team == team) & inj.week.isin([nw, nw - 1]) & (inj.position == 'QB') & inj.report_status.notna()]
        rep_status = {norm(r.full_name): (r.report_status, r.report_primary_injury, int(r.week)) for r in rep_any.sort_values('week').itertuples()}
        src = ' | '.join(o.get('source', '') for o in ov.get('qb_starters', []) if o.get('team') == team and nw <= int(o.get('through_week', 18)))
        if reg and now_id and reg['id'] != now_id and now_q is not None:
            rname = id2disp.get(reg['id'], reg['short']); rk = norm(rname)
            # an injury, not a benching or trade: on a report, on the News watch list, or an override note names him as hurt
            last = rname.split()[-1] if rname else '~'
            bit = next((b for b in re.split(r'[|;]', src) if HURT.search(b) and re.search(r'\b' + re.escape(last) + r'\b', b)), '')
            hurt = rk in rep_status or rk in watch or any(norm(r['name']) == rk for r in news.get('injuries', [])) or bool(bit)
            if hurt:
                stt, why, wk_ = rep_status.get(rk, (None, None, None))
                w = watch.get(rk, {})
                ws = w.get('status') or ''
                status = stt or next((k for k in ('Out', 'Doubtful', 'Questionable') if k.lower() in ws.lower()), 'IR' if re.search(r'\bIR\b', ws) else 'Not starting' if w else 'Out')
                pts = K_QB * (reg['q'] - now_q)
                rows.append({'team': team, 'opp': opp, 'game': g['id'], 'wk': nw, 'home': home, 'name': rname, 'pos': 'QB', 'status': status,
                             'injury': why if isinstance(why, str) else (w.get('note', '').split(';')[0][:60] if w else injury_text(bit, last)), 'snap': 1.0, 'counted': True, 'carried': False, 'news': not stt,
                             'pts': round(pts, 2), 'backup': {'name': now_name, 'pos': 'QB', 'q': round(now_q, 3)},
                             'fan': {'name': 'Passing game', 'pos': '', 'team': team, 'why': 'downgrade with the backup' if pts > 0.3 else 'little change', 'down': pts > 0.3},
                             'qb': {'starter_q': reg['q'], 'backup_q': round(now_q, 3)}, **({'note': w.get('note', ''), 'src': w.get('src', '')} if w else {})})
        if now_name:
            nk = norm(now_name)
            stt = rep_status.get(nk)
            if stt and stt[2] == nw and stt[0] in ('Out', 'Doubtful', 'Questionable'):
                others = [q for q in qlist if q['id'] != now_id]
                if others:
                    b = others[0]; bname, bq = id2disp.get(b['id'], b['short']), b['q']
                else:
                    bname, bq = qb2_from_roster(ros, team, now_name), prior
                pts = K_QB * ((now_q or prior) - bq)
                w = watch.get(nk, {})
                rows.append({'team': team, 'opp': opp, 'game': g['id'], 'wk': nw, 'home': home, 'name': now_name, 'pos': 'QB', 'status': stt[0],
                             'injury': stt[1] if isinstance(stt[1], str) else '', 'snap': 1.0, 'counted': False, 'carried': False, 'news': False, 'pts': round(pts, 2),
                             'backup': {'name': bname, 'pos': 'QB', 'q': round(bq, 3)} if bname else None,
                             'fan': {'name': 'Passing game', 'pos': '', 'team': team, 'why': 'downgrade if the backup plays', 'down': True},
                             **({'note': w.get('note', ''), 'src': w.get('src', '')} if w else {})})

    # model's whole injury cost per team for its next game (every out player, not just regulars) + any QB change in the line
    team_cost = {}
    for t, (g, o, home) in nxt.items():
        il = cur.get('inj', {}).get(t) or [0, 0]
        qb_rows = [r for r in rows if r['team'] == t and r['pos'] == 'QB' and r['counted']]
        team_cost[t] = round(il[0] * K_OFF + il[1] * K_DEF + sum(r['pts'] for r in qb_rows), 2)
    gl = []
    for gid in sorted({g['id'] for g, _, _ in nxt.values()}):
        g = next(x for x in games if x['id'] == gid)
        a, h = team_cost.get(g['a'], 0), team_cost.get(g['h'], 0)
        gl.append({'id': gid, 'wk': g['wk'], 'a': g['a'], 'h': g['h'], 'day': g['day'], 'time': g['time'], 'lost_a': a, 'lost_h': h, 'net': round(a - h, 2)})
    gl.sort(key=lambda x: -abs(x['net']))
    rows.sort(key=lambda r: (-r['pts'], r['team']))
    out = {'asof': datetime.datetime.now(ZoneInfo('America/New_York')).strftime('%a, %b %-d'), 'report_week': int(inj.week.max()),
           'k': {'off': round(K_OFF, 3), 'def': round(K_DEF, 3), 'qb': round(K_QB, 2)}, 'games': gl, 'rows': rows}
    # stable file between runs with nothing new (asof only changes when the content does)
    try:
        old = json.load(open(f'{D}/injury_impact.json'))
        if {k: v for k, v in old.items() if k != 'asof'} == {k: v for k, v in json.loads(json.dumps(out)).items() if k != 'asof'}:
            out['asof'] = old['asof']
    except (FileNotFoundError, ValueError):
        pass
    json.dump(out, open(f'{D}/injury_impact.json', 'w'), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    print(f"injury_impact.json: {len(rows)} injured regulars across {len({r['team'] for r in rows})} teams "
          f"({sum(r['counted'] for r in rows)} in the model's lines, {sum(not r['counted'] for r in rows)} questionable)")



def injury_text(seg, last):
    """'Willis (groin) to IR' -> 'Groin'; 'feared torn ACL (Week 12)' -> 'Feared torn ACL'."""
    m = re.search(re.escape(last) + r'\s*\(([^)]+)\)', seg)
    if not m:
        m = re.search(r'((?:feared |likely |possible |season-ending )?(?:torn |broken |fractured |sprained |high )?(?:ACL|UCL|MCL|fibula|ankle|knee|shoulder|hamstring|concussion|groin|achilles|foot|hand|wrist|rib|calf|back|injury|surgery|protocol))', seg, re.I)
    t = m.group(1).strip() if m else ''
    return t[:1].upper() + t[1:60]


def qb2_from_roster(ros, team, starter):
    if ros is None or 'position' not in ros:
        return None
    x = ros[(ros.team == team) & (ros.position == 'QB') & (ros.full_name.map(norm) != norm(starter))]
    if 'status' in x:
        x = x[x.status.isin(['ACT', 'Active'])] if x.status.isin(['ACT', 'Active']).any() else x
    return x.full_name.iloc[0] if len(x) else None


if __name__ == '__main__':
    main()
