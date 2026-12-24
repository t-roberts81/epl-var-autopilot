# EPL VAR Autopilot

Automated post-match Premier League VAR auditing pipeline powered by:
1. **ESPN Public EPL Scoreboard API** (zero key needed) — detects every completed fixture (`STATUS_FULL_TIME`) and pulls referee + key events.
2. **Gemini API (`google-genai`) with Google Search Grounding** — runs a two-stage **KMI-panel style rules audit** (`rules/ifab-laws-and-var-protocol.md`, `rules/epl-vs-uefa-matrix.md`, `rules/law-change-timeline.md`) and compares 2019/20–present precedents.
3. **Tommy Smyth–Inspired Color Commentary (`edge-tts` + `ffmpeg`)** — turns every audit into a normalized two-voice `.mp3` **and** a compact X-ready `960×540` H.264/AAC `.mp4` broadcast card with auto-paginated captions.
4. **X Publisher (`tweepy`)** — uploads the `.mp4` video card via chunked v1.1 media upload and posts via X API v2.
5. **Static Archive (`site/`)** — builds a mobile-friendly GitHub Pages dashboard tracking every audited match, embedded video/audio player, precedent tables, and consistency totals.

> **Voice & Broadcast Note:** The commentary persona is *inspired by* Tommy Smyth's classic booth style (not impersonating him). Match video cards are generated graphics — this pipeline never rips copyrighted Premier League broadcast footage.

---

## Project Structure

- `src/fixtures.py` — ESPN EPL scoreboard + summary detector
- `src/analyzer.py` — 2-step Gemini pipeline (Google Search-grounded KMI audit → structured JSON + crosstalk script)
- `src/media.py` — `edge-tts` synthesis + `ffmpeg` `loudnorm` + 960×540 MP4 broadcast card renderer
- `src/x_publisher.py` — Tweepy chunked video upload + v2 tweet post
- `src/site_builder.py` — Static GitHub Pages HTML generator (`site/index.html` + `site/matches/<slug>/index.html`)
- `src/run.py` — Main CLI entrypoint with deduplication (`data/processed.json`)
- `rules/` — Standalone IFAB 2026/27, EPL vs UEFA matrix, 2019–2027 timeline, and voice guide
- `.github/workflows/epl-var-autopilot.yml` — Matchday cron schedule + GitHub Pages deploy

---

## Quick Local Test (No API Keys Needed)

```bash
pip install -r requirements.txt
# Requires ffmpeg on PATH (Ubuntu: sudo apt-get install -y ffmpeg fonts-dejavu-core)

# Run offline unit tests
python3 -m unittest discover -s tests -v

# Dry-run a real completed EPL date (builds real TTS MP3, MP4 card & HTML archive)
python3 -m src.run --dry-run --date 20261129 --max-matches 1
```

---

## Deploying to GitHub Actions + GitHub Pages

1. Create a new GitHub repository and push this folder (`epl-var-autopilot/`) as the repo root.
2. In **Settings → Pages → Source**, choose **GitHub Actions**.
3. In **Settings → Secrets and variables → Actions**, add:
   - **Secrets**:
     - `GEMINI_API_KEY` *(required)*
     - `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET` *(required to post on X — OAuth 1.0a with Read & Write permissions)*
   - **Variables** (optional):
     - `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`)
     - `ENABLE_X_POST` (`true` once X credentials & credits are funded)
     - `X_POST_LINK_IN_REPLY` (`true` to post your Pages link in a reply tweet — keeps the main video post URL-free)
     - `SITE_BASE_URL` (e.g. `https://<username>.github.io/<repo>`)
     - `MAX_MATCHES_PER_RUN` (default: `4`)
4. **Manual trigger test**: Open the **Actions** tab → **EPL VAR Autopilot** → **Run workflow** (try `dry_run: true` first, or specify a `date` like `20261129`).

---

## 2026 X API Cost Note
Since February 2026, X moved new developer apps to **pay-per-usage credits** (no free write tier). Plain/media posts without a URL cost significantly less than posts containing a URL, so by default `tweet_text` excludes URLs and `X_POST_LINK_IN_REPLY=true` places your archive link in a reply tweet if desired.
