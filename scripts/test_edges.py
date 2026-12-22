"""Edge Finder tests: the spec's appendix B vectors (pipeline/edge_lib.py), the JavaScript twins in src/edges.js, and an
offline end-to-end run of pipeline/edges.py on recorded payloads (tests/fixtures/edges). No network.
    python3 scripts/test_edges.py"""
import json, os, subprocess, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
import edge_lib as E

fails = []


def check(name, cond, detail=''):
    print(('ok   ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail and not cond else ''))
    if not cond: fails.append(name)


def close(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol


# ---------- odds ----------
for a, want in ((-240, 0.70588), (198, 0.33557), (-110, 0.52381), (100, 0.5), (-105, 0.51220), (-114, 0.53271)):
    check(f'implied({a}) = {want}', close(E.implied(a), want), E.implied(a))
p1, p2, ov = E.devig(-240, 198)
check('devig(-240, 198) = (0.67779, 0.32221), overround 0.04145', close(p1, 0.67779) and close(p2, 0.32221) and close(ov, 0.04145), (p1, p2, ov))
p1, p2, _ = E.devig(-105, -114)
check('devig(-105, -114) = (0.49021, 0.50979)', close(p1, 0.49021) and close(p2, 0.50979), (p1, p2))
check('devig(-111, -108) over = 0.50327', close(E.devig(-111, -108)[0], 0.50327), E.devig(-111, -108))

# ---------- game gaps ----------
P = {'model': 0.6398, 'kalshi': 0.685, 'polymarket': 0.695, 'books': 0.67779}
g = {(x['a'], x['b']): x for x in E.game_gaps(P, 3.0)}
check('model - kalshi = -4.52', close(g[('model', 'kalshi')]['pts'], -4.52, 0.01))
check('model - books = -3.80', close(g[('model', 'books')]['pts'], -3.80, 0.01))
check('model - polymarket = -5.52', close(g[('model', 'polymarket')]['pts'], -5.52, 0.01))
check('kalshi - books = +0.72', close(g[('kalshi', 'books')]['pts'], 0.72, 0.01))
check('polymarket - books = +1.72', close(g[('polymarket', 'books')]['pts'], 1.72, 0.01))
check('threshold 3: flags True, True, False, False',
      [g[k]['flag'] for k in (('model', 'kalshi'), ('model', 'books'), ('kalshi', 'books'), ('polymarket', 'books'))] == [True, True, False, False])
f5 = [(x['a'], x['b']) for x in E.game_gaps(P, 5.0) if x['flag']]
check('threshold 5: only model vs polymarket flags', f5 == [('model', 'polymarket')], f5)
check('threshold 6: nothing flags', not any(x['flag'] for x in E.game_gaps(P, 6.0)))
check('Kalshi lean edge NE vs ask 0.32 = +4.02', close(E.gap_pts(0.3602, 0.32), 4.02, 0.01))
check('Kalshi lean edge NE vs mid 0.315 = +4.52', close(E.gap_pts(0.3602, 0.315), 4.52, 0.01))
check('lean side is home (NE)', E.lean(0.6398, 0.685) == 'home')
check('Kalshi pair mid MIN 68.5%', close(E.pair_mid(0.68, 0.69, 0.31, 0.32), 0.685))

# ---------- hits and pushes ----------
jj = [79, 44, 33, 58, 74, 86, 74, 219]
om, um, push = E.line_rule(79.5)
check('line 79.5 -> T = 80', om == 80 and um == 79 and push is None)
o, u, n, pu = E.count_hits(jj, *E.kalshi_rule(80))
check('Jefferson T=80: hits 2 of 8 (under 6)', (o, u, n) == (2, 6, 8), (o, u, n))
om, um, push = E.line_rule(6)
o, u, n, pu = E.count_hits([7, 6, 5, 8, 6, 3], om, um, push)
check('integer line 6: over >= 7, under <= 5, 6 is a push', (om, um, push) == (7, 5, 6) and (o, u, n, pu) == (2, 2, 4, 2), (o, u, n, pu))
o, u, n, _ = E.count_hits([44, 48, 71, 30, 35, 22, 38, 33], *E.kalshi_rule(30))
check('Henry T=30: 7 of 8', (o, n) == (7, 8))

# ---------- shrinkage and edges (k = 10) ----------
e = E.prop_edge(7, 8, 'Over', 0.39, 0.46)
check('Henry Over: p_adj 0.625, adj +20.0, raw +45.0, vs ask +16.5',
      close(e['p_adj_side'], 0.625) and close(e['edge_adj_pts'], 20.0, 0.05) and close(e['edge_raw_pts'], 45.0, 0.05) and close(e['edge_vs_price_pts'], 16.5, 0.05), e)
e = E.prop_edge(6, 8, 'Under', 0.49, 0.51)
check('Jefferson Under: p_adj 0.6111, adj +11.1, vs NO ask +10.1',
      close(e['p_adj_side'], 0.6111) and close(e['edge_adj_pts'], 11.1, 0.05) and close(e['edge_vs_price_pts'], 10.1, 0.05), e)
for nm, h, b, a, padj, edge in (('Cousins 2+ TDs', 5, 0.40, 0.43, 0.5083, 9.3), ('Stevenson 50+', 4, 0.51, 0.56, 0.5194, -1.6),
                                ('Cousins 225+', 5, 0.53, 0.57, 0.5833, 3.3)):
    e = E.prop_edge(h, 8, 'Over', b, a)
    check(f'{nm} Over: p_adj {padj}, adj {edge:+}', close(e['p_adj_side'], padj) and close(e['edge_adj_pts'], edge, 0.05), e)

# ---------- Wilson 80% ----------
for h, lo, hi in ((6, 0.524, 0.891), (7, 0.660, 0.962), (5, 0.403, 0.805), (4, 0.294, 0.706)):
    w = E.wilson(h, 8)
    check(f'wilson({h}, 8) = ({lo}, {hi})', close(w[0], lo) and close(w[1], hi), w)

# ---------- tiers ----------
t, _ = E.tier(20.0, thin=E.is_thin(0.39, 0.46, 0), disagree=E.model_disagrees('Over', 0.468, 0.425))
check('Henry Over 30+: A -> thin -> B (model agrees)', t == 'B', t)
t, _ = E.tier(11.1, thin=E.is_thin(0.49, 0.51, 94.28), conflict=bool(E.context_conflict('Under', ['opp_favors_over', 'rising_usage'])),
              disagree=E.model_disagrees('Under', 0.504, 0.500))
check('Jefferson Under 80+: A -> context -> B (model neutral)', t == 'B', t)
t, _ = E.tier(9.3, thin=E.is_thin(0.40, 0.43, 11.18), small=True)
check('Cousins 2+ TDs: B -> team changed -> Watch', t == 'Watch', t)
check('Hockenson model disagrees (0.378 vs 0.425 on an Over)', E.model_disagrees('Over', 0.378, 0.425))
t, _ = E.tier(8.9, thin=E.is_thin(0.40, 0.45, 0), disagree=True)
check('Hockenson Over 50+: B -> thin -> Watch (never below Watch)', t == 'Watch', t)
check('Cousins 225+ (+3.3) and Stevenson (-1.6): no tier', E.tier(3.3)[0] is None and E.tier(-1.6)[0] is None)
check('thin: spread over 5c or volume under 10', E.is_thin(0.40, 0.46, 50) and E.is_thin(0.49, 0.51, 9) and not E.is_thin(0.49, 0.51, 94))

# ---------- teams ----------
check('all 32 team codes map to themselves', all(E.team_code(c) == c for c in E.TEAM_NAMES))
for label, code in (('New England', 'NE'), ('Minnesota', 'MIN'), ('Vikings', 'MIN'), ('Patriots', 'NE'), ('WSH', 'WAS'), ('LAR', 'LA'),
                    ('JAC', 'JAX'), ('LVR', 'LV'), ('Los Angeles Chargers', 'LAC'), ('Los Angeles Rams', 'LA'), ('New York Jets', 'NYJ'),
                    ('NY Giants', 'NYG'), ('49ers', 'SF'), ('Tampa Bay', 'TB'), ('Green Bay Packers', 'GB')):
    check(f'team_code({label!r}) = {code}', E.team_code(label) == code, E.team_code(label))

# ---------- players ----------
check('norm("Aaron Jones Sr.") == norm("Aaron Jones")', E.norm('Aaron Jones Sr.') == E.norm('Aaron Jones'))
C = [{'gsis': '00-0036322', 'name': 'Justin Jefferson', 'team': 'MIN'}, {'gsis': '00-0041075', 'name': 'Justin Jefferson', 'team': 'CLE'}]
check('two Justin Jeffersons resolve by team to 00-0036322', E.resolve_player('Justin Jefferson', 'MIN', C) == '00-0036322')
check('ambiguous match returns None', E.resolve_player('Justin Jefferson', None, C) is None)
check('no match returns None', E.resolve_player('Nobody Here', 'MIN', C) is None)

# ---------- X length ----------
POSTS = ["TNF: Vikings at Patriots 🏈\nModel: Vikings 64%. Kalshi 68.5%. DraftKings (no vig) 67.8%.\nMarket is 4.5 pts higher on MIN than we are. Lean, not a lock: our model hasn't beaten the spread historically.\nMon 1:17 PM ET. Not advice. 21+, 1-800-GAMBLER\npocketprotector.live/#betting",
         "Justin Jefferson rec yds, TNF 📈\nDraftKings line 79.5. He's cleared it in 2 of his last 8 (one was 219). Kalshi: 80+ at 50¢.\nSmall sample, and NE allows the 7th-most WR yards. A lean at best.\nMon 1:17 PM ET. Not advice. 21+, 1-800-GAMBLER\npocketprotector.live/#betting",
         "Hunter Henry: 30+ rec yds in 7 of his last 8 👀\nDraftKings line 28.5. Kalshi 30+: 39¢ bid / 46¢ ask.\nCatch: that market hasn't traded and the spread is 7¢, so the price is shaky. Small sample too.\nMon 1:17 PM ET. Not advice. 21+, 1-800-GAMBLER\npocketprotector.live/#betting"]
lens = [E.x_length(p) for p in POSTS]
check(f'spec posts are 280 or less by X rules {lens}', all(l <= 280 for l in lens) and all(250 <= l for l in lens), lens)
check('a URL counts 23', E.x_length('https://pocketprotector.live/#edges') == 23 and E.x_length('pocketprotector.live/#edges x') == 25)
check('an emoji counts 2', E.x_length('🏈') == 2 and E.x_length('a📈b') == 4)

# ---------- the JavaScript twins (src/edges.js exports them for this test) ----------
js = os.path.join(ROOT, 'src', 'edges.js')
if os.path.exists(js):
    probe = r"""
global.window = {}; global.document = undefined; global.esc = (s) => String(s); global.EDGES = null;
require(process.argv[1]);
const L = window.PP_EDGES_LIB, out = {};
out.x = %s.map(L.xLength);
out.url = L.xLength('https://pocketprotector.live/#edges'); out.emoji = L.xLength('🏈');
out.henry = L.propEdge(7, 8, 'Over', 0.39, 0.46, 10);
out.jj = L.propEdge(6, 8, 'Under', 0.49, 0.51, 10);
out.w = L.wilson(6, 8, 1.2816);
const C = %s;
out.t1 = L.tier(20.0, {thin: L.isThin(0.39, 0.46, 0, C)}, C);
out.t2 = L.tier(9.3, {small: true}, C);
out.t3 = L.tier(3.3, {}, C);
out.hits = L.countHits([7, 6, 5, 8, 6, 3], 7, 5, 6);
console.log(JSON.stringify(out));
""" % (json.dumps(POSTS), json.dumps(E.DEFAULTS))
    r = subprocess.run(['node', '-e', probe, js], capture_output=True, text=True)
    if r.returncode:
        check('src/edges.js loads in node', False, r.stderr[-300:])
    else:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check('JS xLength matches Python on the spec posts', o['x'] == lens, (o['x'], lens))
        check('JS xLength: URL 23, emoji 2', o['url'] == 23 and o['emoji'] == 2)
        check('JS propEdge Henry +20.0 / vs ask +16.5', close(o['henry']['edge_adj_pts'], 20.0, 0.05) and close(o['henry']['edge_vs_price_pts'], 16.5, 0.05))
        check('JS propEdge Jefferson Under +11.1', close(o['jj']['edge_adj_pts'], 11.1, 0.05))
        check('JS wilson(6, 8)', close(o['w'][0], 0.524) and close(o['w'][1], 0.891))
        check('JS tiers: Henry B, Cousins TDs Watch, +3.3 none', o['t1'][0] == 'B' and o['t2'][0] == 'Watch' and o['t3'][0] is None, (o['t1'], o['t2'], o['t3']))
        check('JS pushes excluded', o['hits'] == [2, 2, 4, 2], o['hits'])

# ---------- end to end on recorded payloads ----------
fx = os.path.join(ROOT, 'tests', 'fixtures', 'edges')
if os.path.isdir(fx):
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'edges_fixture_run.py')], capture_output=True, text=True)
    check('edges.py runs offline on the fixtures', r.returncode == 0, (r.stdout + r.stderr)[-600:])
    if r.returncode == 0:
        out = json.loads(r.stdout.strip().splitlines()[-1])
        G = {x['game_id']: x for x in out['games']}
        g = G.get('2026_14_MIN_NE')
        check('fixture game MIN-NE present with model, Kalshi, Polymarket, DraftKings', g is not None and all(g.get(k) for k in ('model', 'kalshi', 'polymarket', 'books')))
        if g:
            gp = {(x['a'], x['b']): x['pts'] for x in g['gaps']}
            check('fixture gaps match the spec', close(gp.get(('model', 'kalshi')), -4.52, 0.01) and close(gp.get(('model', 'polymarket')), -5.52, 0.01)
                  and close(gp.get(('model', 'books')), -3.80, 0.01), gp)
            check('fixture game flagged, lean NE, +4.02 vs Kalshi ask', g['flag'] and g['lean_side'] == 'NE' and close(g['lean_edge_pts'], 4.02, 0.01), (g['flag'], g.get('lean_side'), g.get('lean_edge_pts')))
        PR = {(p['player'], p['stat']): p for p in out['props']}
        jj = PR.get(('Justin Jefferson', 'rec_yds'))
        check('fixture Jefferson: Under 80+, 2/8, +11.1, tier B, line from DraftKings 79.5',
              jj is not None and jj['side'] == 'Under' and jj['threshold'] == 80 and jj['window']['hits'] == 2 and close(jj['edge_adj_pts'], 11.1, 0.05)
              and jj['tier'] == 'B' and jj['line_sources'] and jj['line_sources'][0]['line'] == 79.5, jj and (jj['side'], jj['threshold'], jj['window']['hits'], jj['edge_adj_pts'], jj['tier']))
        hh = PR.get(('Hunter Henry', 'rec_yds'))
        # A -> thin -> B; with Week 1-12 logs MIN allows the 28th-most TE yards (the spec's Week 13 data had 21st), a conflict -> Watch
        want = 'Watch' if 'opp_favors_under' in (hh or {}).get('context', {}).get('flags', []) else 'B'
        check(f'fixture Henry: Over 30+, 7/8, +20.0, thin, tier {want}', hh is not None and hh['side'] == 'Over' and close(hh['edge_adj_pts'], 20.0, 0.05)
              and hh['tier'] == want and 'thin_market' in hh['warnings'], hh and (hh['side'], hh['edge_adj_pts'], hh['tier'], hh['warnings']))
        check('fixture target shares match the spec (Jefferson weeks 8-13)', jj and jj['context'].get('target_share') == [0.321, 0.367, 0.433, 0.209, 0.464, 0.487],
              jj and jj['context'].get('target_share'))
        check('fixture site model: Jefferson p_emp 50.9%, blend 50.4%', jj and close(jj['model']['p_emp'], 0.509, 0.002) and close(jj['model']['p_blend'], 0.504, 0.002),
              jj and jj['model'])
        ct = PR.get(('Kirk Cousins', 'pass_tds'))
        check('fixture Cousins 2+ TDs: team changed -> Watch', ct is not None and ct['window']['team_changed'] and ct['tier'] == 'Watch', ct and (ct['window'], ct['tier']))
        check('no prop without a line source time', all(p['line_sources'] and all(s.get('fetched_et') for s in p['line_sources']) for p in out['props']))
        check('every probability in 0-1 and hits <= n', all(0 <= p['market']['mid'] <= 1 and p['window']['hits'] <= p['window']['n'] for p in out['props']))
        check('no duplicate prop ids', len({p['id'] for p in out['props']}) == len(out['props']))
        check('odds_api source recorded as not connected', out['sources']['odds_api']['ok'] is False and 'ODDS_API_KEY' in (out['sources']['odds_api'].get('reason') or ''))
        check('flagged edges logged once', out.get('_log_new', 0) >= 1 and out.get('_log_new_second_run', 1) == 0, (out.get('_log_new'), out.get('_log_new_second_run')))
        check('graded fixture edge', out.get('_graded', 0) >= 1, out.get('_graded'))
        check('all sources failing keeps the last data, marked stale', out.get('_all_fail_stale') is True, out.get('_all_fail_stale'))

