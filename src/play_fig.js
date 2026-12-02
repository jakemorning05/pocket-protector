  // ---------- cartoon players: one original figure per position, dressed in the team's colors (no faces, logos or photos) ----------
  // Each pose is a stick skeleton (angles in degrees: 0 = straight down, 90 = forward, 180 = up, -90 = back) drawn with
  // thick rounded strokes. Poses become <symbol>s once; each card <use>s one and colors it through CSS variables:
  // --fj jersey, --ft trim, --fh helmet, --fp pants, --fa gloves/arm sleeves, --fm face mask, --fs socks, --fo towel.
  const POSES = {
    QB: { hip: [47, 74], lean: -6, head: 4, arms: [[100, 84], [-128, 172]], legs: [[34, 14], [-24, -42]], ball: 'back', air: 0 },
    RB: { hip: [47, 71], lean: 24, head: -12, arms: [[24, 130], [-54, 26]], legs: [[96, 8], [-36, -78]], ball: 'front', air: 2 },
    WR: { hip: [50, 66], lean: -4, head: -20, arms: [[164, 182], [196, 178]], legs: [[64, -8], [-6, -64]], ball: 'up', air: 10 },
    TE: { hip: [45, 73], lean: 16, head: -6, arms: [[94, 92], [16, 120]], legs: [[58, -2], [-30, -66]], ball: 'tuck', air: 1 },
    DL: { hip: [44, 75], lean: 42, head: -26, arms: [[138, 166], [74, 96]], legs: [[70, 4], [-30, -50]], ball: '', air: 0 },
    LB: { hip: [46, 75], lean: 34, head: -18, arms: [[78, 104], [58, 92]], legs: [[58, 2], [-38, -64]], ball: '', air: 0 },
    DB: { hip: [50, 67], lean: 8, head: -14, arms: [[158, 172], [-42, 18]], legs: [[70, -18], [-18, -82]], ball: 'up1', air: 8 },
  };
  const FIG_KEY = (pos) => (POSES[pos] ? pos : 'LB');
  const rad = (d) => d * Math.PI / 180;
  const step = (p, a, l) => [p[0] + Math.sin(rad(a)) * l, p[1] + Math.cos(rad(a)) * l];
  const f1 = (n) => Math.round(n * 10) / 10;
  const pt = (q) => f1(q[0]) + ' ' + f1(q[1]);
  const LACE = '#F4EFE6', BALL = '#8A4B22', CLEAT = '#15171d', DARK = '#0B0F1A', INK = '#0B0F1A', STICK = 'rgba(244,246,250,.92)';
  // every shape is drawn twice in the main pass (dark ink outline, then its color) and once, fatter, in a white "sticker" pass
  function pose(P) {
    const hip = P.hip, up = 180 - P.lean;           // torso points up, tipped forward (+x) by the lean
    const neck = step(hip, up, 30), sh = step(hip, up, 26), head = step(neck, 180 - P.lean - P.head, 8.5);
    const perp = (p, d) => [p[0] + Math.cos(rad(P.lean)) * d, p[1] + Math.sin(rad(P.lean)) * d];
    const limb = (root, [a1, a2], l1, l2) => { const m = step(root, a1, l1); return [root, m, step(m, a2, l2)]; };
    const legF = limb(perp(hip, 3), P.legs[0], 18, 17), legB = limb(perp(hip, -3), P.legs[1], 18, 17);
    const armF = limb(perp(sh, 4), P.arms[0], 14, 13), armB = limb(perp(sh, -4), P.arms[1], 14, 13);
    const s1 = step(hip, up, 4), s2 = step(hip, up, 26), s3 = step(hip, up, 31);
    const torsoD = 'M' + [perp(s1, -9), perp(s1, 9), perp(s2, 15), perp(s3, 10), perp(s3, -10), perp(s2, -15)].map(pt).join('L') + 'Z';
    const fx = Math.cos(rad(P.lean + P.head)), fy = Math.sin(rad(P.lean + P.head));
    const hp = (dx, dy) => [head[0] + dx * fx - dy * fy, head[1] + dx * fy + dy * fx];
    const footOf = (L) => { const e = L[2], a = Math.atan2(e[1] - L[1][1], e[0] - L[1][0]) * 180 / Math.PI; return [[e[0] + 2.5, e[1] + 1], Math.max(-35, Math.min(35, a - 90))]; };
    const ballAt = P.ball === 'back' ? [armB[2], -40] : P.ball === 'front' ? [step(armF[1], P.arms[0][1], 8), 25] : P.ball === 'tuck' ? [step(armB[1], P.arms[1][1], 8), 20]
      : P.ball === 'up' ? [[(armF[2][0] + armB[2][0]) / 2 + 2, Math.min(armF[2][1], armB[2][1]) - 5], -10] : P.ball === 'up1' ? [[armF[2][0] + 2, armF[2][1] - 5.5], -20] : null;
    const draw = (stick) => {
      const o = stick ? 6 : 2.6, ink = stick ? STICK : INK;
      const seg = (a, b, w, col) => '<path d="M' + pt(a) + 'L' + pt(b) + '" style="stroke:' + ink + ';stroke-width:' + (w + o) + '"/>' + (stick ? '' : '<path d="M' + pt(a) + 'L' + pt(b) + '" style="stroke:' + col + ';stroke-width:' + w + '"/>');
      const shape = (tag, attrs, col) => '<' + tag + ' ' + attrs + ' style="fill:' + ink + ';stroke:' + ink + ';stroke-width:' + o + ';stroke-linejoin:round"/>' + (stick ? '' : '<' + tag + ' ' + attrs + ' style="fill:' + col + '"/>');
      const circ = (c, r, col) => shape('circle', 'cx="' + f1(c[0]) + '" cy="' + f1(c[1]) + '" r="' + r + '"', col);
      const foot = (L) => { const [c, a] = footOf(L); return shape('ellipse', 'cx="' + f1(c[0]) + '" cy="' + f1(c[1]) + '" rx="6.5" ry="3.4" transform="rotate(' + f1(a) + ' ' + pt(c) + ')"', CLEAT); };
      const leg = (L) => seg(L[0], L[1], 11.5, 'var(--fp)') + seg(L[1], L[2], 9, 'var(--fs)') + foot(L);
      const arm = (A) => seg(A[0], A[1], 8.5, 'var(--fj)') + seg(A[1], A[2], 7, 'var(--fa)') + circ(A[2], 4.3, 'var(--fa)');
      const ball = () => ballAt ? '<g transform="translate(' + pt(ballAt[0]) + ') rotate(' + ballAt[1] + ')">' + shape('ellipse', 'rx="7.2" ry="4.4"', BALL) +
        (stick ? '' : '<path d="M-3 0H3M-2 -1.4V1.4M0 -1.4V1.4M2 -1.4V1.4" style="stroke:' + LACE + ';stroke-width:.9"/>') + '</g>' : '';
      const helmet = circ(head, 11, 'var(--fh)') + (stick ? '' :
        '<path d="M' + pt(hp(-9.5, -3)) + 'Q' + pt(hp(-1, -14)) + ' ' + pt(hp(8, -6)) + '" style="stroke:var(--ft);stroke-width:2.4"/>' +
        '<path d="M' + pt(hp(3, -4.5)) + 'L' + pt(hp(10.2, -4)) + 'L' + pt(hp(10.6, 4.5)) + 'L' + pt(hp(4, 6)) + 'Z" style="fill:' + DARK + ';stroke:' + DARK + ';stroke-width:1;stroke-linejoin:round"/>' +
        '<path d="M' + pt(hp(9, -1)) + 'L' + pt(hp(14, -1)) + 'M' + pt(hp(9, 3.6)) + 'L' + pt(hp(14, 3.6)) + 'M' + pt(hp(14, -2.4)) + 'L' + pt(hp(14, 7)) + 'L' + pt(hp(9, 8.4)) + '" style="stroke:' + INK + ';stroke-width:3.4;stroke-linejoin:round"/>' +
        '<path d="M' + pt(hp(9, -1)) + 'L' + pt(hp(14, -1)) + 'M' + pt(hp(9, 3.6)) + 'L' + pt(hp(14, 3.6)) + 'M' + pt(hp(14, -2.4)) + 'L' + pt(hp(14, 7)) + 'L' + pt(hp(9, 8.4)) + '" style="stroke:var(--fm);stroke-width:1.7;stroke-linejoin:round"/>' +
        '<circle cx="' + f1(hp(-2.5, 2)[0]) + '" cy="' + f1(hp(-2.5, 2)[1]) + '" r="1.5" style="fill:' + DARK + ';opacity:.5"/>');
      const torso = shape('path', 'd="' + torsoD + '"', 'var(--fj)') + (stick ? '' :
        '<path d="' + torsoD + '" style="fill:none;stroke:var(--fj);stroke-width:4;stroke-linejoin:round"/>' +
        '<path d="M' + pt(perp(s1, -9.5)) + 'L' + pt(perp(s1, 9.5)) + '" style="stroke:var(--ft);stroke-width:2.2"/>' +
        (() => { const a = perp(step(hip, up, 2.5), 6); return '<rect x="' + f1(a[0] - 2) + '" y="' + f1(a[1]) + '" width="5" height="10" rx="1.5" transform="rotate(' + f1(P.lean / 2) + ' ' + pt(a) + ')" style="fill:#F4F6FA;stroke:' + INK + ';stroke-width:.8;display:var(--fo)"/>'; })());
      const pants = circ(hip, 9.5, 'var(--fp)');
      const front = P.ball === 'back' || P.ball === 'tuck' ? ball() + arm(armF) : arm(armF) + ball();
      return (P.ball === 'tuck' ? '' : arm(armB)) + leg(legB) + pants + leg(legF) + torso + (P.ball === 'tuck' ? arm(armB) : '') + helmet + front;
    };
    const shadow = '<ellipse cx="' + f1(hip[0] + 2) + '" cy="113" rx="' + (26 - P.air) + '" ry="3.6" style="fill:#05070f;opacity:.3"/>';
    const c = step(hip, up, 17);
    return { svg: shadow + '<g style="stroke-linecap:round;fill:none">' + draw(true) + draw(false) + '</g>', num: [f1(c[0]), f1(c[1] + 4), P.lean] };
  }
  const FIGS = Object.fromEntries(Object.entries(POSES).map(([k, P]) => [k, pose(P)]));
  // uniforms by team: [jersey, trim, helmet, pants]
  const UNI = {
    ARI: ['#97233F', '#FFFFFF', '#F2F2F2', '#F2F2F2'], ATL: ['#1A1A1A', '#A71930', '#1A1A1A', '#F2F2F2'], BAL: ['#241773', '#9E7C0C', '#111111', '#F2F2F2'],
    BUF: ['#00338D', '#C60C30', '#F2F2F2', '#F2F2F2'], CAR: ['#0085CA', '#101820', '#BFC0BF', '#BFC0BF'], CHI: ['#0B162A', '#C83803', '#0B162A', '#F2F2F2'],
    CIN: ['#1A1A1A', '#FB4F14', '#FB4F14', '#F2F2F2'], CLE: ['#4E3524', '#FF3C00', '#FF3C00', '#F2F2F2'], DAL: ['#003594', '#869397', '#B0B7BC', '#B0B7BC'],
    DEN: ['#FB4F14', '#002244', '#002244', '#F2F2F2'], DET: ['#0076B6', '#B0B7BC', '#B0B7BC', '#B0B7BC'], GB: ['#203731', '#FFB612', '#FFB612', '#FFB612'],
    HOU: ['#03202F', '#A71930', '#03202F', '#F2F2F2'], IND: ['#002C5F', '#A2AAAD', '#F2F2F2', '#F2F2F2'], JAX: ['#006778', '#D7A22A', '#101820', '#F2F2F2'],
    KC: ['#E31837', '#FFB81C', '#E31837', '#F2F2F2'], LA: ['#003594', '#FFA300', '#003594', '#FFD100'], LAC: ['#0080C6', '#FFC20E', '#0080C6', '#F2F2F2'],
    LV: ['#101820', '#A5ACAF', '#A5ACAF', '#A5ACAF'], MIA: ['#008E97', '#FC4C02', '#F2F2F2', '#F2F2F2'], MIN: ['#4F2683', '#FFC62F', '#4F2683', '#F2F2F2'],
    NE: ['#002244', '#C60C30', '#B0B7BC', '#002244'], NO: ['#101820', '#D3BC8D', '#D3BC8D', '#D3BC8D'], NYG: ['#0B2265', '#A71930', '#0B2265', '#B9BEC4'],
    NYJ: ['#125740', '#F2F2F2', '#125740', '#F2F2F2'], PHI: ['#004C54', '#A5ACAF', '#004C54', '#F2F2F2'], PIT: ['#101820', '#FFB612', '#101820', '#FFB612'],
    SEA: ['#002244', '#69BE28', '#002244', '#002244'], SF: ['#AA0000', '#B3995D', '#B3995D', '#B3995D'], TB: ['#D50A0A', '#34302B', '#4E4A44', '#4E4A44'],
    TEN: ['#0C2340', '#4B92DB', '#0C2340', '#F2F2F2'], WAS: ['#5A1414', '#FFB612', '#5A1414', '#FFB612'],
  };
  const hashStr = (s) => { let h = 2166136261; for (const ch of String(s)) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
  // per-player touches (gloves, mask, socks, towel, facing) picked from his id, so a player always looks the same
  function figVars(pid, team) {
    const u = UNI[team] || ['#444', '#bbb', '#444', '#ddd'], h = hashStr(pid);
    const arm = ['#15171d', '#F2F2F2', u[0], u[1]][h % 4], mask = ['#C9CED6', '#F2F2F2', '#15171d', u[1]][(h >> 3) % 4];
    const sock = [u[0], '#F2F2F2', u[0], u[1]][(h >> 6) % 4];
    return { style: '--fj:' + u[0] + ';--ft:' + u[1] + ';--fh:' + u[2] + ';--fp:' + u[3] + ';--fa:' + arm + ';--fm:' + mask + ';--fs:' + sock + ';--fo:' + ((h >> 9) % 3 ? 'none' : 'inline'),
      flip: (h >> 12) % 4 === 0, num: u[0] === '#F2F2F2' ? u[1] : '#FFFFFF', numEdge: u[1] };
  }
  function figSymbols() {
    if (document.getElementById('pp-figs')) return;
    const box = document.createElement('div');
    box.innerHTML = '<svg id="pp-figs" width="0" height="0" style="position:absolute;width:0;height:0;overflow:hidden" aria-hidden="true" focusable="false"><defs>' +
      Object.entries(FIGS).map(([k, f]) => '<symbol id="ppf-' + k + '" viewBox="0 0 100 120">' + f.svg + '</symbol>').join('') + '</defs></svg>';
    document.body.appendChild(box.firstChild);
  }
  function figHtml(pid, pos, team, jersey) {
    const k = FIG_KEY(pos), F = FIGS[k], v = figVars(pid, team);
    const [nx, ny, rot] = F.num, x = v.flip ? 100 - nx : nx, r = v.flip ? -rot : rot;
    return '<svg class="pc-fig" viewBox="0 0 100 120" aria-hidden="true" focusable="false" style="' + v.style + '">' +
      '<use href="#ppf-' + k + '"' + (v.flip ? ' transform="translate(100 0) scale(-1 1)"' : '') + '/>' +
      (jersey != null ? '<text x="' + x + '" y="' + ny + '" transform="rotate(' + r + ' ' + x + ' ' + ny + ')" text-anchor="middle" style="fill:' + v.num + ';stroke:' + v.numEdge + ';stroke-width:1.1;paint-order:stroke;font:800 ' + (String(jersey).length > 1 ? 11 : 12.5) + 'px var(--font-display)">' + jersey + '</text>' : '') + '</svg>';
  }
