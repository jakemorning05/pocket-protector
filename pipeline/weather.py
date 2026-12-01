"""Game-time weather for outdoor games from Open-Meteo (free, no key): temperature, wind and precipitation at kickoff.

nflverse fills temp/wind only for some past games, and never for upcoming ones, so every 2026 game had wind 0 and no
temperature in the model. This writes data/weather.json, which features.schedules() uses wherever nflverse has nothing:
- upcoming outdoor games within 16 days: the latest forecast, refreshed every run
- finished outdoor games: Open-Meteo's archived forecast for kickoff, fetched once and then frozen ("final")
Domes and closed roofs are skipped. Values are at the kickoff hour (Eastern time, like the schedule), except precipitation,
which is summed (and its chance maxed) over the first three hours of the game. Network failures keep the last file.
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error
from zoneinfo import ZoneInfo
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from features import SITE, NEUTRAL, FIX, home_site

D = os.path.join(os.path.dirname(__file__), '..', 'data')
OUT = f'{D}/weather.json'
ET = ZoneInfo('America/New_York')
FORECAST = os.environ.get('OPEN_METEO_API', 'https://api.open-meteo.com/v1/forecast')
ARCHIVE = os.environ.get('OPEN_METEO_HIST_API', 'https://historical-forecast-api.open-meteo.com/v1/forecast')
UNITS = {'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph', 'precipitation_unit': 'inch', 'timezone': 'America/New_York'}
HOURLY_F = 'temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation,precipitation_probability,snowfall,weather_code'
HOURLY_H = 'temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation,snowfall,weather_code'
SEASON = 2026
DAYS_AHEAD = 15
SNOW_CODES = {71, 73, 75, 77, 85, 86}


def get(url, params, tries=4):
    full = url + '?' + urllib.parse.urlencode(params)
    wait = 2.0
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(full, headers={'User-Agent': 'pocket-protector/1.0'}), timeout=40) as r:
                return json.load(r)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in (429, 500, 502, 503, 504): raise
            if k == tries - 1: raise
            time.sleep(wait); wait *= 2


def roof_guess(g, past):
    """nflverse leaves roof blank for some upcoming games: use what that stadium usually reports."""
    if isinstance(g.roof, str): return g.roof
    seen = past[past.stadium == g.stadium].roof.dropna()
    if seen.empty: seen = past[past.home_team == g.home_team].roof.dropna()
    return seen.mode().iloc[0] if not seen.empty else 'outdoors'


def site_of(g):
    if g.location == 'Neutral' and g.stadium in NEUTRAL: return NEUTRAL[g.stadium]
    return home_site(FIX.get(g.home_team, g.home_team), int(g.season))


def at_kick(h, kick):
    """Values at the kickoff hour from an hourly Open-Meteo block (times are local Eastern, 'YYYY-MM-DDTHH:00')."""
    t = h['time']
    key = kick.strftime('%Y-%m-%dT%H:00')
    if key not in t: return None
    i = t.index(key)
    win = range(i, min(i + 3, len(t)))
    val = lambda k, j: (h.get(k) or [None] * len(t))[j]
    pr = [val('precipitation', j) for j in win if val('precipitation', j) is not None]
    pp = [val('precipitation_probability', j) for j in win if val('precipitation_probability', j) is not None]
    sn = [val('snowfall', j) for j in win if val('snowfall', j) is not None]
    temp, wind = val('temperature_2m', i), val('wind_speed_10m', i)
    if temp is None or wind is None: return None
    code = val('weather_code', i)
    return {'temp': round(temp), 'wind': round(wind, 1), 'gust': None if val('wind_gusts_10m', i) is None else round(val('wind_gusts_10m', i)),
            'precip': round(sum(pr), 2) if pr else None, 'pp': max(pp) if pp else None,
            'snow': bool((sn and sum(sn) > 0) or code in SNOW_CODES), 'code': code}


def main(now=None):
    now = now or datetime.datetime.now(ET)
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    cache = old.get('games', {})
    g = pd.read_csv(f'{D}/games.csv')
    past = g[g.season < SEASON]
    g = g[g.season == SEASON].copy()
    g['kick'] = pd.to_datetime(g.gameday + ' ' + g.gametime.fillna('13:00')).dt.tz_localize(ET)
    jobs = {}   # (lat, lon, archive?) -> list of games
    roofs = {}  # games nflverse left without a roof value, filled with the stadium's usual one (domes too)
    for r in g.itertuples():
        roof = roof_guess(r, past)
        if not isinstance(r.roof, str): roofs[r.game_id] = roof
        if roof not in ('outdoors', 'open'):
            if r.game_id in cache and not cache[r.game_id].get('final'): del cache[r.game_id]
            continue
        done = r.kick + datetime.timedelta(hours=4) < now
        if done and cache.get(r.game_id, {}).get('final'): continue
        if not done and r.kick > now + datetime.timedelta(days=DAYS_AHEAD): continue
        lat, lon, _ = site_of(r)
        jobs.setdefault((lat, lon, done), []).append((r, roof))
    errors, n = [], 0
    for (lat, lon, done), rows in jobs.items():
        days = sorted({r.kick.date() for r, _ in rows})
        params = dict(UNITS, latitude=lat, longitude=lon, hourly=HOURLY_H if done else HOURLY_F,
                      start_date=days[0].isoformat(), end_date=(days[-1] + datetime.timedelta(days=1)).isoformat())
        try:
            res = get(ARCHIVE if done else FORECAST, params)
        except Exception as e:
            errors.append(f'{lat},{lon}: {type(e).__name__} {str(e)[:120]}')
            continue
        h = res.get('hourly') or {}
        for r, roof in rows:
            v = at_kick(h, r.kick.to_pydatetime().replace(tzinfo=None, minute=0))
            if v is None: continue
            cache[r.game_id] = dict(v, roof=roof, src='archived forecast' if done else 'forecast', final=bool(done),
                                    fetched=now.strftime('%Y-%m-%d %H:%M'))
            n += 1
        time.sleep(0.3)
    out = {'asof': now.strftime('%a, %b %-d, %-I:%M %p ET'), 'source': 'Open-Meteo (open-meteo.com), CC BY 4.0',
           'errors': errors[:20], 'roofs': roofs, 'games': dict(sorted(cache.items()))}
    json.dump(out, open(OUT, 'w'), indent=1)
    print(f'weather: {n} games updated, {len(cache)} on file, {len(errors)} request errors')
    return out


if __name__ == '__main__':
    try:
        main()
    except Exception as e:   # weather is a nice-to-have: never stop the update over it
        print('weather step failed:', type(e).__name__, e)