# ---------- track record counts each bet once ----------
os.environ.setdefault('PP_EDGE_FIXTURES', os.path.join(ROOT, 'tests', 'fixtures', 'edges'))
import edges as EG0
LOG = [
    {'id': 'G1:game:PHI', 'type': 'game', 'game_id': 'G1', 'side': 'PHI', 'result': 'win', 'edge_pts': 5, 'clv': 1},
    {'id': 'G1:p1:rec_yds:Over:30', 'type': 'prop', 'game_id': 'G1', 'gsis': 'p1', 'stat': 'rec_yds', 'side': 'Over', 'tier': 'A', 'result': 'win', 'edge_pts': 12, 'clv': 0},
    {'id': 'G1:game:IND', 'type': 'game', 'game_id': 'G1', 'side': 'IND', 'result': 'loss', 'edge_pts': 4, 'clv': 0},          # lean flipped: same game
    {'id': 'G1:p1:rec_yds:Over:25', 'type': 'prop', 'game_id': 'G1', 'gsis': 'p1', 'stat': 'rec_yds', 'side': 'Over', 'tier': 'A', 'result': 'win', 'edge_pts': 11, 'clv': 0},   # another rung
    {'id': 'G1:p1:rec_yds:Under:60', 'type': 'prop', 'game_id': 'G1', 'gsis': 'p1', 'stat': 'rec_yds', 'side': 'Under', 'tier': 'B', 'result': 'loss', 'edge_pts': 6, 'clv': 0},  # other side counts
]
check('mark_dups: a second rung and a flipped lean are repeats', EG0.mark_dups(LOG) == 2 and LOG[2]['dup_of'] == 'G1:game:PHI' and LOG[3]['dup_of'] == 'G1:p1:rec_yds:Over:30',
      [(e['id'], e.get('dup_of')) for e in LOG])
