(() => { const s = document.createElement('style'); s.textContent = `.mseedgrid{display: grid;grid-template-columns: repeat(auto-fit,minmax(min(100%,320px),1fr));gap: 14px}.mseeds{list-style: none;margin: 0;padding: 0;display: grid;gap: 4px}.mseed{display: grid;grid-template-columns: 1.8em minmax(0,1fr) auto 3.4em;align-items: center;gap: 8px;padding: 7px 10px;border-radius: 10px;background: var(--surface-2)}.mseed.hunt{background: none;border: 1px dashed var(--line-strong);color: var(--ink-2);padding: 5px 10px}.mseed.mine{box-shadow: inset 3px 0 0 var(--accent)}.mseed .teamcell{min-width: 0}.mnum{font: 800 1.05rem var(--font-display);text-align: center}.mseeds:first-of-type .mseed:first-child .mnum{color: var(--accent)}.mnick{color: var(--ink-2);font-size: 0.9rem;overflow: hidden;text-overflow: ellipsis;white-space: nowrap}.mrec{font-weight: 700}.mtag{font: 800 0.6rem/1 var(--font-body);letter-spacing: 0.08em;text-transform: uppercase;color: var(--muted);text-align: right}.mconf .panel-head{margin-bottom: 10px}.mnotes h3{margin: 0}.mnotes ul{margin: 8px 0 0;padding-left: 18px;display: grid;gap: 5px}.mstand>summary{cursor: pointer}.mstgrid{display: grid;grid-template-columns: repeat(auto-fit,minmax(min(100%,260px),1fr));gap: 12px 20px;margin-top: 8px}.mst{width: 100%;font-size: 0.9rem}.mst th,.mst td{padding: 5px 6px}.mst tr.mine td{background: color-mix(in oklab,var(--accent) 10%,var(--surface))}.mpbar .sharebtn{margin-left: auto}@media (max-width: 560px){.mseed{grid-template-columns: 1.6em minmax(0,1fr) auto 2.8em;gap: 6px;padding: 6px 8px}.mpbar .sharebtn{margin-left: 0}}.mwkseg .seg button small{opacity: 0.7}@media (max-width: 560px){.mwkseg .seg{display: grid;grid-template-columns: repeat(6,minmax(0,1fr));width: 100%}.mwkseg .seg button{padding: 6px 2px;line-height: 1.15}.mwkseg .seg button small{display: block;margin: 1px 0 0}}`; document.head.appendChild(s); })();
// ---------- Playoff Machine (Playoffs tab): pick the rest of the season, get both conferences' seeds ----------
// Loaded on first use (docs/machine.js; inline in the Claude preview). Picks are saved in this browser and can be shared as a
// link (#machine?p=...). Tiebreakers follow the NFL's order through strength of schedule; the points-based steps after that
// can't be known for games that haven't been played, so a coin toss (decided here by the model's rating) settles the rest.
(() => {
  const EPS = 1e-9;
  const zero = () => ({ w: 0, l: 0, t: 0 });
  const pctOf = (r) => { const n = r.w + r.l + r.t; return n ? (r.w + r.t / 2) / n : 0; };
  const addRes = (r, s) => { if (s === 1) r.w++; else if (s === 0) r.l++; else r.t++; };

  // ---------- the engine (pure: results + divisions in, standings out) ----------
  // results: [{ a, h, r: 'a' | 'h' | 't' }]; divs: { 'AFC East': [...], ... }; coin: team -> number (higher wins a coin toss)
  function standings(results, divs, coin) {
    const DIV = {}, CONF = {};
    for (const [d, ts] of Object.entries(divs)) for (const t of ts) { DIV[t] = d; CONF[t] = d.slice(0, 3); }
    const S = {};
    for (const t of Object.keys(DIV)) S[t] = { all: zero(), div: zero(), conf: zero(), g: [] };
    for (const x of results) {
      const sa = x.r === 'a' ? 1 : x.r === 'h' ? 0 : 0.5;
      for (const [t, o, s] of [[x.a, x.h, sa], [x.h, x.a, 1 - sa]]) {
        const T = S[t]; if (!T) continue;
        addRes(T.all, s); if (DIV[t] === DIV[o]) addRes(T.div, s); if (CONF[t] === CONF[o]) addRes(T.conf, s);
        T.g.push({ o, s });
      }
    }
    const P = (t) => pctOf(S[t].all);
    const vs = (t, G) => { const r = zero(); for (const x of S[t].g) if (G.includes(x.o) && x.o !== t) addRes(r, x.s); return r; };
    const opps = (t) => new Set(S[t].g.map((x) => x.o));
    const recOf = (rs) => rs.reduce((a, r) => ({ w: a.w + r.w, l: a.l + r.l, t: a.t + r.t }), zero());
    // each step returns team -> value (higher is better), or null when it doesn't apply
    const STEP = {
      h2h: (G) => { const v = {}; for (const t of G) { const r = vs(t, G); if (r.w + r.l + r.t === 0) return null; v[t] = pctOf(r); } return v; },
      sweep: (G) => {   // 3+ clubs: one beat each of the others, or one lost to each of the others
        const beatAll = (t) => G.every((o) => o === t || (() => { const r = vs(t, [o]); return r.w > 0 && r.l === 0 && r.t === 0; })());
        const lostAll = (t) => G.every((o) => o === t || (() => { const r = vs(t, [o]); return r.l > 0 && r.w === 0 && r.t === 0; })());
        const top = G.find(beatAll); if (top) return Object.fromEntries(G.map((t) => [t, t === top ? 1 : 0]));
        const low = G.find(lostAll); if (low) return Object.fromEntries(G.map((t) => [t, t === low ? 0 : 1]));
        return null;
      },
      div: (G) => Object.fromEntries(G.map((t) => [t, pctOf(S[t].div)])),
      conf: (G) => Object.fromEntries(G.map((t) => [t, pctOf(S[t].conf)])),
      common: (G, min) => {
        let common = null;
        for (const t of G) { const o = opps(t); common = common ? new Set([...common].filter((x) => o.has(x))) : o; }
        for (const t of G) common.delete(t);
        const v = {};
        for (const t of G) { const r = zero(); for (const x of S[t].g) if (common.has(x.o)) addRes(r, x.s); if (min && r.w + r.l + r.t < min) return null; v[t] = pctOf(r); }
        return common.size ? v : null;
      },
      sov: (G) => Object.fromEntries(G.map((t) => [t, pctOf(recOf(S[t].g.filter((x) => x.s === 1).map((x) => S[x.o].all)))])),
      sos: (G) => Object.fromEntries(G.map((t) => [t, pctOf(recOf(S[t].g.map((x) => S[x.o].all)))])),
      coin: (G) => Object.fromEntries(G.map((t) => [t, coin ? coin[t] || 0 : 0])),
    };
    const DIV_STEPS = [['h2h'], ['div'], ['common', 0], ['conf'], ['sov'], ['sos'], ['coin']];
    const WC2 = [['h2h'], ['conf'], ['common', 4], ['sov'], ['sos'], ['coin']];
    const WC3 = [['sweep'], ['conf'], ['common', 4], ['sov'], ['sos'], ['coin']];
    // the best club of a tied group; whenever a step drops a club, start again from step 1 with the clubs left
    function best(G, kind, why) {
      let grp = G.slice();
      for (let guard = 0; guard < 20; guard++) {
        if (grp.length === 1) return grp[0];
        const steps = kind === 'div' ? DIV_STEPS : grp.length === 2 ? WC2 : WC3;
        let cut = false;
        for (const [name, arg] of steps) {
          const v = STEP[name](grp, arg); if (!v) continue;
          const top = Math.max(...grp.map((t) => v[t]));
          const keep = grp.filter((t) => v[t] > top - EPS);
          if (keep.length < grp.length) {
            why.step = name;
            if (keep.length === 1) { why.over = G.filter((t) => t !== keep[0]); return keep[0]; }
            grp = keep; cut = true; break;
          }
        }
        if (!cut) { grp.sort(); return grp[0]; }
      }
      return grp[0];
    }
    const notes = [];
    const divOrder = {}, divRank = {};
    for (const d of Object.keys(divs)) {
      let rem = divs[d].slice(); const out = [];
      while (rem.length) {
        const top = Math.max(...rem.map(P)), tied = rem.filter((t) => P(t) > top - EPS);
        let pick = tied[0];
        if (tied.length > 1) { const why = {}; pick = best(tied, 'div', why); if (!out.length) notes.push({ kind: 'div', d, t: pick, over: tied.filter((x) => x !== pick), step: why.step }); }
        out.push(pick); rem = rem.filter((t) => t !== pick);
      }
      divOrder[d] = out; out.forEach((t, i) => { divRank[t] = i; });
    }
    function rank(pool, from) {   // seeds in order; ties go to the highest-ranked club of each division first
      const out = []; let rem = pool.slice();
      while (rem.length) {
        const top = Math.max(...rem.map(P)), tied = rem.filter((t) => P(t) > top - EPS);
        let pick = tied[0];
        if (tied.length > 1) {
          const byDiv = {};
          for (const t of tied) if (!byDiv[DIV[t]] || divRank[t] < divRank[byDiv[DIV[t]]]) byDiv[DIV[t]] = t;
          const cand = Object.values(byDiv);
          const why = {};
          pick = cand.length === 1 ? cand[0] : best(cand, 'wc', why);
          if (from + out.length <= 8) notes.push({ kind: 'seed', seed: from + out.length, t: pick, over: tied.filter((x) => x !== pick), step: cand.length === 1 ? 'divtb' : why.step, conf: CONF[pick] });
        }
        out.push(pick); rem = rem.filter((t) => t !== pick);
      }
      return out;
    }
    const conf = {};
    for (const c of ['AFC', 'NFC']) {
      const ds = Object.keys(divs).filter((d) => d.startsWith(c));
      const winners = rank(ds.map((d) => divOrder[d][0]), 1);
      const wc = rank(Object.keys(DIV).filter((t) => CONF[t] === c && !winners.includes(t)), 5);
      conf[c] = { seeds: [...winners, ...wc.slice(0, 3)], hunt: wc.slice(3) };
    }
    return { S, conf, divOrder, notes, pct: P };
  }

  // ---------- picks: saved, filled, shared ----------
  const ALL = games.slice().sort((a, b) => (a.id < b.id ? -1 : 1));   // stable order for share links
  const OPEN = ALL.filter((g) => !g.done);
  let picks = prefs.get('machine', {}) || {};
  for (const id of Object.keys(picks)) { const g = gameById(id); if (!g || g.done || !['a', 'h'].includes(picks[id])) delete picks[id]; }
  let mWeek = OPEN.length ? OPEN[0].wk : 18, mConf = 'AFC', standOpen = false;
  const save = () => prefs.set('machine', picks);
  const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
  function encode() {
    const vals = ALL.map((g) => (g.done ? 0 : picks[g.id] === 'a' ? 1 : picks[g.id] === 'h' ? 2 : 0));
    let start = vals.findIndex((v) => v); if (start < 0) return '';
    let end = vals.length; while (end > start && !vals[end - 1]) end--;
    let s = start.toString(36) + '.';
    for (let i = start; i < end; i += 3) s += B64[(vals[i] || 0) * 16 + (vals[i + 1] || 0) * 4 + (vals[i + 2] || 0)];
    return s;
  }
  function decode(code) {
    const m = /^([0-9a-z]+)\.([A-Za-z0-9_-]*)$/.exec(code || ''); if (!m) return null;
    const out = {}; let i = parseInt(m[1], 36);
    for (const ch of m[2]) {
      const n = B64.indexOf(ch); if (n < 0) return null;
      for (const v of [n >> 4, (n >> 2) & 3, n & 3]) { const g = ALL[i++]; if (g && !g.done && (v === 1 || v === 2)) out[g.id] = v === 1 ? 'a' : 'h'; }
    }
    return out;
  }
  function load(code) { const p = decode(code); if (p) { picks = p; save(); toast('Loaded a shared bracket: ' + Object.keys(p).length + ' picks'); } else if (code) toast('That bracket link didn’t work.'); }
  const fill = (how, which) => { for (const g of which) picks[g.id] = how === 'home' ? 'h' : g.p >= 0.5 ? 'h' : 'a'; save(); };

  // ---------- the view ----------
  const LABEL = { h2h: 'head-to-head', sweep: 'a head-to-head sweep', div: 'division record', common: 'record in common games', conf: 'conference record', sov: 'strength of victory', sos: 'strength of schedule', coin: 'a coin toss (the model’s rating stands in)', divtb: 'the division tiebreaker' };
  const ord = (n) => n + (n === 1 ? 'st' : n === 2 ? 'nd' : n === 3 ? 'rd' : 'th');
  function compute() {
    const res = [];
    for (const g of games) {
      if (g.done) res.push({ a: g.a, h: g.h, r: g.hs > g.as ? 'h' : g.as > g.hs ? 'a' : 't' });
      else if (picks[g.id]) res.push({ a: g.a, h: g.h, r: picks[g.id] });
    }
    return standings(res, DIVS, RATING);
  }
  const rec = (S, t) => fmtRec(S[t].all);
  function seedsHtml(R, c) {
    const s = R.conf[c].seeds, S = R.S;
    const row = (t, i, hunt) => '<li class="mseed' + (hunt ? ' hunt' : '') + (t === myTeam ? ' mine' : '') + '"><span class="mnum">' + (hunt ? '' : i + 1) + '</span><span class="teamcell"><span class="abbr">' + t + '</span><span class="mnick">' + esc(nick(t)) + '</span></span>' +
      '<span class="num mrec">' + rec(S, t) + '</span><span class="mtag">' + (hunt ? '' : i < 4 ? (i === 0 ? 'Bye' : 'Div') : 'WC') + '</span></li>';
    return '<div class="panel mconf"><div class="panel-head"><h3>' + c + '</h3><span class="muted small">Wild Card: ' + s[6] + ' @ ' + s[1] + ', ' + s[5] + ' @ ' + s[2] + ', ' + s[4] + ' @ ' + s[3] + '</span></div>' +
      '<ol class="mseeds">' + s.map((t, i) => row(t, i)).join('') + '</ol>' +
      '<p class="label" style="margin:10px 0 4px">In the hunt</p><ol class="mseeds">' + R.conf[c].hunt.slice(0, 3).map((t) => row(t, 0, true)).join('') + '</ol></div>';
  }
  function render(el, head) {
    const R = compute(), weeks = [...new Set(OPEN.map((g) => g.wk))].sort((a, b) => a - b);
    if (!weeks.includes(mWeek)) mWeek = weeks[0];
    const n = OPEN.filter((g) => picks[g.id]).length, wkGames = OPEN.filter((g) => g.wk === mWeek).sort((a, b) => kickDate(a) - kickDate(b) || (a.id < b.id ? -1 : 1));
    SHARES.machine = () => {
      const line = (c) => c + ': ' + R.conf[c].seeds.map((t, i) => (i + 1) + ' ' + t).join(', ');
      return { title: 'My NFL playoff picture', text: 'My NFL playoff picture (Pocket Protector Playoff Machine)\n' + line('AFC') + '\n' + line('NFC') + (n < OPEN.length ? '\n' + n + ' of ' + OPEN.length + ' games picked' : ''), url: SITE_ABS + '#machine' + (n ? '?p=' + encode() : '') };
    };
    const notes = R.notes.filter((x) => x.kind === 'div' || x.seed <= 8);
    el.innerHTML = head +
      (OPEN.length ? '' : '<p class="notice">The regular season is over: these are the final seeds.</p>') +
      '<div class="mseedgrid">' + seedsHtml(R, 'AFC') + seedsHtml(R, 'NFC') + '</div>' +
      (notes.length ? '<div class="panel mnotes"><h3>Tiebreakers in play</h3><ul>' + notes.map((x) => '<li>' + (x.kind === 'div'
        ? '<b>' + x.t + '</b> wins the ' + esc(x.d) + ' over ' + x.over.join(', ') + ' on ' + LABEL[x.step]
        : '<b>' + x.t + '</b> takes the ' + x.conf + ' ' + ord(x.seed) + ' seed' + (x.over.length ? ' over ' + x.over.join(', ') : '') + ' on ' + LABEL[x.step]) + '.</li>').join('') + '</ul></div>' : '') +
      (OPEN.length ? '<div class="panel" id="mpick"><div class="panel-head"><h3>Pick the winners</h3><span class="muted small">' + n + ' of ' + OPEN.length + ' games picked · unpicked games don’t count yet</span></div>' +
        '<div class="mpbar"><button type="button" class="btn small" data-mfill="model">Model favorites</button><button type="button" class="btn small" data-mfill="home">Home teams</button><button type="button" class="btn small ghost" data-mfill="reset">Reset</button>' +
        shareBtn('machine', 'Share my bracket') + '</div>' +
        '<div class="controls mwkseg">' + segBtns('mwk', String(mWeek), weeks.map((w) => [String(w), '<span class="hide-sm">Wk </span>' + w + '<small>' + OPEN.filter((g) => g.wk === w && picks[g.id]).length + '/' + OPEN.filter((g) => g.wk === w).length + '</small>'])) + '</div>' +
        '<div class="mplist">' + wkGames.map((g) => {
          const side = (t, home) => { const on = picks[g.id] === (home ? 'h' : 'a'), p = home ? g.p : 1 - g.p;
            return '<button type="button" class="mpteam' + (on ? ' on' : '') + '" data-mm="' + g.id + '" data-side="' + (home ? 'h' : 'a') + '" aria-pressed="' + on + '" aria-label="' + esc((on ? 'Picked: ' : 'Pick ') + full(t) + ' (' + rec(R.S, t) + ')') + '">' +
              '<span class="abbr">' + t + '</span><span class="tn">' + esc(nick(t)) + '</span><span class="muted small num mpp" title="Model win chance">' + pct(p) + '</span></button>'; };
          return '<div class="mprow' + (isMyGame(g) ? ' mine' : '') + '"><span class="mpwhen muted small">' + kick(g) + '</span>' + side(g.a, false) + '<span class="mpat muted" aria-hidden="true">@</span>' + side(g.h, true) +
            '<span class="mpres">' + (picks[g.id] ? '<button type="button" class="linkbtn small" data-mclear="' + g.id + '" aria-label="Clear this pick">Clear</button>' : '') + '</span></div>';
        }).join('') + '</div>' +
        '<div class="mpbar" style="margin-top:10px"><button type="button" class="btn small ghost" data-mfill="week">Fill Week ' + mWeek + ' with model favorites</button>' + (mWeek < weeks[weeks.length - 1] ? '<button type="button" class="btn small" data-mnext="1">Next: Week ' + weeks[weeks.indexOf(mWeek) + 1] + ' ›</button>' : '') + '</div></div>' : '') +
      '<details class="panel mstand"' + (standOpen ? ' open' : '') + '><summary><h3 style="display:inline">Division standings</h3> <span class="muted small">records with your picks, division and conference records for tiebreakers</span></summary>' +
        '<div class="controls" style="margin-top:10px">' + segBtns('mconf', mConf, [['AFC', 'AFC'], ['NFC', 'NFC']]) + '</div><div class="mstgrid">' +
        Object.keys(DIVS).filter((d) => d.startsWith(mConf)).map((d) => '<div><p class="label">' + esc(d) + '</p><table class="mst"><thead><tr><th class="l">Team</th><th>W-L-T</th><th>Div</th><th>Conf</th></tr></thead><tbody>' +
          R.divOrder[d].map((t) => '<tr' + (t === myTeam ? ' class="mine"' : '') + '><td class="l"><b>' + t + '</b> <span class="hide-sm muted">' + esc(nick(t)) + '</span></td><td class="num">' + rec(R.S, t) + '</td><td class="num">' + fmtRec(R.S[t].div) + '</td><td class="num">' + fmtRec(R.S[t].conf) + '</td></tr>').join('') +
          '</tbody></table></div>').join('') + '</div></details>' +
      '<details class="howto"><summary>How the seeds and tiebreakers work</summary><div class="muted small"><p>Four division winners get seeds 1–4 by record; the next three teams by record get 5–7. The 1 seed has the only bye. Finished games use real scores; the games you pick count as wins and losses (no ties), and games you haven’t picked don’t count yet.</p>' +
        '<p>Ties follow the NFL’s procedure: within a division, head-to-head, division record, common games, conference record, strength of victory, strength of schedule. For wild cards and seeding, ties within a division are settled first; then head-to-head (a sweep, with three or more teams), conference record, common games (four or more), strength of victory and strength of schedule. Whenever a team drops out, the steps start over for those left. The NFL’s later steps use points scored and allowed, which can’t be known for picked games, so a coin toss settles anything still tied; the model’s rating stands in for the coin here.</p></div></details>';
    const rerender = () => renderPlayoffs();
    el.querySelectorAll('[data-mm]').forEach((b) => b.onclick = () => { const id = b.dataset.mm, s = b.dataset.side; if (picks[id] === s) delete picks[id]; else picks[id] = s; save(); rerender(); });
    el.querySelectorAll('[data-mclear]').forEach((b) => b.onclick = () => { delete picks[b.dataset.mclear]; save(); rerender(); });
    el.querySelectorAll('[data-mfill]').forEach((b) => b.onclick = () => { const k = b.dataset.mfill;
      if (k === 'reset') { picks = {}; save(); } else if (k === 'week') fill('model', wkGames); else fill(k, OPEN);
      rerender(); });
    el.querySelectorAll('[data-mwk]').forEach((b) => b.onclick = () => { mWeek = +b.dataset.mwk; rerender(); });
    const nx = el.querySelector('[data-mnext]'); if (nx) nx.onclick = () => { mWeek = weeks[weeks.indexOf(mWeek) + 1]; rerender(); const p = el.querySelector('.mplist'); if (p) p.scrollIntoView({ block: 'start', behavior: 'smooth' }); };
    el.querySelectorAll('[data-mconf]').forEach((b) => b.onclick = (e) => { e.preventDefault(); mConf = b.dataset.mconf; standOpen = true; rerender(); });
    const dd = el.querySelector('.mstand'); if (dd) dd.ontoggle = () => { standOpen = dd.open; };
  }
  window.PP_MACHINE = { render, standings, encode, decode, load, picks: () => picks };
})();
