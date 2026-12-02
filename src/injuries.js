// ---------- Injury impact (News tab): injured regulars, who steps in, the model's line swing and the fantasy fallout ----------
// Loaded on first use (docs/injuries.js; inline in the Claude preview) with data/injury_impact.json (pipeline/injury_impact.py).
(() => {
  let ijPos = 'ALL', ijStat = 'ALL', ijSort = 'impact', ijMore = false;
  const POSF = { ALL: () => true, QB: (p) => p === 'QB', SKILL: (p) => ['RB', 'WR', 'TE'].includes(p), OL: (p) => p === 'OL', DEF: (p) => ['DL', 'LB', 'DB'].includes(p) };
  const chip = (r) => '<span class="ijst ' + (r.counted ? (r.status === 'Doubtful' ? 'dbt' : 'out') : 'q') + '">' + esc(r.status === 'Out' && r.news ? 'Out (news)' : r.status) + '</span>';
  const ptsTxt = (v) => (v >= 0.05 ? '−' : v <= -0.05 ? '+' : '') + Math.abs(v).toFixed(1);
  function render(el, head) {
    const D = INJ, g = (id) => gameById(id), mf = myFilterOn();
    const maxPts = Math.max(1, ...D.rows.map((r) => Math.abs(r.pts)));
    let rows = D.rows.filter((r) => (newsTeam === 'ALL' || r.team === newsTeam || r.opp === newsTeam) && POSF[ijPos](r.pos) && (ijStat === 'ALL' || (ijStat === 'IN') === r.counted)
      && (!mf || isMine(r.name) || (r.fan && isMine(r.fan.name)) || (r.backup && isMine(r.backup.name))));
    if (ijSort === 'game') {
      const gi = Object.fromEntries(D.games.map((x, i) => [x.id, i]));
      rows = rows.slice().sort((a, b) => (gi[a.game] ?? 99) - (gi[b.game] ?? 99) || b.pts - a.pts);
    }
    const shown = ijMore ? rows : rows.slice(0, 25);
    const when = (r) => { const x = g(r.game); return (r.home ? 'vs ' : '@ ') + r.opp + (x ? ' · ' + kick(x) : ''); };
    const gameLine = (x) => { const fav = x.net > 0 ? x.h : x.a;
      return '<li><span class="teamcell"><span class="abbr">' + x.a + '</span></span> @ <span class="teamcell"><span class="abbr">' + x.h + '</span></span> <span class="muted small">' + (g(x.id) ? kick(g(x.id)) : '') + '</span>' +
        '<span class="ijnet">' + (Math.abs(x.net) < 0.05 ? 'even' : fav + ' +' + Math.abs(x.net).toFixed(1)) + '</span></li>'; };
    const top = D.games.filter((x) => Math.abs(x.net) >= 0.3 && (newsTeam === 'ALL' || x.a === newsTeam || x.h === newsTeam)).slice(0, 6);
    el.innerHTML = head +
      '<div class="controls">' + segBtns('ijpos', ijPos, [['ALL', 'All'], ['QB', 'QB'], ['SKILL', 'RB/WR/TE'], ['OL', 'O-line'], ['DEF', 'Defense']]) +
      segBtns('ijst', ijStat, [['ALL', 'Any status'], ['IN', 'In the line'], ['Q', 'Questionable']]) +
      '<div class="field" style="min-width:0"><span class="label">Sort</span>' + segBtns('ijsort', ijSort, [['impact', 'Biggest swing'], ['game', 'By game']]) + '</div></div>' +
      (top.length ? '<div class="panel ijgames"><div class="panel-head"><h3>Games the injuries move most</h3><span class="muted small">Model points gained from the other side’s injuries</span></div><ol>' + top.map(gameLine).join('') + '</ol></div>' : '') +
      '<div class="panel"><div class="panel-head"><h3>Injured regulars</h3><span class="muted small">' + rows.length + ' player' + (rows.length === 1 ? '' : 's') + ' · next game for each team · updated ' + esc(D.asof) + '</span></div>' +
      (shown.length ? '<div class="ijlist">' + shown.map((r) => {
        const w = Math.min(100, 100 * Math.abs(r.pts) / maxPts);
        const fan = r.fan ? '<b>' + esc(r.fan.name) + '</b>' + (r.fan.pos && r.fan.pos !== 'DST' ? ' <span class="ppos pos-' + esc(r.fan.pos) + '">' + esc(r.fan.pos) + '</span>' : '') + (r.fan.team !== r.team ? ' <span class="muted small">' + r.fan.team + '</span>' : '') +
          myStar(r.fan.name) + '<span class="muted small ijwhy">' + esc(r.fan.why) + (r.fan.proj != null ? ' · proj ' + r.fan.proj.toFixed(1) + ' PPR' : '') + '</span>' : '<span class="muted">—</span>';
        return '<div class="ijrow' + (isMine(r.name) ? ' mine' : '') + (r.counted ? '' : ' maybe') + '">' +
          '<div class="ijpts"><b class="num">' + ptsTxt(r.pts) + '</b><span class="ijbar" aria-hidden="true"><i style="width:' + w.toFixed(0) + '%"></i></span><small>' + (r.counted ? 'pts in the line' : 'if he sits') + '</small></div>' +
          '<div class="ijwho"><p><b>' + esc(r.name) + '</b>' + myStar(r.name) + ' <span class="ppos pos-' + esc(r.pos) + '">' + esc(r.pos) + '</span> <span class="muted small">' + r.team + '</span></p>' +
            '<p class="small">' + chip(r) + ' ' + esc(r.injury || '') + (r.carried ? ' <span class="muted">(last week’s report)</span>' : '') + '</p><p class="small muted">' + esc(when(r)) + (r.pos !== 'QB' ? ' · ' + Math.round(r.snap * 100) + '% of snaps' : '') + '</p></div>' +
          '<div class="ijcell"><span class="label">Stepping in</span><div>' + (r.backup ? '<b>' + esc(r.backup.name) + '</b>' + myStar(r.backup.name) + (r.backup.snap != null ? ' <span class="muted small">' + Math.round(r.backup.snap * 100) + '% of snaps</span>' : '') : '<span class="muted">—</span>') + '</div></div>' +
          '<div class="ijcell"><span class="label">Fantasy</span><div>' + fan + '</div></div>' +
          (r.note ? '<p class="ijnote small">' + esc(r.note) + (r.src ? ' <span class="muted">(' + esc(r.src) + ')</span>' : '') + '</p>' : '') + '</div>';
      }).join('') + '</div>' + (rows.length > 25 ? '<div class="tablefoot">' + showMoreBtn('ij-more', ijMore ? 'Show fewer' : 'Show all ' + rows.length) + '</div>' : '')
        : '<p class="muted">No injured regulars match these filters.</p>') + '</div>' +
      '<details class="howto"><summary>How the swing, backup and fantasy picks are estimated</summary><div class="muted small">' +
        '<p><b>Swing:</b> how many points the injury moves the model’s line against his team. Out and doubtful players are already in the line, weighted by their share of snaps over the last 3 games (' + D.k.off + ' points for a full-time offensive starter, ' + D.k.def + ' on defense). A quarterback change uses the model’s QB ratings: about ' + D.k.qb + ' points per 0.1 EPA per dropback between the starter and his backup, so it’s often the biggest swing on the board. Questionable players are assumed to play, so “if he sits” shows what it would cost.</p>' +
        '<p><b>Stepping in:</b> the teammate at his position with the most snaps among backups over the last 3 games (for a QB, the model’s current starter or the next QB by dropbacks).</p>' +
        '<p><b>Fantasy:</b> when the player has missed games this season, the teammate whose targets (or carries + targets for running backs) rose most without him; otherwise the next back or pass-catcher in line. A defensive injury helps the other side: a missing defensive back boosts the opposing WR1, a missing lineman or linebacker the opposing RB1. Projections are this week’s PPR numbers from the Fantasy tab.</p>' +
        '<p>Regulars are players with 50%+ of snaps in their last 3 games, plus starting quarterbacks. Statuses come from the official injury report and late news (see <a href="#news">Headlines</a>); until a team’s new report lists anyone out, last week’s outs carry forward, as the model does.</p></div></details>';
    const rr = () => renderNews();
    el.querySelectorAll('[data-ijpos]').forEach((b) => b.onclick = () => { ijPos = b.dataset.ijpos; ijMore = false; rr(); });
    el.querySelectorAll('[data-ijst]').forEach((b) => b.onclick = () => { ijStat = b.dataset.ijst; ijMore = false; rr(); });
    el.querySelectorAll('[data-ijsort]').forEach((b) => b.onclick = () => { ijSort = b.dataset.ijsort; rr(); });
    const m = el.querySelector('#ij-more'); if (m) m.onclick = () => { ijMore = !ijMore; rr(); };
  }
  window.PP_INJURIES = { render };
})();
