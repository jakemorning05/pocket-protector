# TikTok slideshows

1080×1920 PNG carousels in the site's style. Built from the site's own numbers, so rebuild the site first.

1. `node export_buy_sell.js` and/or `node export_waiver.js`: read the built page (docs/index.html) and write mkt.json / waiv.json here.
2. Edit the player lists and the 2–3 sentences in `make_slides.py` (buy low / sell high), `make_slides2.py` (a second set
   that reuses the same layout) or `make_waiver.py` (waivers; roster % comes from Yahoo's waiver articles). Every sentence
   should come from real stats; the scripts only render.
3. `python3 make_slides.py` (or the others; `make_startsit.py` does a weekly start/sit set from data/fantasy.json). PNGs land in png/, part2/ or waiver/ here (git-ignored).

TikTok rules learned the hard way (a slideshow was removed for "community guidelines"):
- No web address on the slides. Name and logo only, "link in bio". The bio link should go to the site's #fantasy tab.
- Keep the account fantasy-only: no betting lines, Kalshi, odds or "picks/locks/parlay" wording in slides or captions.
- Keep text out of the bottom ~320 px and the right ~140 px (TikTok's buttons and caption).

Automatic daily pack: `python3 social/pack.py --slot mon|tue|wed|thu|sat|sun` (run by the GitHub Action on the schedule
below) builds that day's TikTok sets, X cards and captions from the site's numbers, checks the rules above, and writes
social/pack/out (uploaded as the `social-pack-<slot>-<run>` artifact; the captions and drafts are also committed to
collab/social-pack/<date>-<slot>/ and collab/substack/). The day-by-day builders live in social/slots.py.

| Run (ET) | Slot | What it builds | Post |
|---|---|---|---|
| Mon 10 AM | mon | Impact Ratings Top 5 & Bottom 5 from Sunday: X card + 2-slide TikTok | X noon, TikTok 7 PM |
| Tue 7 AM | tue | Waiver targets + buy low / sell high TikTok carousels, 5-post X thread, Substack draft | Substack AM, X 1 PM, TikTok 7 PM |
| Wed 5 PM | wed | Injury impact + Playoff Machine spotlights (X + TikTok each; manifest marks the lead) | X 6 PM, TikTok 7 PM |
| Thu 4 PM | thu | Thursday-night card: model pick + top prop lean, caption (X only: it has betting words) | X before 7 PM |
| Sat 11 AM | sat | Start / sit TikTok carousel + model edge picks X card | ~11 AM |
| Sun 11 AM | sun | Injury locks & survivor pick Substack draft + X reminder (text only) | Substack ~11:30, X before 1 PM |

Run one by hand: Actions → Update site → Run workflow → "Build a social pack for this day", or push with `[ci social-tue]`
(any slot) in the commit message. The scripts here take the week from `PP_WEEK` (e.g. `PP_WEEK=14 python3 make_startsit.py`)
and render through render.py; team names come from teams.py.
