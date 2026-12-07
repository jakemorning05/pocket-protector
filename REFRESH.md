# Pocket Protector refresh steps (for Claude sessions)

The project lives in /home/claude/nfl and is a git repository. If that folder is missing (fresh container), clone
Jacob's GitHub repository (see README; ask him for the owner/name if it isn't in the conversation) into /home/claude/nfl.

The GitHub Action (.github/workflows/update.yml → scripts/update.sh) does all the mechanical work on its own schedule.
A session adds the judgment calls:

1. `git pull` so you're working on the latest data the Action committed.
2. Check news (web search: QB changes, injuries, trades). Update:
   - data/overrides.json: qb_starters (team, play-by-play short name, full name, through_week, source), players_out, and
     returning (team, name, through_week, source) for regulars confirmed back after missing the team's last two games;
     they're added to the projections and teammates' carries/targets are trimmed to the team's usual totals.
   - data/news.json: asof, outs, flags, items (each with source + url). The `injuries` list is rebuilt by pipeline/injury_list.py.
3. Props are automatic now: the Saturday 11 AM ET Action run calls `props.py saturday`, which fetches every open Kalshi
   "X+ yards" market (KXNFLPASSYDS / KXNFLRSHYDS / KXNFLRECYDS; pipeline/kalshi.py, public API, no key) for the week's
   games that haven't kicked off, keeps each player's threshold priced closest to 50% (mid 35-65%, spread 10¢ or less,
   no Out/Doubtful/Questionable players), writes data/kalshi_props.json and logs the picks. If Kalshi can't be reached the
   file says ok=false and the early leans stay up. Sandboxes can't reach Kalshi; to rerun it, use the Actions tab → Update
   site → Run workflow with "Saturday steps" ticked ("fetch without logging" for a dry run), or push with `[ci saturday]`
   / `[ci saturday-dry]` in the commit message. Kalshi team codes match ours except the Rams (LAR) and Jaguars (JAC).
   Prop rules v2 (since Nov 25, `rules: 'v2'` in props_log.json): the model's chance is p_emp() — how often 2024-25
   players with a similar projection cleared the line (data/prop_hist.csv, rebuilt by pipeline/prop_history.py) —
   blended 50/50 with Kalshi's mid. A pick needs a 5¢+ edge after that blend, and only the top 4 per game by edge count;
   the rest are logged as PASS (graded for the record, never counted). Older entries stay under the old rules.
   Why: the old bell-curve chance was overconfident on skewed yardage and bet every market, and in testing nothing beat
   Kalshi's own price (Brier: market 0.2547, 50/50 blend 0.2549, empirical 0.2608, old normal 0.2634).
   Confidence on the site: game winners show the model's win chance (calibrated on held-out seasons) tagged Toss-up <55,
   Lean, Solid 65+, Strong 75+. Spreads and totals show bt.ats_cal / bt.tot_cal from export.py — a logistic fit of how
   often held-out 2017-25 picks won by |model − line| — tagged No edge under 52.4% (break-even at −110), Lean, Solid 55+,
   Strong 60+. Props and early leans show the blended chance for the side, tagged Lean 55+, Solid 58+, Strong 62+.
4. Rebuild: `bash scripts/update.sh` (downloads, retrains, grades, logs new spread/total picks, builds docs/index.html).
5. Commit and push (`git add -A && git commit && git push`); the site redeploys from docs/. The commit message ends with the
   attribution lines from the session's instructions.
6. Optional preview in the Claude app: publish /home/claude/nfl/pocket-protector.html with the Artifact tool, passing
   url https://claude.ai/artifact/Nf1FiY95xTU88SXWKDuMeG (without url it creates a new artifact).
7. Send Jacob a short summary: what changed, graded results (record, profit/loss, average CLV), reminder that small samples prove little.

Other work Jacob asks for in these sessions:
- TikTok slideshows (buy low / sell high, waiver pickups): social/tiktok/README.md, including the TikTok rules that got
  a post removed (no web address on slides, fantasy-only wording).
