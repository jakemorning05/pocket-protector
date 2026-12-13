#!/usr/bin/env bash
# Pocket Protector update: download fresh nflverse data, rebuild the model outputs and the site.
# Used by .github/workflows/update.yml; also runs locally (needs Python with requirements.txt and curl).
set -euo pipefail
cd "$(dirname "$0")/.."

SEASON=2026
FIRST=2016
REL=https://github.com/nflverse/nflverse-data/releases/download
mkdir -p data

get() {  # get <release path> <file name>
  curl -fsSL --retry 3 --retry-delay 5 -o "data/$2.tmp" "$REL/$1" && mv "data/$2.tmp" "data/$2"
}
echo "Downloading data"
get schedules/games.csv games.csv
for y in $(seq $FIRST $SEASON); do
  # past seasons never change: download them once (the workflow caches them between runs)
  for f in "pbp/play_by_play_$y.csv.gz:play_by_play_$y.csv.gz" "injuries/injuries_$y.csv:injuries_$y.csv" "snap_counts/snap_counts_$y.csv:snap_counts_$y.csv"; do
    src="${f%%:*}"; dst="${f##*:}"
    if [ "$y" -lt "$SEASON" ] && [ -s "data/$dst" ]; then continue; fi
    get "$src" "$dst"
  done
done
get "stats_player/stats_player_week_$SEASON.csv" "stats_player_week_$SEASON.csv"
get draft_picks/draft_picks.csv draft_picks.csv   # rates quarterbacks with little NFL history by draft slot
get "rosters/roster_$SEASON.csv" "roster_$SEASON.csv" || echo "roster download failed; Play tab keeps the last player details"   # jersey numbers + birth dates (Play tab)
"${PYTHON:-python3}" pipeline/manual_results.py   # final scores nflverse hasn't posted yet (overrides.json)
"${PYTHON:-python3}" pipeline/weather.py          # Open-Meteo kickoff forecasts for outdoor games -> data/weather.json

# Saturday steps (log Kalshi props; the Action also builds the social pack). PP_SATURDAY=1/0 forces them on/off;
# by default they run when it's Saturday in New York. PP_PROPS_DRY=1 fetches prices without logging picks.
SAT="${PP_SATURDAY:-auto}"
if [ "$SAT" = auto ]; then if [ "$(TZ=America/New_York date +%u)" = 6 ]; then SAT=1; else SAT=0; fi; fi

echo "Rebuilding model outputs"
"${PYTHON:-python3}" scripts/test_availability.py > /tmp/availability_test.log 2>&1 || { echo "WARNING: availability test failed"; cat /tmp/availability_test.log; }
"${PYTHON:-python3}" scripts/test_edges.py > /tmp/edges_test.log 2>&1 || { echo "WARNING: Edge Finder tests failed"; tail -25 /tmp/edges_test.log; }
"${PYTHON:-python3}" scripts/test_qb_watch.py > /tmp/qb_watch_test.log 2>&1 || { echo "WARNING: QB watch tests failed"; tail -25 /tmp/qb_watch_test.log; }
node scripts/test_recap.js > /tmp/recap_test.log 2>&1 || { echo "WARNING: League Recap tests failed"; tail -25 /tmp/recap_test.log; }
node scripts/test_contest.js > /tmp/contest_test.log 2>&1 || { echo "WARNING: Beat the Model tests failed"; tail -25 /tmp/contest_test.log; }
rm -f data/inj_cache.pkl   # injury reports may have changed
PY="${PYTHON:-python3}"
cd pipeline
"$PY" hygiene.py expire   # drop one-game outs, finished watch items and stale status flags before the model reads them
"$PY" teamgames.py
"$PY" features.py
"$PY" export.py
"$PY" drift.py            # how much less certain later weeks are
"$PY" export.py           # again, so future-week odds use the fresh number
"$PY" picks.py            # lock picks: refresh games not yet kicked off, grade finished ones
"$PY" players.py
"$PY" fantasy.py
"$PY" sleeper_players.py || echo "Sleeper player list failed; keeping the last one"   # League Recap page (once a day at most)
"$PY" player_impact.py || echo "impact ratings failed; keeping the last player_impact.json"   # Player Impact Ratings (0-100) from play-by-play
"$PY" play_data.py || echo "play data failed; keeping the last play.json"   # cards + daily game (bio, pool, daily answers)
"$PY" injury_list.py
"$PY" injury_impact.py || echo "injury impact failed; keeping the last injury_impact.json"   # News > Injury impact (after fantasy, news and current.json)
if [ "$SAT" = 1 ]; then
  # Kalshi prices for Sunday/Monday games, logged after Friday's injury designations; on any failure the early leans stay up
  "$PY" props.py saturday $([ "${PP_PROPS_DRY:-0}" = 1 ] && echo --dry) || echo "Kalshi props step failed; keeping the early leans"
fi
"$PY" props.py close      # refresh Kalshi prices of logged props before kickoff (the last one is the closing price)
"$PY" early_props.py      # early player leans for games without logged props
"$PY" college.py || echo "college update failed; keeping the last college.json"   # College tab (ratings, picks, log)
"$PY" draft.py || echo "draft board failed; keeping the last draft.json"   # Draft tab (consensus board from data/draft_sources.json)
"$PY" betting.py grade
"$PY" props.py grade
"$PY" slips.py            # grade the 2x slips in parlays.json from final scores and player stats
"$PY" betting.py log "$(TZ=America/New_York date '+%b %-d, %-I:%M %p ET')"
# Edge Finder: prices from Kalshi, Polymarket and ESPN (plus The Odds API when the ODDS_API_KEY secret is set) -> data/edge_raw.json,
# then data/edges.json + data/edge_log.json. A failure keeps the previous files; PP_EDGES_DRY=1 computes without writing edges.json.
"$PY" edge_sources.py || echo "edge sources failed; keeping previous data/edge_raw.json"
"$PY" edges.py || echo "edges failed; keeping previous data/edges.json"
cd ..
"$PY" build_site.py
"$PY" collab/make_briefing.py   # parlay-room snapshot for Grok (collab/briefing.md)
"$PY" pipeline/qb_watch.py         # likely starting-QB changes -> data/qb_proposals.json (the Action opens a PR for each)
"$PY" pipeline/hygiene.py report   # weekly injury / QB review note: collab/news/<date>.md
echo "Done"