T0 = EG0.track(LOG)
check('track: each bet once (3 bets, 2-1)', T0['all']['n'] == 3 and T0['all']['wins'] == 2 and len(T0['entries']) == 3, T0['all'])
check('mark_dups is idempotent', EG0.mark_dups(LOG) == 2)
check('kalshi_fee: 1.75 cents at 50 cents, 0.63 cents at 10 cents', abs(E.kalshi_fee(0.5) - 0.0175) < 1e-9 and abs(E.kalshi_fee(0.1) - 0.0063) < 1e-9)
TR = EG0.track([{'id': 'a', 'type': 'prop', 'game_id': 'G', 'gsis': 'x', 'stat': 's', 'side': 'Over', 'price': 0.5, 'result': 'win', 'edge_pts': 6},
                {'id': 'b', 'type': 'prop', 'game_id': 'G', 'gsis': 'y', 'stat': 's', 'side': 'Over', 'price': 0.5, 'result': 'loss', 'edge_pts': 6}])
check('track: 1-1 at 50 cents is even before fees and down after', TR['all']['roi_pct'] == 0.0 and TR['all']['roi_after_fees_pct'] < 0, TR['all'])

# ---------- the model's QB vs the news ----------
os.environ.setdefault('PP_EDGE_FIXTURES', os.path.join(ROOT, 'tests', 'fixtures', 'edges'))
import edges as EG
NEWS = {'outs': ['Michael Penix Jr.'], 'items': [{'team': 'ATL', 'tag': 'QB', 'text': 'Falcons QB Michael Penix Jr. is out for Week 14. Andy Dalton starts.', 'src': 'Garafolo, Dec 7'}],
        'watch': [{'team': 'NE', 'player': 'Drake Maye', 'status': 'questionable', 'note': 'ankle', 'src': 'beat writer'}]}
q = EG.qb_news('ATL', 'Michael Penix Jr.', NEWS)
check('qb_news: a QB the news has out is caught, with its source', q is not None and q['status'] == 'out' and q['src'] == 'Garafolo, Dec 7', q)
check('qb_news: questionable QB -> questionable', (EG.qb_news('NE', 'Drake Maye', NEWS) or {}).get('status') == 'questionable', EG.qb_news('NE', 'Drake Maye', NEWS))
check('qb_news: a healthy QB -> None', EG.qb_news('CLE', 'Shedeur Sanders', NEWS) is None)
check('qb_news: same last name on another team is ignored', EG.qb_news('KC', 'Patrick Penix', NEWS) is None)

print('ALL PASS' if not fails else f'{len(fails)} FAILED: ' + '; '.join(fails))
sys.exit(1 if fails else 0)
