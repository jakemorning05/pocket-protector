-- Beat the Model leaderboard (Cloudflare D1). One row per player; picks and tiebreakers as JSON.
CREATE TABLE IF NOT EXISTS players (
  name TEXT PRIMARY KEY COLLATE NOCASE,
  token TEXT NOT NULL,
  picks TEXT NOT NULL DEFAULT '{}',
  tb TEXT NOT NULL DEFAULT '{}',
  created TEXT NOT NULL,
  updated TEXT NOT NULL
);