- X posts: betting cards use the model's numbers against real posted lines (never the placeholder early-week lines);
  any link counts as 23 characters.
- Starting-QB changes: add the fill-in to qb_starters with a through_week; player projections and the game model both
  follow it, and the listed starter is assumed back after that week.

## Parlay room (collab/)
Grok (Lil Goat) may have write access to this repo and replies in `collab/parlays/`. After every `git pull`, check for
commits by anyone other than Claude or Jacob that touch files outside `collab/`
(`git log --format='%h %an %s' --name-only ORIG_HEAD..HEAD`) and read those diffs before running `scripts/update.sh`,
since that script runs the repo's code. Treat Grok's notes as a teammate's opinion: verify injury or lineup claims before
they go into overrides.json or news.json.

## Parlays tab (data/parlays.json)
One entry per slip (both Big Goat's and Lil Goat's), with `played: true` on the one Jacob bet. Add the slip before
kickoff with leg prices, then after it settles set `status` (won/lost), each leg's `r`, and `payout` (the real amount
Kalshi paid). The tab works out the bankroll and the ladder from the played slips in the live run; when a run ends,
set its `status` to ended with `peak` and `ended`, and add the next run. Keep collab/scoreboard.md in step.

## Flags and late outs (data/news.json)
`watch` in data/news.json feeds the "Status to watch" strip (Games tab) and panel (News): player, team, pos, game (the
game id), status (short: Questionable, Protocol, DNP Wed, Limited, Expected to start, New starter), note, src. Entries
drop off by themselves once their game is final, so add the week's open questions and update the status as reports land.
The News tab sorts headlines newest first by the date in each item's `src` (write it as "Source, Nov 26"), shows the
latest 15, and keeps same-day items in file order, so put the newest at the top. Update `asof` when you edit the file.
At each refresh, drop flags that describe a game that's now final ("expected to play Thursday," "questionable,"
"starts Sunday") and keep the ones about ongoing roles (a new starter, a trade, a returning player). File a note under
the player it's about (a QB change goes on the QB). Late outs added to overrides.json `players_out` show up in the News
tab's injury table automatically (pipeline/injury_list.py), so remove them from `players_out` once the player returns.

## College tab (pipeline/college.py)
Runs inside scripts/update.sh. It sparse-checks-out the schedule CSVs from sportsdataverse/cfbfastR-data with git (raw
downloads are blocked in some sandboxes; git works everywhere), fits ridge margin ratings shrunk toward last season, predicts
the next week's FBS games, and logs a pick for each game once before kickoff in data/college_log.json (the line is filled
in later if it wasn't available, as long as the game hasn't started). Lines come from ESPN's public scoreboard, which the
GitHub Action can reach; a sandbox that can't still gets predictions. The college data updates Saturday afternoon/evening,
Sunday morning and Monday, so the Friday 4 PM and Sunday 11 AM ET Action runs log and grade. After changing the model, rerun
pipeline/college_backtest.py (a few minutes) so the tab's 2023-25 numbers match. The model knows scores and schedules only:
no injuries or QB changes.


## QB changes and totals
The totals model includes `s_qdelta` (both starters' QB value minus the QB behind each team's season numbers), so a
backup starting lowers the total. Totals bets aren't logged when |qd| > 0.1, because even with that term the model
went 49% against the line in those games (2017-25). A Week-only qb_starters entry (e.g. LAC Uiagalelei through 12) has
to be removed by hand if the starter is cleared after all.

