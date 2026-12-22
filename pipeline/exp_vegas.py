"""December 2026 tests behind export.py's vegas_rule and the star player factor (pipeline/star_load.py).

Held-out seasons 2017-2025 (each season predicted by a model fit without it) and 2026 so far, using the site's feature set.

  python exp_vegas.py rules   coin-flip and backup-QB rules vs. the model alone
  python exp_vegas.py star    star player features, alone and with the rules

Results when this was written (Dec 22, 2026):
  rules: held out 65.3% -> 66.5% picks right, Brier 0.2158 -> 0.2124; 2026 (with the actual starters known) 69.8% -> 68.5%,
         Brier 0.2031 -> 0.2049; on the picks the site locked in before kickoff, Weeks 9-15, 57-31 -> 59-29. Shipped.
  star:  alone Brier 0.21583 -> 0.21540 (paired difference -0.0004, standard error 0.00044, better in 6 of 9 seasons);
         with the rules on, 0.21241 -> 0.21260. Not shipped.
  Pulling backup QB ratings toward average (qb_prior -0.06 instead of -0.14) was slightly worse, so that stays.
"""
import sys, pickle
import numpy as np, pandas as pd
from scipy.stats import norm
import train as T
from vegas import vegas_rule

FULL = T.SETS['+ market ratings']


def split(F):
    P = F[F.played]
    return P[(P.season >= 2017) & (P.season <= 2025)].reset_index(drop=True), P[P.season == 2026].reset_index(drop=True)


def show(label, pred, sd, y):
    d = T.scores(np.asarray(pred), sd, np.asarray(y))
    print(f"{label:34s} acc {d['acc']:.4f} brier {d['brier']:.5f} logloss {d['logloss']:.5f} (n={d['n']})")


def rules(F):
    hist, test = split(F)
    cv, sd = T.loso(FULL, hist, 1.0)
    m, rsd, tp = T.fit_eval(FULL, hist, test, 1.0)
    show('2017-25 model alone', cv, sd, hist.margin)
    show('2017-25 with the rules', vegas_rule(hist, cv, sd)[0], sd, hist.margin)
    show('2026 model alone', tp, rsd, test.margin)
    show('2026 with the rules', vegas_rule(test, tp, rsd)[0], rsd, test.margin)


def star(F):
    import star_load as SL
    sv = SL.StarValues(range(2016, 2027))
    G = SL.history_by_group(sv, range(2017, 2027))
    side = lambda col, key: np.array([G.get((s, w, t), {}).get(key, 0.0) for s, w, t in zip(F.season, F.week, F[col])])
    F = F.copy()
    for part in ('vol', 'epa', 'imp'):
        for g in ('RB', 'WR', 'TE', 'DL', 'LB', 'DB', 'OTHER'):
            F[f'd_{part}_{g}'] = side('home', (g, part)) - side('away', (g, part))
        F[f'd_star_{part}'] = sum(F[f'd_{part}_{g}'] for g in ('RB', 'WR', 'TE', 'DL', 'LB', 'DB', 'OTHER'))
    hist, test = split(F)
    cols = FULL + ['d_vol_RB', 'd_vol_WR', 'd_vol_TE', 'd_star_epa', 'd_star_imp']
    for label, c in (('model', FULL), ('model + star factor', cols)):
        cv, sd = T.loso(c, hist, 1.0)
        show('2017-25 ' + label, cv, sd, hist.margin)
        show('2017-25 ' + label + ' + rules', vegas_rule(hist, cv, sd)[0], sd, hist.margin)


if __name__ == '__main__':
    F = T.F
    {'rules': rules, 'star': star}[sys.argv[1] if len(sys.argv) > 1 else 'rules'](F)
