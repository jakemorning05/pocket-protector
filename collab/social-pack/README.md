# Social pack drafts

One folder per day the GitHub Action builds a social pack (`<date>-<slot>`): the captions, X thread or reminder text, and
a README listing every piece with when to post it. The images for the same run are in the Actions tab → "Update site" run
→ Artifacts → `social-pack-<slot>-<run>`. Folders older than five weeks are pruned automatically.

Schedule (ET): Mon 10 AM Impact Top 5 / Bottom 5 · Tue 7 AM waivers, buy / sell, X thread, Substack · Wed 5 PM injury
impact / Playoff Machine · Thu 4 PM Thursday-night pick + prop lean · Sat 11 AM start / sit + model edges · Sun 11 AM
injury locks & survivor. Built by social/pack.py; see social/tiktok/README.md for the details and the TikTok rules.
