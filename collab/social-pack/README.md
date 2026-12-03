# Social pack drafts

One folder per day the GitHub Action builds a social pack (`<date>-<slot>`): the captions, X thread or reminder text, and
a README listing every piece with when to post it. The images for the same run are in the Actions tab → "Update site" run
→ Artifacts → `social-pack-<slot>-<run>`. Folders older than five weeks are pruned automatically.

Every day has an X post and a TikTok post. Schedule (ET): Mon 10 AM Impact Top 5 / Bottom 5 · Tue 7 AM fantasy moves,
waivers, buy / sell, X thread, Substack · Wed 5 PM injury impact / Playoff Machine · Thu 4 PM Thursday-night pick (X) +
fantasy preview (TikTok) · Fri 4 PM picks for every game (X) + fantasy rankings (TikTok) · Sat 11 AM model edges (X) +
start / sit (TikTok) · Sun 11 AM ruled out + survivor (X), lineup check (TikTok), Substack. Built by social/pack.py; see
social/tiktok/README.md for the details and the TikTok rules.
