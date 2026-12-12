"""Sleeper's NFL player list, slimmed for the League Recap page -> data/sleeper_players.json.

Sleeper asks apps to download /players/nfl (about 5 MB) at most once a day, so this skips the download when the
saved copy is less than 20 hours old. On any failure the last saved copy stays, and the recap page still works
(it falls back to Sleeper's own list in the visitor's browser).

Saved shape: {"updated": "...", "p": {sleeper_id: [name, position, team, gsis_id]}}
Only fantasy positions are kept (QB, RB, WR, TE, K, DEF and the IDP spots), which keeps the file small.
Sleeper's API is free for non-commercial use: https://docs.sleeper.com
"""
import os, sys, json, datetime, urllib.request

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, 'data', 'sleeper_players.json')
URL = 'https://api.sleeper.app/v1/players/nfl'
KEEP = {'QB', 'RB', 'WR', 'TE', 'K', 'DEF', 'DL', 'LB', 'DB'}


def slim(raw):
    p = {}
    for sid, r in raw.items():
        if not isinstance(r, dict):
            continue
        pos = r.get('position') or ''
        fp = r.get('fantasy_positions') or []
        if pos not in KEEP and not KEEP.intersection(fp):
            continue
        if pos == 'DEF':
            name = f"{r.get('first_name') or sid} {r.get('last_name') or ''}".strip() + ' D/ST'
        else:
            name = r.get('full_name') or f"{r.get('first_name') or ''} {r.get('last_name') or ''}".strip()
        if not name:
            continue
        # keep inactive players too: a league's old matchups can hold a player who has since retired
        pos = pos if pos in KEEP else next((x for x in fp if x in KEEP), pos)
        p[str(sid)] = [name, pos, r.get('team') or '', (r.get('gsis_id') or '').strip()]
    return p


def main():
    force = '--force' in sys.argv
    if not force and os.path.exists(OUT):
        # the file's own timestamp, not its modified time: a fresh git checkout makes every file look new
        try:
            when = datetime.datetime.fromisoformat(json.load(open(OUT, encoding='utf-8'))['updated'])
            if (datetime.datetime.now(datetime.timezone.utc) - when).total_seconds() < 20 * 3600:
                print('Sleeper player list is less than 20 hours old; keeping it')
                return
        except (ValueError, KeyError, TypeError):
            pass
    req = urllib.request.Request(URL, headers={'User-Agent': 'pocket-protector-site'})
    with urllib.request.urlopen(req, timeout=60) as f:
        raw = json.load(f)
    p = slim(raw)
    if len(p) < 1000:
        raise SystemExit(f'Sleeper returned only {len(p)} players; keeping the last list')
    tmp = OUT + '.tmp'
    json.dump({'updated': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'p': p},
              open(tmp, 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    os.replace(tmp, OUT)
    print(f'Sleeper player list: {len(p)} players')


if __name__ == '__main__':
    main()