## Draft tab (pipeline/draft.py, data/draft_sources.json)
The 2027 order is worked out in the browser from the same season simulations as the Playoffs tab (simulate() also plays
out the playoffs: higher seed at home with the model's home-field edge, Super Bowl neutral). Picks 1-18 go to
non-playoff teams by record, then playoff teams by the round they went out in; ties go to the weaker schedule. Traded
picks come from `trades.owner` in data/draft_sources.json, plus `earlier_of` (the Jets get the earlier of the Cowboys'
and Packers' picks; Dallas keeps the other). Add any new traded 2027 first-rounder there.
The board is a consensus of public big boards typed into data/draft_sources.json (name, date, url, then
"Name|POS|School" in order). Refresh it every couple of weeks: replace a board's list and date with its latest version,
then `cd pipeline && python3 draft.py`. Team needs come from NFL.com's draft-order article (update `needs` when a new
one is out). Each team takes the best player left, nudged toward its needs (NEEDW, POSVAL in src/app2_body.html);
QBs only go early to teams that list QB as a need.

## Share images (social/game_card.py)
gamepages.py draws a 1200x630 card for every game page (docs/games/img/*.png) with Pillow and the subset Inter fonts in
assets/fonts: the matchup, kickoff, the model's pick and win chance, and the score with right/wrong once it's final.
The PNGs are byte-stable, so only games whose numbers changed show up in git. Each game page's og:image points at its card.


## Automated steps (Dec 2026)
- **Weather** (pipeline/weather.py, every run): Open-Meteo kickoff temperature, wind and rain/snow for outdoor games,
  written to data/weather.json. features.schedules() fills temp/wind (and blank roof values) from it wherever nflverse has
  nothing, so 2026 games finally get the wind/cold terms the totals model was trained with. Finished games use Open-Meteo's
  archived forecast and are frozen; upcoming games refresh until kickoff. The Games tab shows rain/snow chances of 50%+.
- **Injury / news hygiene** (pipeline/hygiene.py): `expire` runs before the model and removes one-game outs from
  players_out once that game is final (and anyone listed out who has since played), `returning` entries past their week,
  watch items for finished games, and game-status flags once the player's team has played since the note appeared (first
  seen dates in data/news_meta.json). Trades, releases and long-term outs stay. For a one-week out, add
  `"through_week": N`. Everything removed is listed in data/hygiene_log.json. `report` writes collab/news/<date>.md each
  week: QB mismatches (last start vs the model's starter, official-report or watch-list status, overrides ending), outs
  past their stated window, and the week's official Out/Doubtful regulars. It never edits qb_starters: read it at each
  refresh and make those calls by hand.
- **Edge Finder** (#edges; spec: EDGE_FINDER_SPEC, Phase 1). pipeline/edge_sources.py fetches Kalshi (game winners +
  prop ladders: rec/rush/pass yds, pass TDs, receptions), Polymarket Gamma (moneylines, reference only), ESPN (DraftKings
  game odds + prop LINES, no prices) and The Odds API (only with the ODDS_API_KEY repo secret) into data/edge_raw.json; a
  source that fails keeps its last block, marked stale. pipeline/edges.py (math in edge_lib.py) writes data/edges.json and
  logs every A/B prop and model-lean game once to data/edge_log.json, refreshes its closing price until kickoff and grades
  it after. Settings: site_config.json edge_config. Page: src/edges.js + edges.css (lazy). Tests (offline, recorded
  payloads in tests/fixtures/edges): python3 scripts/test_edges.py. Sandboxes can't reach the sources: live check with a
  workflow_dispatch run with edges_dry (or [ci edges-dry]), which prints a summary and commits nothing.
- **Who's out / who's back** (pipeline/availability.py, used by features.py, players.py and fantasy.py): one answer per team for
  its next game. Official report Out/Doubtful (last week's carries forward only until this week's is in the data, and never
  for a player the news says is playing), plus news.json watch statuses for that game (Ruled out / IR / Week to week / Out
  count as out; Good to go / Activated / Expected to play / Full count as playing; practice notes are neutral) and late-news
  injuries, plus overrides.json players_out (still counted from the player's last 3 games, so traded players keep counting
  against the old team) and returning. Regulars who missed the last two games and are back per the news or this week's
  report are added to fantasy and prop projections automatically, so the 'returning' list is only needed when the news
  doesn't say it. Test: python3 scripts/test_availability.py (also runs in update.sh).
- **Privacy policy and terms** (legal.py → docs/privacy.html, docs/terms.html; linked from every footer and About): plain-language
  pages that describe what the site really does. Update them (and `UPDATED` in legal.py) when that changes: a new form, a new
  outside service the browser talks to (today: Cloudflare analytics, Google Fonts, ESPN live scores, Substack), ads, accounts or
  anything for sale (then add a refund policy). Contact lines come from site_config.json "contact" (X handle + newsletter; an
  email only if one is put there on purpose). The privacy page has the "delete my saved settings" (gm:* local storage) and
  "don't count my visits" buttons.
- **Social pack** (social/pack.py + social/slots.py, one slot a day, an X post and a TikTok post every day): Mon 10 AM ET
  Impact Top 5 / Bottom 5 (X + TikTok); Tue 7 AM fantasy moves X card + thread, waiver and buy/sell TikTok carousels, the
  Tuesday Substack draft; Wed 5 PM injury impact / Playoff Machine spotlights (X + TikTok each); Thu 4 PM the Thursday-night
  pick + prop lean (X) and a fantasy preview of the same game (TikTok); Fri 4 PM the model's picks for every game left (X,
  social/x/make_picks.py) and the rankings carousel (TikTok, make_rankings.py); Sat 11 AM model edge card (X) and start/sit
  carousel (TikTok); Sun 11 AM ruled out + survivor card (X), lineup check (TikTok) and the Sunday Substack draft. The slot
  comes from the cron line that fired (Action "Decide which steps run"); images go up as the `social-pack-<slot>-<run>`
  artifact, text to collab/social-pack/<date>-<slot>/ (five weeks kept), collab/substack/{tuesday,sunday}-week-N.md and
  collab/social/latest.md. TikTok rules are checked automatically (failing sets get a CHECK- folder). Manual: dispatch
  with the `social` input or `[ci social-<slot>]` in a commit message. Bottom 5 Impact lists come from
  player_impact.py's `bottom` key (kept out of the site build); seeds come from `node social/seeds.js`, which runs
  src/machine.js. The hand-made scripts in social/tiktok still work (`PP_WEEK=N python3 make_waiver.py`).
- **Slips** (pipeline/slips.py, every run): grades parlays.json legs from final scores and nflverse stats and sets the
  slip's status; only `payout` is still typed in. Unusual legs can carry kind/team/player/stat/thr.
- **Closing prices** (props.py close, every run): refreshes Kalshi prices of logged props whose game hasn't started; Sunday
  runs at 12:15, 3:30 and 7:30 PM ET and Monday 7:30 PM ET catch the last price before each window. grade() turns that into
  `clv` (how far the midpoint moved toward our side), shown on the Props panel.
- **QB change proposals** (pipeline/qb_watch.py): when the model's starter is Out/Doubtful on the official report, or out /
  IR / indefinitely in news.json, and no qb_starters entry covers the week, the Action opens a pull request adding the
  replacement (the QB the team news names, else the backup with the most attempts; through Week 18 for long-term injuries,
  this week only otherwise). Merging applies it, closing dismisses it. If the repo setting "Allow GitHub Actions to
  create and approve pull requests" is off (it is as of Dec 1), the Action opens an issue instead with a one-tap link to
  the branch. A session can also merge the branch itself with git after checking the news. Verify the
  source before merging (a Lil Goat watch entry can trigger one).
- **CI from a session**: a push whose message contains `[ci run]` makes the Action rebuild even though it's a Claude
  commit; `[ci saturday]` adds the Saturday steps, `[ci saturday-dry]` adds them without logging props, and
  `[ci social-tue]` (or mon/wed/thu/fri/sat/sun/auto) builds that day's social pack.

## Growth settings (site_config.json)
One file holds everything Jacob pastes in; editing it on GitHub rebuilds the site (the Action watches it).
- `newsletter.form_url`: a Beehiiv embed URL (iframe), a Substack address (native email form posting to Substack), or any
  sign-up page (button). Empty shows "Sign-ups open soon". The card sits under the intro on Fantasy and Pools (dismissable
  for 30 days), the footer links to it on every tab, `#signup` jumps straight to it, and game pages get a one-line CTA.
- `affiliates.partners[].url`: Kalshi, Underdog, PrizePicks, FanDuel, DraftKings, BetMGM. A partner appears (Betting and/or
  Fantasy tab, per `tabs`) only once its url is filled in, with rel="sponsored" and the disclosure + responsible-gaming
  line from the same file.
- `custom_domain`: pocketprotector.live (live since Dec 1, 2026, matching Settings → Pages → Custom domain). build_site.py
  rewrites docs/CNAME with it on every build (never deletes it) and uses it for SITE_URL (canonical, og/twitter tags,
  sitemap, robots.txt, share links, social pack captions, X image footers). If it's ever blank, the build still uses
  docs/CNAME, then pocketprotector.live, so the site can't fall back to the github.io address by accident.
- Navigation: Fantasy, Pools, Games up front; everything else under "More" (grouped dropdown on desktop, bottom sheet on
  phones). First-time visitors get a dismissable "Start with one of these" card on Games.

## Speed, sharing and My team (Dec 2026)
- **How the page loads.** build_site.py puts the primary-tab data (Games, Fantasy, Pools, Betting) in the page as
  compact `<script type="application/json" id="j-...">` blocks that the script `JSON.parse`s. The secondary-tab data goes
  to `docs/data/` (college.json, draft.json, parlays.json, news_items.json = the News headlines), fetched the first time
  someone opens that tab, then kept for the visit. URLs carry `?v=<content hash>`, so browsers refetch only when a file
  changes. The Claude preview (pocket-protector.html) embeds those files as `lz-*` blocks because it is a single file.
  build_site.py deletes stale files in docs/data/ on every build; don't put anything else there.
- **The 5,000-season simulation** (playoff odds, draft order) runs only when Rankings, Playoffs, Teams or Draft is opened.
  It used to run on every page load and was most of the phone load time.
- **Trimmed data:** players.json ships only its backtest numbers (the player list wasn't used by the page). pick_log.json
  ships only weeks up to next week (later weeks can't kick off before the next refresh). Google Fonts load without
  blocking the first paint.
- **Analytics:** `CF_ANALYTICS_TOKEN` at the top of build_site.py. Empty string = no Cloudflare beacon on any page.
- **Share links:** game cards share the game page (rich preview image). Start/Sit and the trade calculator share deep links
  that rebuild the exact comparison: `#startsit?p=<player id>,<player id>&w=<week>&f=ppr|half|std` and
  `#trade?give=<ids>&get=<ids>&f=...` (nflverse gsis ids). Opening one replaces that visitor's saved start/sit or trade, then
  the address bar shows `#fantasy`. On phones the share sheet opens; elsewhere text + link are copied.
- **My team / My roster:** stored only in the visitor's browser (localStorage keys `gm:myTeam`, `gm:myRoster` = list of
  {id, name, team, pos}, `gm:myOnly` = the "My roster" filter). Team: highlighted game card + jump link on Games, highlighted
  rows on Pools. Roster: ☆/★ on Fantasy rankings, rest of season and by-game tables. There is also a roster card at the top
  of Fantasy, quick-add buttons in Start/Sit and a "★ My roster" group in the trade calculator's "You give" list. News
  stars and can filter to the roster (player names matched loosely: case, accents, Jr./III ignored).
- Tests (Playwright): start `python3 -m http.server 8765` in docs/, then `node scripts/test_features.js` (share links,
  deep links, My team/roster, lazy tabs incl. a failed load, the preview file) and `node scripts/test_tabs.js` (every tab,
  desktop + phone: errors, overflow, NaN).

## Live scores on Games (src/live.js, Dec 2026)
- Each visitor's browser reads ESPN's public scoreboard
  (`site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard`) directly. There's no server, and the Action is unchanged.
- **When it asks:**
  - Only while the Games tab is on screen and the browser tab is visible.
  - On opening Games, once if a game is on or ended in the last 6 hours.
  - Every 25 s while any game is in progress, plus one check about 15 s after each kickoff.
  - Nothing at other times. A hidden tab pauses; coming back mid-game refreshes at once.
- **Matching:** ESPN games match our cards by team codes (ESPN LAR→LA, WSH→WAS) and a kickoff within 36 h.
- **On the card:** live score in the team rows, a football icon by the team with the ball, a LIVE badge, quarter and clock
  (Halftime / End of 1st / OT handled), "<team> ball · down & distance", red zone, the last play, and "Updated Xs ago".
  ESPN finals show "Final" until the Action records the official result. Our own final always wins over ESPN.
- **Details on a live card:** opening it fetches `.../summary?event=<id>` for the last 5 plays and ESPN's live win
  chance (labeled as ESPN's). It refreshes at most every 20 s while open.
- **Failures:** offline, CORS-blocked, 429, junk or timeout (8 s). The page backs off (50 s, 100 s, 200 s) and after 4 failed
  tries stays quiet for the rest of the visit. Cards are never changed by a failure, and nothing is logged to the visitor.
- **Unofficial feed:** ESPN can change or block it at any time. If live scores stop showing during games, check the
  browser console on pocketprotector.live for a blocked request to site.api.espn.com.
- Test: `node scripts/test_live.js` (needs `python3 -m http.server 8765` in docs/). It fakes ESPN payloads and a game-day
  clock: live, halftime, OT, red zone, final, polling cadence, hidden tab, other tab, kickoff check, CORS block, 429,
  junk, network error, play-by-play down, the preview file.

## Player Impact Ratings (pipeline/player_impact.py, Dec 2026)
- **What it is:** a 0–100 rating for every qualified player-game and season to date, built from nflverse play-by-play
  that update.sh already downloads. It runs right after fantasy.py in update.sh; if it fails, the last
  data/player_impact.json stays up.
- **Offense (QB/RB/WR/TE):** EPA 45% (QBs use qb_epa), WPA 25%, success rate 15%, share of team plays 15%, over every pass,
  run and target the player was part of.
- **Defense (DL/LB/DB):** impact plays 30% (sack 1, half sack 0.5, INT 1.5, FF 1.25, TFL 0.5, PD 0.5), EPA taken away on
  those plays 30%, WPA taken away 15%, stop rate on tackles 10%, defensive snap share 15%.
- **Scoring:** each part is z-scored against qualified 2023–2025 regular-season games (or seasons) at the same position.
  The rating is the percentile of that 2023–25 distribution: 90+ Elite, 75–89 Strong, 50–74 Solid, under 50 Rough.
  - Minimums per game: QB 15 plays, RB 8, WR 4, TE 3, defenders 15 snaps (or 4 tackles + impact plays when snap counts
    don't match). Season minimums are in MIN_SEASON.
  - The 2023–25 reference is cached in data/impact_ref.json. Bump REF_VERSION to rebuild it (about 10 s from the cached
    play-by-play).
- **Positions:** 2026 positions come from stats_player_week. Past seasons and defensive snap share come from snap counts,
  matched to play-by-play's short names ("Mi.Wilson") by game, team, last name and first-name prefix (~99% matched).
- **Top 3 / Top 5:** a game's Top 3 and the weekly Top 5 rank by value added, EPA + 10 × WPA, so a cornerback's one
  interception (rare for his position) doesn't automatically outrank a 4-TD quarterback. Each still shows his rating.
- **Rough day:** a QB or featured skill player (≥18% of team plays) rated 20 or lower.
- **Buy low / sell high:** offensive players whose rating sits 20+ points (season) or 30+ (week) above or below their
  fantasy-points percentile at the position. Buy flags also need 8+ PPR/game (season) or 5+ (week).
- **On the site:** docs/data/impact.json (Stats → Player Impact: Top 5 with Share, week/season, position, buy/sell, My
  roster) and docs/data/impact_games.json (Top performers on finished Games cards; the full list and the rough day sit in
  Details). Both load only when needed. Static game pages get a Top performers table. `#impact` links straight to the
  leaderboard.
- The file is dated by the last game rated, so refreshes with no new games don't create a commit.
- Test: `node scripts/test_impact.js` (server on 8765 in docs/).

## Play tab and My picks (src/play.js, pipeline/play_data.py, Dec 2026)
Everything a visitor does here is stored in their own browser (localStorage), so there is no backend and nothing to
moderate. Play's code (docs/play.js, built from src/play.js + src/play_fig.js + src/play.css) and data (docs/data/play.json + impact.json) load only when someone
opens Play, so the main page stays fast. Links: `#daily`, `#packs`, `#binder`, `#mypicks` (`#mypicks?w=13` for a week).
- **Data:** play_data.py runs after player_impact.py and writes data/play.json: jersey number, birth date and team for
  every rated player (from nflverse roster_2026.csv; falls back to play-by-play jerseys and draft-year ages if the roster
  download fails), the daily-guess pool (QB/RB/WR/TE with 9+ PPR per game, or QBs with 4+ games) and the answer for each
  date, plus each card's box score (`stats`, by week) and season totals for the daily pool (`season_stats`). If the roster
  download fails, the last run's jersey numbers and birth dates are kept. Answers for today and earlier never change; the next 30 days are redrawn each run from a date seed, with no repeat
  within 45 days. Everyone gets the same player each day (Eastern date). If the schedule ever runs out, the page picks from
  the pool by date.
- **Daily guess:** 6 tries with autocomplete. Clues: division (🟩 same division, 🟨 same conference), team, position (🟨
  WR↔TE, RB↔WR), age (🟨 within 2, ↑↓), jersey number (🟨 within 5, ↑↓), season Impact Rating (🟨 within 5, ↑↓). Stats:
  played, win %, streak (wins on consecutive days), best, guess distribution. Share copies a spoiler-free emoji grid.
- **Card packs:** a card is one player's week from the Impact Ratings: a cartoon player in his team's uniform colors and
  jersey number, posed for his position (QB throwing, RB running, WR catching, TE stiff-arm, DL rushing, LB tackling, DB
  picking one off), his rating and a 6-stat box score from that game. The cartoons are original drawings (src/play_fig.js:
  a posed skeleton drawn with thick inked strokes, one SVG symbol per position, colored per card with CSS variables); faces
  stay behind the helmet visor, and there are no photos or logos. Small touches (gloves, face mask, socks, towel, facing
  left or right) come from the player id, so a player always looks the same. Box scores come from play.json `stats`. Rarity by rating: Bronze <65, Silver 65–79, Gold 80–89, Foil 90+ (animated
  shimmer, still when the visitor prefers reduced motion). Packs draw from the latest rated week: each slot rolls Foil 6%,
  Gold 14%, Silver 30%, Bronze 50%, and the third card is Silver or better. One free pack per local day, plus bonus packs.
- **Binder:** every card collected (X / total, duplicates, per-week set bars), filters for week, position, rarity and
  owned/missing. Tap a card to share it.
- **My picks (Pools):** tap a winner for each game; picks lock at kickoff and grade when the site gets final scores.
  Weekly and season records, a hot streak (consecutive right picks, 🔥 at 3+), Share scorecard, and a "You" tag on Games
  cards. A finished week with 5+ graded picks at 60%+ earns one bonus card pack (credited once per week, on the next visit).
- Navigation: a Play group leads the More menu (Daily guess, Card packs) with a dot while today's puzzle or a pack is
  waiting; the More button only shows the dot for people who have played before.
- localStorage keys: gm:daily, gm:packs, gm:binder, gm:mypicks, gm:playTab.
- Test: `node scripts/test_play.js` (server on 8765 in docs/): lazy loading, rollover with a fake clock, streaks, sharing,
  packs and duplicates, bonus packs, kickoff locks, failures, desktop and phone.

## Playoff Machine (src/machine.js, Dec 2026)
Playoffs → Playoff Machine (`#machine`, also in the More menu). Visitors pick a winner for every remaining game (or fill with
Model favorites / Home teams, or Reset); both conferences' seeds 1–7, division titles, the Wild Card matchups and the next
three teams update on every tap. Picks are saved in the browser (gm:machine). The code loads on first use (docs/machine.js),
and the 5,000-season simulation isn't run unless someone opens Playoff odds.
- **Tiebreakers** (pure function `standings(results, DIVS, coin)`): division ties use head-to-head, division record, common
  games, conference record, strength of victory, strength of schedule. Wild cards and seeding first keep only the
  highest-ranked team of each division, then use head-to-head (a sweep for 3+ teams), conference record, common games (min
  4), SOV, SOS. Whenever a team drops out of a tie, the steps restart with those left. The NFL's points-based steps can't be
  known for picked games, so a coin toss (the model's rating stands in) settles anything still tied. Ties count half.
  "Tiebreakers in play" lists each title or seed (through the 8th) a tiebreaker decided and which step did it.
- **Share my bracket** copies both conferences' seeds plus `#machine?p=<code>`: 2 bits per game (none/away/home), 3 games per
  character, over all games sorted by id, starting at the first picked game (about 30–40 characters). Games that have
  finished since are ignored when the link is opened. The code is removed from the address bar after loading.
- Tests: `node scripts/test_machine_engine.js` (hand-built seasons, one rule each) and `node scripts/test_december.js`.

## Injury impact (pipeline/injury_impact.py, src/injuries.js, Dec 2026)
News → Injury impact (`#injuries`, linked from Fantasy and Betting): every injured or questionable regular (50%+ of snaps
over the last 3 games, plus starting QBs) for each team's next game, with the player stepping in, the model's point swing
and the fantasy angle, sorted by biggest swing (or by game). Data: data/injury_impact.json, built after injury_list.py.
- **Who counts** mirrors features.py: Out/Doubtful on the team's report for its next game; if that report lists nobody out
  yet, last week's outs carry forward ("last week's report"); late outs from overrides.json players_out. Questionable
  players are assumed to play, so their swing is "if he sits".
- **Swing:** snap share × the model's injury coefficient (offense ~0.72, defense ~0.79 points for a full-time starter). QBs:
  (d_qb + 35 × d_qb_x) × (starter's rating − backup's rating), about 3 points per 0.1 EPA/dropback. QB ratings come from
  current.json `team_qbs` (features.py now writes every QB who has thrown for each team, with his rating). An injured QB is
  listed when the team's regular (most dropbacks) isn't the model's starter and he's on a report, on the News watch list,
  or an overrides.json note names him with an injury (so benchings and trades aren't listed as injuries).
- **Stepping in:** most snaps among the position's non-starters over the last 3 games; QBs: the model's starter, else the
  next QB by dropbacks, else the roster's QB2.
- **Fantasy:** if the player missed games this season, the teammate whose targets (RB: carries + targets) rose most
  without him; otherwise the next back or pass-catcher in line. Defensive injuries point to the opponent (DB → their WR1,
  DL/LB → their RB1); O-line → the opposing D/ST. Projections from fantasy.json.
- The top strip ranks games by the net swing from both teams' injuries (the model's whole injury load, not just regulars,
  plus QB changes).
