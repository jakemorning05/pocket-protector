"""Going with Vegas where the model is weakest (used by export.py; tests in exp_vegas.py)."""
import numpy as np
from scipy.stats import norm

# Held out 2017-25 the betting line beats the model, most of all in two kinds of games, so there the site uses the line:
#  - coin flips: the model is within 5 points of 50% while the line has a clear favorite (3+ points)
#  - backup quarterbacks: a starter with under ~150 recent NFL dropbacks (about four games), whose rating is mostly a guess
# Held out 2017-25: picks right 65.3% -> 66.5%, Brier 0.2158 -> 0.2124 (2,375 games); on the picks the site locked in
# Weeks 9-15 of 2026 it would have gone 59-29 instead of 57-31. pipeline/exp_vegas.py has the tests. The raw model number
# stays in p_raw / m_raw (and the Edge Finder can say when the line was used).
CF_P, CF_SPREAD, BACKUP_DB = 0.05, 3.0, 150


def vegas_rule(df, pred, sd):
    """(final margin, reason per row: '' / 'coin flip' / 'backup QB'). spread_line is the home margin the line expects."""
    p = norm.cdf(np.asarray(pred) / sd)
    line = df.spread_line.values
    has = ~np.isnan(line)
    backup = has & (np.minimum(df.qdb_h.values, df.qdb_a.values) < BACKUP_DB)
    coin = has & (np.abs(p - 0.5) < CF_P) & (np.abs(np.nan_to_num(line)) >= CF_SPREAD)
    why = np.where(backup, 'backup QB', np.where(coin, 'coin flip', ''))
    return np.where(why != '', line, pred), why
