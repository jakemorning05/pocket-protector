(() => { const s = document.createElement('style'); s.textContent = `.edhead h2{margin-bottom: 6px}.eddisc{font-size: 0.74rem;line-height: 1.4;color: var(--ink-2);background: var(--surface);border: 1px solid var(--line);border-left: 3px solid var(--accent);border-radius: var(--r-sm);padding: 8px 10px;margin: 0}.eddisc a{color: var(--link)}.edsrcs{display: flex;flex-wrap: wrap;gap: 6px;margin: 10px 0 4px}.edsrc{font-size: 0.76rem;color: var(--ink-2);background: var(--surface);border: 1px solid var(--line);border-radius: 999px;padding: 3px 10px}.edsrc b{color: var(--ink);font-weight: 700}.edsrc.stale{border-color: var(--pen-orange)}.edsrc.off{color: var(--muted);border-style: dashed}.edstale{font-size: 0.85rem;color: var(--ink);border: 1px solid var(--pen-orange);border-radius: var(--r-sm);padding: 8px 10px}.edhow{margin: 8px 0}.edhow summary,.eddet summary{cursor: pointer;color: var(--link);font-size: 0.88rem}.edhow p{margin-top: 8px}.edctl{flex-wrap: wrap;align-items: end;gap: 10px 14px}.edctl .field{min-width: 120px;flex: 0 1 160px}.edslider{flex: 1 1 280px !important}.edslider input{padding: 0;accent-color: var(--accent)}.edchk{display: inline-flex;gap: 6px;align-items: center;padding-bottom: 10px}.edgames{display: grid;gap: 12px}@media (min-width: 900px){.edgames{grid-template-columns: 1fr 1fr}}.edgame.flagged{border-color: var(--accent)}.edghead{display: flex;flex-wrap: wrap;align-items: baseline;gap: 8px 12px}.edghead h3{margin: 0}.edflag{font-size: 0.72rem;font-weight: 800;letter-spacing: 0.06em;text-transform: uppercase;color: var(--on-accent);background: var(--accent);border-radius: 999px;padding: 2px 8px}.edbar{margin: 14px 0 6px}.edtrack{position: relative;height: 60px;border-radius: 6px;background: var(--surface-2);border: 1px solid var(--line)}.ed50{position: absolute;left: 50%;top: 0;bottom: 0;border-left: 1px dashed var(--line-strong)}.edmk{position: absolute;transform: translateX(-50%);width: 14px;height: 14px;border-radius: 50%;display: grid;place-items: center}.edmk b{font-size: 0.55rem;line-height: 1}.ed-model.edmk{background: var(--accent);color: var(--on-accent);top: 1px}.ed-kalshi.edmk{background: var(--pen-sky);color: #04121f;top: 15px}.ed-polymarket.edmk{background: var(--pen-pink);color: #1f0410;top: 29px}.ed-books.edmk{background: var(--pen-mint);color: #04170d;top: 43px}.edaxis{display: flex;justify-content: space-between;font-size: 0.7rem;color: var(--muted);margin-top: 4px}.ednums{display: flex;flex-wrap: wrap;gap: 4px 14px;font-size: 0.86rem;margin: 8px 0}.ednum b{font-weight: 700}.ednum::before{content: '';display: inline-block;width: 8px;height: 8px;border-radius: 50%;margin-right: 5px;vertical-align: 1px}.ednum.ed-model::before{background: var(--accent)}.ednum.ed-kalshi::before{background: var(--pen-sky)}.ednum.ed-polymarket::before{background: var(--pen-pink)}.ednum.ed-books::before{background: var(--pen-mint)}.edchips{display: flex;flex-wrap: wrap;gap: 6px}.edchip{font-size: 0.76rem;border: 1px solid var(--line);border-radius: 999px;padding: 3px 9px;color: var(--ink-2);font-variant-numeric: tabular-nums}.edchip.on{border-color: var(--accent);color: var(--ink);font-weight: 700}.edchip.on.venue{border-color: var(--pen-sky)}.edlean{margin: 10px 0 6px;font-size: 0.9rem}.edpost{margin: 6px 0}.eddet{margin-top: 8px}.eddet table{margin-top: 6px;font-size: 0.85rem}#view-edges>*{min-width: 0}.edwrap{overflow-x: auto;-webkit-overflow-scrolling: touch;max-width: 100%;position: relative}.edtbl td,.edtbl th{vertical-align: top}.edtbl td{white-space: normal}.edtbl td:first-child,.edtbl th:first-child{min-width: 118px;position: sticky;left: 0;z-index: 1;background: var(--bg)}.edx>td:first-child{position: static}.tiny{font-size: 0.72rem}.ededge{font-size: 1.02rem}.edtier{display: inline-block;min-width: 1.9em;text-align: center;font-weight: 800;border-radius: 6px;padding: 2px 6px;border: 1px solid var(--line-strong)}.edtier.ta{background: var(--accent);color: var(--on-accent);border-color: var(--accent)}.edtier.tb{border-color: var(--accent);color: var(--ink)}.edtier.twatch{font-size: 0.7rem;color: var(--ink-2)}.edrow.watch td{opacity: 0.85}.edwarn{white-space: nowrap}.edw{display: inline-grid;place-items: center;width: 20px;height: 20px;margin-right: 3px;border-radius: 50%;border: 1px solid var(--pen-orange);color: var(--ink);font-size: 0.72rem;font-weight: 800;cursor: help}.edexp{width: 30px;height: 30px;border-radius: 50%;border: 1px solid var(--line-strong);background: var(--surface-2);color: var(--ink);cursor: pointer;font-weight: 800}.edx>td{background: var(--bg-2)}.edvals{display: flex;flex-wrap: wrap;gap: 6px;margin: 4px 0 10px}.edv{display: grid;text-align: center;min-width: 54px;padding: 4px 6px;border-radius: 8px;border: 1px solid var(--line);font-weight: 700;font-variant-numeric: tabular-nums}.edv small{font-weight: 500;font-size: 0.64rem;color: var(--muted)}.edv.hit{border-color: var(--accent);background: var(--accent-weak)}.edv.dnp{color: var(--muted);border-style: dashed;font-weight: 500}.edctx{display: grid;grid-template-columns: minmax(110px,max-content) 1fr;gap: 4px 12px;font-size: 0.85rem;margin: 0 0 8px}.edctx dt{color: var(--muted);font-weight: 700}.edctx dd{margin: 0;white-space: normal}.edfoot{margin-top: 16px}.eddlg{max-width: 560px;width: calc(100% - 24px);border: 1px solid var(--line-strong);border-radius: var(--r);background: var(--surface);color: var(--ink);padding: 18px}.eddlg::backdrop{background: rgba(0,0,0,0.6)}.eddlg textarea{width: 100%;font: inherit;font-size: 0.92rem;padding: 10px;border-radius: 12px;border: 1px solid var(--line-strong);background: var(--surface-2);color: var(--ink);resize: vertical}.eddlg .edbtns{display: flex;flex-wrap: wrap;gap: 8px;margin-top: 10px}.eddlg a.btn{text-decoration: none;color: var(--ink)}.edover{color: var(--bad);font-weight: 700}.sr{position: absolute;width: 1px;height: 1px;overflow: hidden;clip: rect(0 0 0 0);white-space: nowrap}@media (max-width: 640px){.edtbl td,.edtbl th{padding: 7px 4px}.edctx{grid-template-columns: 1fr}.edctx dt{margin-top: 4px}}.edqbw{margin:.5rem 0;padding:.5rem .65rem;border-left:3px solid var(--bad);background:color-mix(in srgb,var(--bad) 10%,transparent);color:var(--ink);font-size:.85rem;line-height:1.35}`; document.head.appendChild(s); })();
// ---------- Edge Finder (#edges): model vs. Kalshi, Polymarket and sportsbook prices, and player-prop hit rates against
// this week's line. Data: data/edges.json (pipeline/edges.py), loaded with this module on first visit. Nothing here calls a
// third party: every price was fetched by the GitHub Action and is shown with its source and time.
(() => {
  // ---- math twins of pipeline/edge_lib.py (scripts/test_edges.py checks they agree) ----
  const mid = (b, a) => (b + a) / 2;
  const shrink = (h, n, p, k) => (h + k * p) / (n + k);
  function wilson(h, n, z) {
    if (n <= 0) return [0, 1];
    const p = h / n, den = 1 + z * z / n, c = (p + z * z / (2 * n)) / den, half = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den;
    return [Math.max(0, c - half), Math.min(1, c + half)];
  }
  function propEdge(h, n, side, bid, ask, k, z = 1.2816) {
    const m = mid(bid, ask), pm = side === 'Over' ? m : 1 - m, paid = side === 'Over' ? ask : 1 - bid, pa = shrink(h, n, pm, k);
    return { p_mkt: pm, paid, hit_rate_side: n ? h / n : null, p_adj_side: pa, edge_raw_pts: n ? 100 * (h / n - pm) : null,
      edge_adj_pts: 100 * (pa - pm), edge_vs_price_pts: 100 * (pa - paid), wilson80_side: wilson(h, n, z) };
  }
  function countHits(vals, overMin, underMax, push) {
    const v = vals.filter((x) => x != null), pushes = push == null ? 0 : v.filter((x) => x === push).length;
    return [v.filter((x) => x >= overMin && x !== push).length, v.filter((x) => x <= underMax && x !== push).length, v.length - pushes, pushes];
  }
  const isThin = (bid, ask, vol, C) => (ask - bid) > C.thin_spread + 1e-9 || (vol || 0) < C.thin_volume;
  const ORDER = ['A', 'B', 'Watch'];
  function tier(edge, f, C) {
    if (edge == null || edge < C.prop_edge_B - 1e-9) return [null, []];
    let t = edge >= C.prop_edge_A - 1e-9 ? 0 : 1; const notes = [];
    for (const [bad, why] of [[f.thin, 'thin market'], [f.small, 'small sample'], [f.conflict, 'context conflicts'], [f.disagree, 'model disagrees']])
      if (bad) { notes.push('downgraded: ' + why); t = Math.min(t + 1, 2); }
    return [ORDER[t], notes];
  }
  const modelDisagrees = (side, pb, m, C) => { if (pb == null) return false; const d = 100 * (pb - m); return side === 'Over' ? d <= -C.model_disagree_pts : d >= C.model_disagree_pts; };
  const conflicts = (side, flags) => (flags || []).filter((f) => (side === 'Over' ? ['opp_favors_under', 'falling_usage', 'split_favors_under'] : ['opp_favors_over', 'rising_usage', 'split_favors_over']).includes(f));
  // X counts a link as 23, an emoji as 2, Latin text 1 (twitter-text weights)
  const URL_RX = /(https?:\/\/\S+|\b(?:[a-z0-9-]+\.)+(?:live|com|org|net|io|co|gg|app|us)(?:\/\S*)?)/gi;
  const ONE = [[0, 4351], [8192, 8205], [8208, 8223], [8242, 8247]];
  const isEmoji = (cp) => (cp >= 0x1F000 && cp <= 0x1FAFF) || (cp >= 0x2600 && cp <= 0x27BF) || (cp >= 0x2B00 && cp <= 0x2BFF);
  function xLength(text) {
    let n = 0, prev = false;
    const t = String(text).replace(URL_RX, () => { n += 23; return '\u0000'; });
    for (const ch of t) {
      const cp = ch.codePointAt(0);
      if (cp === 0) { prev = false; continue; }
      if (cp === 0xFE0F || cp === 0xFE0E || (cp >= 0x1F3FB && cp <= 0x1F3FF)) continue;
      if (cp === 0x200D) { prev = 'zwj'; continue; }
      if (isEmoji(cp)) { if (prev !== 'zwj') n += 2; prev = true; continue; }
      prev = false; n += ONE.some(([a, b]) => cp >= a && cp <= b) ? 1 : 2;
    }
    return n;
  }
  window.PP_EDGES_LIB = { xLength, propEdge, wilson, tier, isThin, countHits, shrink };
  if (typeof document === 'undefined') return;   // loaded by the node test

  // ---- page state (kept across tab switches; the sort and controls also survive a reload) ----
  const P = (k, d) => (typeof prefs !== 'undefined' ? prefs.get('ed' + k, d) : d), SET = (k, v) => { try { prefs.set('ed' + k, v); } catch (e) { /* ignore */ } };
  let tab = P('Tab', 'games'), gapPts = null, win = P('Win', 8), same = P('Same', false), pos = 'ALL', stat = 'ALL', watch = P('Watch', false), thin = P('Thin', true);
  let sort = P('Sort', { key: 'edge', dir: 'desc' }), open = new Set();
  const SRC = { kalshi: 'Kalshi', polymarket: 'Polymarket', books: 'Books (no vig)', model: 'Model', espn_dk: 'DraftKings via ESPN', odds_api: 'The Odds API' };
  const STAT = { rec_yds: 'rec yds', rush_yds: 'rush yds', pass_yds: 'pass yds', pass_tds: 'pass TDs', receptions: 'receptions' };
  const pc = (p, d = 1) => (p == null ? '–' : (100 * p).toFixed(d) + '%');
  const pts = (v, d = 1) => (v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d));
  const cents = (p) => Math.round(100 * p) + '¢';
  const nick = (t) => (NAMES[t] || [t, t])[1];
  const ord = (n) => n + (['th', 'st', 'nd', 'rd'][(n % 100 - 20) % 10] || ['th', 'st', 'nd', 'rd'][n % 100] || 'th');
  const etTime = (iso, withDay = true) => {
    if (!iso) return '–';
    const d = new Date(iso);
    return d.toLocaleString('en-US', Object.assign({ timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' }, withDay ? { weekday: 'short' } : {})) + ' ET';
  };
  const kickTxt = (g) => new Date(g.kickoff_et).toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short', hour: 'numeric', minute: '2-digit' }) + ' ET';
  const C = () => EDGES.config;

  // ---- games ----
  function gameView(g) {
    const line = !!(g.model && g.model.vegas);   // the model went with the betting line: no view of its own, so no model lean
    const th = gapPts, gaps = g.gaps.map((z) => Object.assign({}, z, { flag: Math.abs(z.pts) >= th - 1e-9 && !(line && z.kind === 'model') }));
    const flagged = gaps.filter((z) => z.flag), mflag = flagged.filter((z) => z.kind === 'model');
    let lean = null, check = false;
    if (mflag.length && g.p_away.model != null) {
      const big = mflag.reduce((a, b) => (Math.abs(b.pts) > Math.abs(a.pts) ? b : a));
      check = Math.abs(big.pts) >= ((C() || {}).check_news_pts || 12) - 1e-9;   // too big to trust: the model is probably missing news
      const away = g.p_away.model > g.p_away[big.b], team = away ? g.away : g.home, pm = away ? g.p_away.model : 1 - g.p_away.model;
      if (g.kalshi) { const ask = away ? g.kalshi.away_ask : g.kalshi.home_ask; lean = { team, vs: 'Kalshi ask', price: ask, edge: 100 * (pm - ask) }; }
      else if (g.consensus_book_p_away != null) { const f = away ? g.consensus_book_p_away : 1 - g.consensus_book_p_away; lean = { team, vs: 'books, no vig', price: f, edge: 100 * (pm - f) }; }
    }
    return { gaps, flag: flagged.length > 0, lean, check };
  }
  function bar(g) {
    const marks = [['model', 'M', 'Model'], ['kalshi', 'K', 'Kalshi'], ['polymarket', 'P', 'Polymarket'], ['books', 'B', 'Books']].filter(([k]) => g.p_away[k] != null);
    return '<div class="edbar" role="img" aria-label="' + esc(g.away + ' win chance: ' + marks.map(([k, , l]) => l + ' ' + pc(g.p_away[k])).join(', ')) + '">' +
      '<div class="edtrack"><span class="ed50"></span>' + marks.map(([k, s]) => '<span class="edmk ed-' + k + '" style="left:' + (100 * g.p_away[k]).toFixed(1) + '%" title="' + esc(s) + '"><b>' + s + '</b></span>').join('') + '</div>' +
      '<div class="edaxis"><span>0%</span><span>' + esc(g.away) + ' win chance</span><span>100%</span></div></div>';
  }
  function gameCard(g) {
    const v = gameView(g), name = { model: 'Model', kalshi: 'Kalshi', polymarket: 'Polymarket', books: 'Books' };
    const num = [['model', 'Model'], ['kalshi', 'Kalshi'], ['polymarket', 'Polymarket'], ['books', 'Books (no vig)']].filter(([k]) => g.p_away[k] != null)
      .map(([k, l]) => '<span class="ednum ed-' + k + '"><b>' + l + '</b> ' + esc(g.away) + ' ' + pc(g.p_away[k]) + '</span>').join('');
    const chips = v.gaps.map((z) => '<span class="edchip' + (z.flag ? ' on' : '') + (z.kind === 'venue' ? ' venue' : '') + '">' + name[z.a] + ' vs ' + name[z.b] + ' ' + pts(z.pts) +
      (z.flag ? (z.kind === 'venue' ? ' · venue gap' : g.model_stale ? ' · model out of date' : ' · model lean') : '') + '</span>').join('');
    const vg = g.model && g.model.vegas ? '<p class="small muted">The model went with the betting line here (' + esc(g.model.vegas) + ')' +
      (g.model.p_home_raw != null ? '; on its own it had ' + esc(g.away) + ' ' + pc(1 - g.model.p_home_raw) : '') + '. So there’s no model lean on this game.</p>' : '';
    const lean = v.lean && v.check ? '<p class="edqbw"><b>Check the news: </b>our model and the market are ' + pts(Math.abs(v.lean.edge)) +
      ' pts apart on ' + esc(v.lean.team) + '. A gap this big usually means the model is missing something (an injury, a QB change), so it isn’t shown as a lean.</p>'
      : v.lean ? '<p class="edlean"><b>Model lean: ' + esc(v.lean.team) + '</b> at ' + (v.lean.vs === 'Kalshi ask' ? cents(v.lean.price) + ' Kalshi ask' : pc(v.lean.price) + ' (' + v.lean.vs + ')') +
      ' = ' + pts(v.lean.edge) + ' pts vs our model, before fees. A lean to test, not a bet.</p>' : '';
    const book = (b) => '<tr><td class="l">' + esc(b.title) + '</td><td>' + fmtOdds(b.ml_away) + ' / ' + fmtOdds(b.ml_home) + '</td><td>' + pc(b.raw[0]) + ' / ' + pc(b.raw[1]) + '</td><td>' + pc(b.overround) + '</td><td>' + pc(b.p_away_novig) + '</td><td class="l small">' + etTime(b.fetched_et) + '</td></tr>';
    const env = (g.books || [])[0];
    const det = '<details class="eddet"><summary>Raw odds, spread and total, fetch times</summary>' +
      (g.books ? '<div class="edwrap"><table><thead><tr><th class="l" scope="col">Book</th><th scope="col">Moneyline ' + esc(g.away) + ' / ' + esc(g.home) + '</th><th scope="col">Implied</th><th scope="col">Overround</th><th scope="col">' + esc(g.away) + ' no vig</th><th class="l" scope="col">As of</th></tr></thead><tbody>' + g.books.map(book).join('') + '</tbody></table></div>' : '<p class="muted small">No sportsbook moneyline for this game yet.</p>') +
      (env && env.spread_away != null ? '<p class="small">Spread: ' + esc(g.away) + ' ' + (env.spread_away > 0 ? '+' : '') + env.spread_away + (env.spread_odds ? ' (' + env.spread_odds.map(fmtOdds).join(' / ') + ', ' + esc(g.away) + ' covers ' + pc(env.p_away_cover_novig) + ' no vig)' : '') +
        (g.model ? ' · model margin ' + esc(g.home) + ' ' + (g.model.margin_home > 0 ? '+' : '') + (+g.model.margin_home).toFixed(1) : '') + '</p>' : '') +
      (env && env.total != null ? '<p class="small">Total: ' + env.total + (env.total_odds ? ' (over ' + pc(env.p_over_novig) + ' no vig)' : '') + (g.model ? ' · model total ' + (+g.model.total).toFixed(1) : '') + '</p>' : '') +
      (g.kalshi ? '<p class="small">Kalshi: ' + esc(g.away) + ' ' + cents(g.kalshi.away_bid) + '/' + cents(g.kalshi.away_ask) + ', ' + esc(g.home) + ' ' + cents(g.kalshi.home_bid) + '/' + cents(g.kalshi.home_ask) + ' (bid/ask), mids renormalized to 100%. Volume ' + g.kalshi.volume.map((x) => Math.round(x).toLocaleString()).join(' / ') + ' contracts · ' + etTime(EDGES.sources.kalshi.fetched_et) + '</p>' : '') +
      (g.polymarket ? '<p class="small">Polymarket (reference only): ' + esc(g.away) + ' ' + cents(g.polymarket.away_bid) + '/' + cents(g.polymarket.away_ask) + ' · ' + etTime(EDGES.sources.polymarket.fetched_et) + '</p>' : '') +
      (g.nflverse ? '<p class="small muted">Cross-check, nflverse schedule line: ' + fmtOdds(g.nflverse.ml_away) + ' / ' + fmtOdds(g.nflverse.ml_home) + ' (' + esc(g.away) + ' ' + pc(g.nflverse.p_away_novig) + ' no vig)</p>' : '') +
      '</details>';
    const qbw = (g.warnings || []).filter((w) => w.k === 'model_qb').map((w) => '<p class="edqbw"><b>' + (w.status === 'out' ? 'Model is out of date: ' : 'Check QB news: ') + '</b>the model has ' +
      esc(w.qb) + ' starting for ' + esc(w.team) + ', but the news says ' + esc(w.text) + (w.src ? ' (' + esc(w.src) + ')' : '') + (w.status === 'out' ? ' Ignore the model numbers on this game until the next update.' : '') + '</p>').join('');
    const post = v.flag && v.lean && !v.check && !g.model_stale ? '<button class="btn edpost" type="button" data-post="g:' + esc(g.game_id) + '">Post this</button>' : '';
    return '<article class="panel edgame' + (v.flag ? ' flagged' : '') + '"><div class="edghead"><h3>' + esc(g.away) + ' at ' + esc(g.home) + '</h3><span class="muted small">' + kickTxt(g) + '</span>' +
      (v.flag ? '<span class="edflag">Flagged</span>' : '') + '</div>' + bar(g) + '<div class="ednums">' + num + '</div><div class="edchips">' + chips + '</div>' + qbw + vg + (g.model_stale ? '' : lean) + post + det + '</article>';
  }
  const fmtOdds = (a) => (a == null ? '–' : (a > 0 ? '+' : '') + Math.round(a));

  // ---- props ----
  function propView(p) {
    let games = p.log.slice();
    if (same) games = games.filter((z) => z.team === p.team);
    const w = win === 'season' ? games : games.slice(-win);
    const [o, u, n] = countHits(w.map((z) => z.val), p.threshold, p.threshold - 1, null);
    if (!n) return null;
    const c = C(), b = p.market.bid, a = p.market.ask, m = mid(b, a);
    const eo = propEdge(o, n, 'Over', b, a, c.shrink_k, c.wilson_z), eu = propEdge(u, n, 'Under', b, a, c.shrink_k, c.wilson_z);
    const side = eu.edge_adj_pts > eo.edge_adj_pts ? 'Under' : 'Over', e = side === 'Over' ? eo : eu;
    const teamChanged = new Set(w.map((z) => z.team)).size > 1;
    const f = { thin: isThin(b, a, p.market.volume, c), small: n < c.min_n_warn || teamChanged, conflict: conflicts(side, p.context.flags).length > 0,
      disagree: modelDisagrees(side, p.model.p_blend, m, c) };
    const [t, notes] = tier(e.edge_adj_pts, f, c);
    const warn = [];
    if (n < c.min_n_warn) warn.push(['small_sample', 'Small sample (' + n + ' games)']);
    if (teamChanged) warn.push(['team_changed', 'Includes games with another team']);
    if (f.thin) warn.push(['thin_market', 'Thin market: spread ' + Math.round(100 * (a - b)) + '¢, ' + Math.round(p.market.volume || 0) + ' traded']);
    if (p.model.proj == null) warn.push(['no_model', 'No model projection']);
    if (p.context.status === 'out') warn.push(['listed_out', 'Listed out']);
    return { w, o, u, n, side, e, tier: t, notes, f, warn, hidden: n < c.min_n_hide, hitsSide: side === 'Over' ? o : u };
  }
  const WICON = { small_sample: 'n', team_changed: '⇄', thin_market: '¢', no_model: '–', listed_out: '!' };
  function lineCell(p) {
    const s = p.line_sources[0];
    return (s.src === 'draftkings' ? '<b>' + s.line + '</b> <span class="muted small">DraftKings</span>' : '<b>' + p.threshold + '+</b> <span class="muted small">Kalshi rung</span>') +
      '<div class="muted tiny">' + etTime(s.fetched_et) + '</div>';
  }
  function chipsFor(p, v) {
    const weeks = new Set(v.w.map((z) => z.wk)), lo = v.w.length ? v.w[0].wk : 0, hi = v.w.length ? v.w[v.w.length - 1].wk : 0;
    const teamWeeks = new Set((DATA.games || []).filter((g) => (g.a === p.team || g.h === p.team) && g.hs != null).map((g) => g.wk));
    const cells = [];
    for (let wk = lo; wk <= hi; wk++) {
      const z = v.w.find((q) => q.wk === wk);
      if (z) { const hit = p.side === 'Over' ? z.val >= p.threshold : z.val <= p.threshold - 1;
        cells.push('<span class="edv' + (hit ? ' hit' : '') + '" title="Week ' + wk + ' ' + (z.ha === 'H' ? 'vs ' : '@ ') + esc(z.opp) + (z.team !== p.team ? ' (with ' + esc(z.team) + ')' : '') + '">' + fmtVal(z.val, p.stat) + '<small>wk ' + wk + ' ' + (z.ha === 'H' ? 'vs' : '@') + ' ' + esc(z.opp) + '</small></span>'); }
      else if (teamWeeks.has(wk) && !weeks.has(wk)) cells.push('<span class="edv dnp">DNP<small>wk ' + wk + '</small></span>');
    }
    return '<div class="edvals" aria-label="Game by game against ' + p.threshold + '+ (' + (p.side === 'Over' ? 'hits are ' + p.threshold + ' or more' : 'hits are under ' + p.threshold) + ')">' + cells.join('') + '</div>';
  }
  const fmtVal = (x, s) => (s === 'pass_tds' || s === 'receptions' ? String(Math.round(x)) : String(Math.round(x)));
  function detail(p, v) {
    const c = p.context, m = p.model, rows = [];
    if (c.opp_rank) rows.push(['Opponent defense', esc(p.opp) + ' allows ' + c.opp_per_g + ' ' + (p.stat === 'pass_tds' ? 'pass TDs' : STAT[p.stat]) + ' a game to ' + esc(p.pos) + 's, ' + ord(c.opp_rank) + ' most of 32 (league average ' + c.lg_per_g + ')']);
    if (c.ha_split) rows.push(['Home / away', 'home ' + c.ha_split.home + ' (' + c.ha_split.n_home + ' games), away ' + c.ha_split.away + ' (' + c.ha_split.n_away + ') · this week: ' + c.venue]);
    if (c.target_share) rows.push(['Target share, last 6', c.target_share.map((x) => x.toFixed(3).replace(/^0/, '')).join(' · ')]);
    if (c.snap_pct) rows.push(['Offense snaps, last 6', c.snap_pct.map((x) => Math.round(100 * x) + '%').join(' · ')]);
    rows.push(['Availability', (c.status === 'out' ? '<b>Listed out</b> (' + esc(c.status_why || '') + ')' : c.status === 'playing' ? 'Playing per the news' : 'No designation found') +
      (c.teammates_out && c.teammates_out.length ? ' · teammates out: ' + esc(c.teammates_out.join(', ')) : '') + ' · ' + esc(c.report)]);
    if (c.game_total != null) rows.push(['Game', 'total ' + c.game_total + (c.spread_team != null ? ', ' + esc(p.team) + ' ' + (c.spread_team > 0 ? '+' : '') + c.spread_team : '')]);
    rows.push(['Site model', m.proj != null ? 'projects ' + m.proj + (m.p_emp != null ? ' · P(' + p.threshold + '+) ' + pc(m.p_emp) + ' · 50/50 with Kalshi ' + pc(m.p_blend) : '') : 'no projection for this player']);
    if (p.dk_hits) rows.push(['Against the DraftKings line', 'over ' + p.dk_hits.line + ': ' + p.dk_hits.over + ' of ' + p.dk_hits.n + (p.dk_hits.pushes ? ' (' + p.dk_hits.pushes + ' pushes)' : '') + ' in the last ' + C().last_n]);
    rows.push(['Edge math', 'hit rate ' + v.hitsSide + '/' + v.n + ' = ' + pc(v.e.hit_rate_side) + ' (80% range ' + pc(v.e.wilson80_side[0], 0) + '–' + pc(v.e.wilson80_side[1], 0) + ') · shrunk toward the market with ' + C().shrink_k + ' pseudo-games = ' + pc(v.e.p_adj_side) +
      ' · market ' + pc(v.e.p_mkt) + ' (mid) · raw ' + pts(v.e.edge_raw_pts) + ' · vs price paid (' + cents(v.e.paid) + ') ' + pts(v.e.edge_vs_price_pts) + ', before fees']);
    if (v.notes.length) rows.push(['Tier', esc(v.notes.join('; '))]);
    rows.push(['Sources', p.line_sources.map((s) => (s.src === 'draftkings' ? 'DraftKings line ' + s.line + ' (open ' + s.open + ', via ESPN, no prices)' : 'Kalshi ' + s.rung + ' (' + esc(p.market.ticker) + ')') + ' · ' + etTime(s.fetched_et)).join(' · ')]);
    const alts = (p.alternates || []).length ? '<details class="eddet"><summary>Alternate thresholds</summary><table><thead><tr><th class="l" scope="col">Rung</th><th scope="col">Bid/ask</th><th scope="col">Traded</th><th scope="col">Side</th><th scope="col">Hits</th><th scope="col">Edge</th><th scope="col">Tier</th></tr></thead><tbody>' +
      p.alternates.map((x) => '<tr><td class="l">' + x.threshold + '+</td><td>' + cents(x.bid) + '/' + cents(x.ask) + '</td><td>' + Math.round(x.volume) + '</td><td>' + x.side + '</td><td>' + x.hits_side + '/' + x.n + '</td><td>' + pts(x.edge_adj_pts) + '</td><td>' + (x.tier || '–') + '</td></tr>').join('') + '</tbody></table><p class="muted tiny">At the default window of ' + C().last_n + ' games.</p></details>' : '';
    const post = v.tier === 'A' || v.tier === 'B' ? '<button class="btn edpost" type="button" data-post="p:' + esc(p.id) + '">Post this</button>' : '';
    return chipsFor(p, v) + '<dl class="edctx">' + rows.map(([k, x]) => '<dt>' + k + '</dt><dd>' + x + '</dd>').join('') + '</dl>' + alts + post;
  }
  const SORTS = { player: (x) => x.p.player, stat: (x) => STAT[x.p.stat] + x.v.side, line: (x) => x.p.line_sources[0].line, price: (x) => x.v.e.p_mkt,
    hit: (x) => x.v.e.hit_rate_side, edge: (x) => x.v.e.edge_adj_pts, tier: (x) => ({ A: 3, B: 2, Watch: 1 }[x.v.tier] || 0) };
  function propsTable() {
    const all = EDGES.props.map((p) => ({ p, v: propView(p) })).filter((x) => x.v);
    let rows = all.filter((x) => (pos === 'ALL' || x.p.pos === pos) && (stat === 'ALL' || x.p.stat === stat) && (thin || !x.v.f.thin));
    const main = rows.filter((x) => (x.v.tier === 'A' || x.v.tier === 'B') && !x.v.hidden), wl = rows.filter((x) => x.v.tier === 'Watch' || (x.v.hidden && x.v.tier));
    rows = watch ? main.concat(wl) : main;
    const fn = SORTS[sort.key] || SORTS.edge, dir = sort.dir === 'asc' ? 1 : -1;
    rows.sort((a, b) => { const x = fn(a), y = fn(b); return (x < y ? -1 : x > y ? 1 : 0) * dir || b.v.e.edge_adj_pts - a.v.e.edge_adj_pts; });
    const th = (k, l, cls = '') => '<th scope="col" class="' + cls + '" aria-sort="' + (sort.key === k ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none') + '"><button type="button" data-sort="' + k + '">' + l + (sort.key === k ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : '') + '</button></th>';
    const body = rows.map(({ p, v }) => {
      const id = esc(p.id), isOpen = open.has(p.id);
      return '<tr class="edrow' + (v.tier === 'Watch' ? ' watch' : '') + '"><td class="l"><b>' + esc(p.player) + '</b><div class="muted tiny">' + esc(p.team) + ' ' + esc(p.pos || '') + ' vs ' + esc(p.opp) + '</div></td>' +
        '<td class="l">' + STAT[p.stat] + '<div class="tiny"><b>' + v.side + '</b> ' + (v.side === 'Over' ? p.threshold + '+' : 'under ' + p.threshold) + '</div></td>' +
        '<td class="l">' + lineCell(p) + '</td>' +
        '<td>' + cents(p.market.bid) + '/' + cents(p.market.ask) + '<div class="muted tiny">' + v.side.toLowerCase() + ' ' + pc(v.e.p_mkt, 0) + ' · Kalshi</div></td>' +
        '<td><b>' + v.hitsSide + '/' + v.n + '</b><div class="muted tiny">' + pc(v.e.wilson80_side[0], 0) + '–' + pc(v.e.wilson80_side[1], 0) + '</div></td>' +
        '<td title="Raw (hit rate minus market): ' + pts(v.e.edge_raw_pts) + ' pts"><b class="ededge">' + pts(v.e.edge_adj_pts) + '</b></td>' +
        '<td><span class="edtier t' + (v.tier || 'x').toLowerCase() + '">' + (v.tier || '–') + '</span></td>' +
        '<td class="l edwarn">' + v.warn.map(([k, l]) => '<span class="edw" title="' + esc(l) + '" aria-label="' + esc(l) + '">' + WICON[k] + '</span>').join('') + '</td>' +
        '<td><button class="edexp" type="button" aria-expanded="' + isOpen + '" aria-controls="edx-' + id + '" data-open="' + id + '" aria-label="Details for ' + esc(p.player) + '">' + (isOpen ? '−' : '+') + '</button></td></tr>' +
        '<tr class="edx" id="edx-' + id + '"' + (isOpen ? '' : ' hidden') + '><td colspan="9" class="l">' + (isOpen ? detail(p, v) : '') + '</td></tr>';
    }).join('');
    const empty = '<tr><td colspan="9" class="l muted">No ' + (watch ? '' : 'A or B ') + 'prop edges with these filters right now. Last updated ' + etTime(EDGES.generated_et) + '.' + (watch ? '' : ' Turn on the watch list to see downgraded ones.') + '</td></tr>';
    return '<p class="muted small">' + main.length + ' A/B edges' + (wl.length ? ', ' + wl.length + ' on the watch list' : '') + ' from ' + all.length + ' Kalshi markets. Window: ' + (win === 'season' ? 'the season' : 'last ' + win + ' games played') + (same ? ', current team only' : '') + '.</p>' +
      '<div class="edwrap"><table class="edtbl"><caption class="sr">Player prop edges, sorted by ' + sort.key + '</caption><thead><tr>' + th('player', 'Player', 'l') + th('stat', 'Stat · side', 'l') + th('line', 'This week’s line', 'l') + th('price', 'Market') + th('hit', 'Hit rate') + th('edge', 'Edge %') + th('tier', 'Tier') + '<th scope="col" class="l">Warn</th><th scope="col"><span class="sr">Details</span></th></tr></thead><tbody>' + (body || empty) + '</tbody></table></div>' +
      '<p class="muted tiny">Edge % = hit rate pulled toward the market price by ' + C().shrink_k + ' pseudo-games, minus the market’s probability (raw edge on hover). Warnings: n small sample · ⇄ another team in the window · ¢ thin market · – no model projection · ! listed out.</p>';
  }

  // ---- track record ----
  function trackTab() {
    const roi = (x) => (x == null ? '–' : (x > 0 ? '+' : '') + x.toFixed(1) + '%');
    const T = EDGES.track || {}, row = (l, s) => '<tr><td class="l">' + l + '</td><td>' + (s ? s.n : 0) + '</td><td>' + (s && s.n ? s.wins + '–' + s.losses : '–') + '</td><td>' + (s && s.hit_pct != null ? s.hit_pct + '%' : '–') + '</td><td>' + (s && s.avg_edge_pts != null ? pts(s.avg_edge_pts) : '–') + '</td><td>' + (s && s.avg_clv_pts != null ? pts(s.avg_clv_pts) : '–') + '</td><td>' + roi(s && s.roi_pct) + '</td><td>' + roi(s && s.roi_after_fees_pct) + '</td></tr>';
    const es = (T.entries || []).slice().reverse().slice(0, 40);
    return '<div class="panel"><h3>Track record</h3><p class="small">' + (T.too_few !== false ? '<b>Too few graded edges to conclude anything yet</b> (' + ((T.all || {}).n || 0) + ' graded; we want at least 30). ' : '') +
      'Each flagged edge is logged once, at the price when it was first flagged; its last price before kickoff is the close (closing-line value, positive = the price moved our way), and it’s graded after the game. Return = buying one contract of every pick at the price when it was flagged (a win pays $1); after fees takes off Kalshi’s taker fee (7% × price × (1 − price) per contract). Nobody’s actual fills, just the flagged prices.</p>' +
      '<div class="edwrap"><table><thead><tr><th class="l" scope="col">Type</th><th scope="col">Graded</th><th scope="col">W–L</th><th scope="col">Hit %</th><th scope="col">Avg claimed edge</th><th scope="col">Avg CLV</th><th scope="col">Return</th><th scope="col">After fees</th></tr></thead><tbody>' +
      row('All', T.all) + row('Games', T.game) + row('Props', T.prop) + row('Tier A props', T.A) + row('Tier B props', T.B) + '</tbody></table></div>' +
      '<p class="muted small">' + (T.open || 0) + ' open · ' + (T.void || 0) + ' void (player didn’t play)</p></div>' +
      (es.length ? '<div class="panel"><h3>Logged edges</h3><div class="edwrap"><table><thead><tr><th class="l" scope="col">Flagged</th><th class="l" scope="col">Edge</th><th scope="col">Price</th><th scope="col">Close</th><th scope="col">CLV</th><th scope="col">Result</th></tr></thead><tbody>' +
        es.map((e) => '<tr><td class="l small">' + etTime(e.flagged_et) + '</td><td class="l">' + (e.type === 'game' ? esc(e.side) + ' to win (' + esc(e.game_id.split('_').slice(2).join(' at ')) + ')' : esc(e.player) + ' ' + esc(STAT[e.stat]) + ' ' + e.side + ' ' + e.threshold + '+' + (e.tier ? ' · ' + e.tier : '')) + '</td><td>' + (e.price != null ? cents(e.price) : '–') + '</td><td>' + (e.close != null ? cents(e.close) : '–') + '</td><td>' + (e.clv != null ? pts(e.clv) : '–') + '</td><td>' + (e.result || 'open') + (e.actual != null ? ' (' + e.actual + ')' : '') + '</td></tr>').join('') +
        '</tbody></table></div></div>' : '<p class="muted small">No edges logged yet.</p>');
  }

  // ---- "Post this" (drafts only: it never posts) ----
  const asOfShort = () => etTime((EDGES.sources.kalshi || {}).fetched_et || EDGES.prices_et);
  const isThu = (g) => new Date(g.kickoff_et).toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short' }) === 'Thu';
  function draftGame(g) {
    const v = gameView(g), away = nick(g.away);
    const books = (g.books || []).length === 1 ? (g.books[0].book === 'draftkings' ? 'DraftKings' : g.books[0].title) + ' (no vig)' : 'Books (no vig)';
    const mk = [['kalshi', 'Kalshi'], ['books', books], ['polymarket', 'Polymarket']].filter(([k]) => g.p_away[k] != null).slice(0, 2);
    const fl = v.gaps.filter((z) => z.flag && z.kind === 'model');
    const big = ['kalshi', 'books', 'polymarket'].map((k) => fl.find((z) => z.b === k)).find(Boolean);
    const gap = big ? Math.abs(big.pts).toFixed(1) : '0';
    const who = big && big.pts < 0 ? 'Market is ' + gap + ' pts higher on ' + g.away + ' than we are.' : 'We’re ' + gap + ' pts higher on ' + g.away + ' than the market.';
    return { head: (isThu(g) ? 'TNF: ' : '') + away + ' at ' + nick(g.home) + ' 🏈',
      l2: 'Model: ' + away + ' ' + Math.round(100 * g.p_away.model) + '%. ' + mk.map(([k, l]) => l + ' ' + (100 * g.p_away[k]).toFixed(1).replace(/\.0$/, '') + '%').join('. ') + '.',
      warn: who + ' Lean, not a lock: our model hasn’t beaten the spread historically.', ctx: '' };
  }
  function draftProp(p, v) {
    const g = EDGES.games.find((x) => x.game_id === p.game_id), tnf = g && isThu(g) ? ', TNF' : '';
    const s = p.line_sources[0], dk = s.src === 'draftkings';
    const head = v.side === 'Over' ? p.player + ': ' + p.threshold + '+ ' + STAT[p.stat] + ' in ' + v.hitsSide + ' of his last ' + v.n + ' 👀' : p.player + ' ' + STAT[p.stat] + tnf + ' 📈';
    const max = Math.max(...v.w.map((z) => z.val));
    const l2 = v.side === 'Over' ? (dk ? 'DraftKings line ' + s.line + '. ' : '') + 'Kalshi ' + p.threshold + '+: ' + cents(p.market.bid) + ' bid / ' + cents(p.market.ask) + ' ask.'
      : (dk && p.dk_hits ? 'DraftKings line ' + s.line + '. He’s cleared it in ' + p.dk_hits.over + ' of his last ' + p.dk_hits.n : 'He’s reached ' + p.threshold + ' in ' + v.o + ' of his last ' + v.n) +
        (max >= 2 * p.threshold ? ' (one was ' + Math.round(max) + ')' : '') + '. Kalshi: ' + p.threshold + '+ at ' + cents(mid(p.market.bid, p.market.ask)) + '.';
    const warn = v.f.thin ? 'Catch: that market ' + ((p.market.volume || 0) < 1 ? 'hasn’t traded' : 'has barely traded') + ' and the spread is ' + Math.round(100 * (p.market.ask - p.market.bid)) + '¢, so the price is shaky.' : '';
    const c = conflicts(v.side, p.context.flags);
    const ctx = (c.includes('opp_favors_over') || c.includes('opp_favors_under')) && p.context.opp_rank ? p.opp + ' allows the ' + ord(p.context.opp_rank) + '-most ' + (p.stat === 'pass_tds' ? 'pass TDs' : p.pos + ' yards') + '.' : '';
    return { head, l2, warn, ctx, small: v.n <= 8 };
  }
  function line3(d, withCtx) {
    if (d.small === undefined) return d.warn;   // games
    const ctx = withCtx ? d.ctx : '';
    const tail = d.small ? (ctx ? 'Small sample, and ' + ctx + ' A lean at best.' : d.warn ? 'Small sample too.' : 'Small sample. A lean at best.') : (ctx ? ctx + ' A lean at best.' : 'A lean at best.');
    return (d.warn ? d.warn + ' ' : '') + tail;
  }
  function fitPost(d, partner) {
    let t = asOfShort(), ctx = true, emoji = true;
    const build = () => [emoji ? d.head : d.head.replace(/\s*\p{Extended_Pictographic}️?$/u, ''), d.l2, line3(d, ctx), t + '. Not advice. 21+, 1-800-GAMBLER',
      'pocketprotector.live/#edges' + (partner ? '\n' + partner + ' (partner link)' : '')].join('\n');
    let txt = build();
    if (xLength(txt) > 280) { t = t.replace(/^\w{3},? /, ''); txt = build(); }   // as-of: time only
    if (xLength(txt) > 280 && d.ctx) { ctx = false; txt = build(); }             // then the context sentence
    if (xLength(txt) > 280) { emoji = false; txt = build(); }                    // then the emoji
    return txt;
  }
  function openPost(key) {
    const kalshi = ((typeof AFF !== 'undefined' && AFF.partners) || []).find((x) => /kalshi/i.test(x.name || '') && /^https?:\/\//.test(x.url || ''));
    let lines;
    if (key.startsWith('g:')) { const g = EDGES.games.find((x) => x.game_id === key.slice(2)); if (!g) return; lines = draftGame(g); }
    else { const p = EDGES.props.find((x) => x.id === key.slice(2)); if (!p) return; const v = propView(p); if (!v) return; lines = draftProp(p, v); }
    window.PP_EDGES_LAST_DRAFT = lines;
    let dlg = document.getElementById('edpostdlg');
    if (!dlg) { dlg = document.createElement('dialog'); dlg.id = 'edpostdlg'; dlg.className = 'eddlg'; document.body.appendChild(dlg); }
    dlg.innerHTML = '<form method="dialog"><h3 id="edpost-h">Draft a post</h3><p class="muted small">A draft for you to edit and post yourself. Nothing is posted from here. Re-check the prices first; they move.</p>' +
      '<label class="field"><span class="label">Text</span><textarea id="edpost-t" rows="8" aria-describedby="edpost-c"></textarea></label>' +
      '<p class="small"><span id="edpost-c" aria-live="polite"></span></p>' + (kalshi ? '<label class="small edchk"><input type="checkbox" id="edpost-p"> Include partner link (adds “partner link”)</label>' : '') +
      '<div class="edbtns"><button class="btn" type="button" id="edpost-copy">Copy</button><a class="btn" id="edpost-x" target="_blank" rel="noopener">Open in X</a><button class="btn" value="close">Close</button></div></form>';
    const ta = dlg.querySelector('#edpost-t'), cnt = dlg.querySelector('#edpost-c'), xl = dlg.querySelector('#edpost-x'), pp = dlg.querySelector('#edpost-p');
    const sync = () => { const n = xLength(ta.value); cnt.textContent = n + ' / 280' + (n > 280 ? ' · too long for one post' : ''); cnt.className = n > 280 ? 'edover' : '';
      xl.href = 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(ta.value); };
    ta.value = fitPost(lines, null); sync();
    ta.oninput = sync;
    if (pp) pp.onchange = () => { ta.value = fitPost(lines, pp.checked ? kalshi.url : null); sync(); };
    dlg.querySelector('#edpost-copy').onclick = (e) => { const b = e.currentTarget; (navigator.clipboard ? navigator.clipboard.writeText(ta.value) : Promise.reject()).then(() => { b.textContent = 'Copied'; }, () => { ta.select(); b.textContent = 'Select all, then copy'; }); };
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
    ta.focus();
  }

  // ---- page ----
  const BANNER = 'Edge Finder is for entertainment and information only. It is not betting, financial or investment advice, and it does not guarantee any outcome. Past performance, including a player’s hit rate against a line, does not predict a future result, and small samples are unreliable. Prices change; check them yourself before acting. Never bet more than you can afford to lose, and keep bets small. You must be of legal age in an eligible state (21+ for sportsbooks, and prediction-market rules vary by state and product). If gambling is a problem for you or someone you know, call <b>1-800-GAMBLER</b> (National Problem Gambling Helpline) or visit <a href="https://www.ncpgambling.org" target="_blank" rel="noopener">ncpgambling.org</a>. Pocket Protector may receive compensation from partners such as Kalshi.';
  function sourcesStrip() {
    const S = EDGES.sources, chip = (k, label, t, extra = '') => { const s = S[k] || {}; const off = !s.ok && !s.stale;
      return '<span class="edsrc' + (s.stale ? ' stale' : '') + (off ? ' off' : '') + '"><b>' + label + '</b> ' + (off ? esc(s.reason && /ODDS_API_KEY/.test(s.reason) ? 'not connected' : (s.reason || 'unavailable')) : etTime(t || s.fetched_et)) + (s.stale ? ' · stale' : '') + extra + '</span>'; };
    return '<div class="edsrcs" aria-label="Prices as of">' + chip('kalshi', 'Kalshi') + chip('polymarket', 'Polymarket', null, ' · reference only') + chip('espn_dk', 'DraftKings') +
      chip('odds_api', 'Sportsbook props', null, S.odds_api && S.odds_api.credits_remaining != null ? ' · ' + S.odds_api.credits_remaining + ' credits left' : '') +
      '<span class="edsrc"><b>Model</b> ' + etTime(EDGES.generated_et) + '</span></div>';
  }
  function render(el) {
    if (gapPts == null) gapPts = P('Gap', EDGES.config.game_gap_pts);
    const games = EDGES.games.slice().sort((a, b) => (gameView(b).flag - gameView(a).flag) || (a.kickoff_et < b.kickoff_et ? -1 : 1));
    const nFlag = games.filter((g) => gameView(g).flag).length;
    const seg = (name, cur, items, label) => '<div class="seg" role="group" aria-label="' + label + '">' + items.map(([k, l]) => '<button type="button" data-' + name + '="' + k + '" aria-pressed="' + (String(k) === String(cur)) + '">' + l + '</button>').join('') + '</div>';
    const POSS = [...new Set(EDGES.props.map((p) => p.pos).filter(Boolean))].sort();
    el.innerHTML = '<div class="edhead"><h2>Edge Finder</h2><p class="eddisc" role="note">' + BANNER + '</p></div>' + sourcesStrip() +
      (EDGES.stale ? '<p class="edstale" role="status">Some sources didn’t answer on the last update, so their numbers are from the time shown and marked stale.</p>' : '') +
      '<details class="edhow"><summary>How to read this</summary><p class="small">We compare four win chances for every game: our model, Kalshi and Polymarket (midpoint of bid and ask) and the sportsbooks (vig removed proportionally). A game is flagged when two of them differ by at least the threshold. For player props we count how often a player reached <b>this week’s line</b> in his last games, not a fixed number: books move lines after a streak, so a streak they’ve already priced in shows up as a small edge, which is the right answer. Hit rates are pulled toward the market price (' + EDGES.config.shrink_k + ' pseudo-games) so a short sample can’t overrule it, and every edge is shown before Kalshi’s fees. Our model has not beaten point spreads over past seasons (about 49% against closing lines), and in our tests Kalshi’s prices were as well calibrated as anything we built. Treat every edge here as a hypothesis; the Track record tab grades them.</p></details>' +
      '<div class="controls edctl">' + seg('etab', tab, [['games', 'Games' + (nFlag ? ' <small>' + nFlag + '</small>' : '')], ['props', 'Props'], ['track', 'Track record']], 'Edge Finder section') + '</div>' +
      (tab === 'games' ? '<div class="controls edctl"><label class="field edslider"><span class="label">Flag games at a gap of <output id="ed-gapv">' + gapPts.toFixed(1) + '</output> pts or more</span><input id="ed-gap" type="range" min="1" max="8" step="0.5" value="' + gapPts + '" aria-valuetext="' + gapPts.toFixed(1) + ' points"></label></div>' +
        '<div class="edgames">' + (games.length ? games.map(gameCard).join('') : '<p class="panel muted">No upcoming games with prices right now. Last updated ' + etTime(EDGES.generated_et) + '.</p>') + '</div>' : '') +
      (tab === 'props' ? '<div class="controls edctl">' +
        '<label class="field"><span class="label">Window</span><select id="ed-win">' + [[4, 'Last 4'], [6, 'Last 6'], [8, 'Last 8'], [12, 'Last 12'], ['season', 'Season']].map(([k, l]) => '<option value="' + k + '"' + (String(k) === String(win) ? ' selected' : '') + '>' + l + '</option>').join('') + '</select></label>' +
        '<label class="field"><span class="label">Position</span><select id="ed-pos"><option value="ALL">All</option>' + POSS.map((x) => '<option' + (x === pos ? ' selected' : '') + '>' + esc(x) + '</option>').join('') + '</select></label>' +
        '<label class="field"><span class="label">Stat</span><select id="ed-stat"><option value="ALL">All</option>' + Object.entries(STAT).map(([k, l]) => '<option value="' + k + '"' + (k === stat ? ' selected' : '') + '>' + l + '</option>').join('') + '</select></label>' +
        '<label class="edchk small"><input type="checkbox" id="ed-same"' + (same ? ' checked' : '') + '> Current team only</label><label class="edchk small"><input type="checkbox" id="ed-watch"' + (watch ? ' checked' : '') + '> Show watch list</label><label class="edchk small"><input type="checkbox" id="ed-thin"' + (thin ? ' checked' : '') + '> Include thin markets</label></div>' +
        propsTable() : '') +
      (tab === 'track' ? trackTab() : '') +
      '<footer class="panel edfoot"><h3>Sources and how we calculate</h3><p class="small">Kalshi public market data (game winners and player-prop ladders; a “80+” rung equals over 79.5) · Polymarket Gamma API, read-only reference prices · DraftKings moneylines, spreads and totals and prop <i>lines</i> from ESPN’s public feeds (no prop prices) · ' +
      (EDGES.sources.odds_api && EDGES.sources.odds_api.ok ? 'The Odds API (sportsbook odds) · ' : 'Sportsbook prop prices: not connected · ') + 'game logs, schedules and injury reports from <a href="https://github.com/nflverse" target="_blank" rel="noopener">nflverse</a> · our model (<a href="#model">how it works</a>). Vig removed proportionally; Kalshi edges before fees (<a href="https://kalshi.com/docs/kalshi-fee-schedule.pdf" target="_blank" rel="noopener">fee schedule</a>); every time is Eastern.</p><p class="small muted">' + BANNER + '</p></footer>' +
      (typeof partnerPanel === 'function' ? partnerPanel('betting') : '');
    wire(el);
  }
  function wire(el) {
    el.querySelectorAll('[data-etab]').forEach((b) => b.onclick = () => { tab = b.dataset.etab; SET('Tab', tab); render(el); });
    const gap = el.querySelector('#ed-gap');
    if (gap) gap.oninput = () => { gapPts = +gap.value; SET('Gap', gapPts); const y = window.scrollY; render(el); window.scrollTo(0, y); const g2 = el.querySelector('#ed-gap'); if (g2) g2.focus(); };
    const on = (id, fn) => { const x = el.querySelector(id); if (x) x.onchange = () => { fn(x); render(el); }; };
    on('#ed-win', (x) => { win = x.value === 'season' ? 'season' : +x.value; SET('Win', win); });
    on('#ed-pos', (x) => { pos = x.value; }); on('#ed-stat', (x) => { stat = x.value; });
    on('#ed-same', (x) => { same = x.checked; SET('Same', same); }); on('#ed-watch', (x) => { watch = x.checked; SET('Watch', watch); }); on('#ed-thin', (x) => { thin = x.checked; SET('Thin', thin); });
    el.querySelectorAll('[data-sort]').forEach((b) => b.onclick = () => { const k = b.dataset.sort; sort = { key: k, dir: sort.key === k && sort.dir === 'desc' ? 'asc' : 'desc' }; SET('Sort', sort); render(el); const nb = el.querySelector('[data-sort="' + k + '"]'); if (nb) nb.focus(); });
    el.querySelectorAll('[data-open]').forEach((b) => b.onclick = () => { const k = b.dataset.open; if (open.has(k)) open.delete(k); else open.add(k); render(el); const nb = el.querySelector('[data-open="' + CSS.escape(k) + '"]'); if (nb) nb.focus(); });
    el.querySelectorAll('[data-post]').forEach((b) => b.onclick = () => openPost(b.dataset.post));
  }
  window.PP_EDGES = { render };
})();
