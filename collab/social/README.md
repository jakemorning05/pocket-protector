# Social pack

Every Saturday morning the GitHub Action builds the week's TikTok slideshows (buy low / sell high, waiver adds,
start / sit, rankings) and X cards (picks, recaps, prime-time previews) with `social/pack.py`, and uploads them as an
artifact named `social-pack-<run number>` on that run (Actions tab → "Update site" → the Saturday run → Artifacts).
`latest.md` here lists what's in the newest pack, with the captions, and any set that failed the TikTok checks.
