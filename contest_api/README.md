# Beat the Model leaderboard (optional)

The contest page (pocketprotector.live/contest/) works without this: picks stay on each visitor's device.
This Cloudflare Worker adds a public leaderboard. It runs on Cloudflare's free plan (Workers + D1).

Setup, once, on a computer with Node installed:

1. `npm install -g wrangler` and `wrangler login` (your Cloudflare account, the one with the site's Web Analytics).
2. In this folder: `wrangler d1 create pp-contest`, then paste the `database_id` it prints into wrangler.toml.
3. `wrangler d1 execute pp-contest --remote --file=schema.sql`
4. `wrangler deploy`. It prints an address like `https://pp-contest.<you>.workers.dev`.
5. Put that address in site_config.json under `"contest": {"api": "..."}` and commit. The next site update turns the leaderboard on.

The Worker reads games and results from the live site's contest/games.json, so a pick for a game that has started can't change.
Names are 3 to 20 letters or numbers; there are no emails or passwords. Each player gets a random key saved on their device.
