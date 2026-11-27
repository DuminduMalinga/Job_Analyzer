# Job Radar

A personal job-alert service. Every 30 minutes it checks job sources, skips
posts it has already seen, asks an AI (Google Gemini, free tier) how well each
new post fits your CV, and sends a Telegram message for good matches (score 70+
by default). It runs on GitHub Actions for free, so it works even when your PC is off.

```
job sources ──> skip seen (Neon DB) ──> keyword filter ──> AI score ──> Telegram alert
                                                     (keyword score if the AI fails)
```

## Scoring

| Provider | Cost | Notes |
|---|---|---|
| `gemini` (default) | Free tier | Model `gemini-3.5-flash-lite`. On the free tier, Google may use what you send to improve its products; the profile has no contact details. |
| `claude` | Paid API credits | More accurate. Set `provider = "claude"` and `ANTHROPIC_API_KEY`. |
| `keywords` | Free, no AI | Counts your skills in the post and checks seniority and location words. Used automatically when the AI key is missing or the AI fails 3 times in a row. Needs a score of 80+ (`keyword_min_score`) to alert. |

In the run log, keyword scores are marked with a `k`, and their Telegram alerts say "keyword score".

## What's watched now

| Source | What it gives | Key needed |
|---|---|---|
| Rooster (rooster.jobs) | Latest ~150 Sri Lankan jobs, full text | No |
| XpressJobs (xpress.jobs) | IT software, IT hardware, QA and tech-startup jobs in Sri Lanka | No |
| topjobs.lk | IT software and IT hardware/networks jobs in Sri Lanka | No |
| Remotive | Remote software jobs (checked every ~6 hours, as Remotive asks) | No |
| Arbeitnow | Remote jobs from a European job board | No |
| Hacker News "Who is hiring?" | Monthly startup hiring thread, remote posts only | No |
| Greenhouse / Lever | Open jobs of the companies you list in `config.toml` | No |

Many Sri Lankan job ads (topjobs, XpressJobs) are a picture rather than text.
For jobs that pass the keyword filter, the picture is downloaded and Gemini
reads it. Keyword scoring can't read pictures, so those jobs rely on their title.

## Files

| File | What it's for |
|---|---|
| `profile.json` | Your profile from your CV. The AI scores jobs against this. Edit it when your CV changes. |
| `config.toml` | Alert score, keyword filter, AI model, which sources and companies to watch |
| `jobradar/main.py` | One run from start to finish |
| `jobradar/sources/` | One file per job source |
| `jobradar/scoring.py` | The AI prompt, the Gemini / Claude / keyword scorers |
| `jobradar/notify.py` | Telegram messages |
| `jobradar/db.py`, `schema.sql` | Remembers seen jobs in Neon |
| `.github/workflows/job-radar.yml` | The 30-minute schedule |

## Setup

### 1. Accounts (all free)

1. **Neon**: create a project at [neon.tech](https://neon.tech) and copy the
   connection string (Dashboard > Connect). The table is created on the first run.
2. **Telegram bot**: in Telegram, message `@BotFather`, send `/newbot`, and copy the token.
   Then open your new bot and send it any message.
3. **Gemini API key**: sign in at [aistudio.google.com](https://aistudio.google.com)
   with a Google account, click **Get API key**, and create a key. No card needed.

### 2. Run it on your PC

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then fill in the values in .env
python -m jobradar.telegram_setup   # prints your TELEGRAM_CHAT_ID, put it in .env
python -m jobradar.main --dry-run   # fetch and filter only, costs nothing
python -m jobradar.main --all-sources   # real run with AI scoring and alerts
```

The first real run scores at most 40 jobs (`max_ai_per_run`); the rest are
scored on later runs. After that, only new posts are scored.

### 3. Turn on the schedule

1. Push this repo to GitHub.
2. Repo **Settings > Secrets and variables > Actions > New repository secret**, add:
   `DATABASE_URL`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
3. **Actions** tab > **Job Radar** > **Run workflow** to test it once.

**GitHub free minutes:** a private repo gets 2,000 free minutes a month. Each run
takes about 1 minute, so every 30 minutes uses about 1,500. Don't make it more
frequent on a private repo. A public repo has no limit; if you make it public,
move your profile into a `PROFILE_JSON` secret and delete `profile.json`
from the repo. GitHub also pauses schedules after 60 days with no commits on a
public repo; any commit turns it back on.

## Tuning

- **Too many weak alerts?** Raise `min_score` in `config.toml`.
- **Missing jobs?** Add words to `include_keywords`, or lower `min_score`.
- **Gemini free limit reached?** Raise `gemini_delay_seconds`, or lower
  `max_ai_per_run`. Jobs scored while the AI is down get a keyword score instead.
- **Switch model or provider:** edit `[ai]` in `config.toml`, or set `AI_PROVIDER` /
  `AI_MODEL` repository variables on GitHub.
- **Add a company:** find its board name in its careers page URL, test it with
  `python -m jobradar.check_board greenhouse <name>`, then add it to `config.toml`.

## Roadmap

- **Phase 2:** read LinkedIn, Wellfound and YC job-alert emails from Gmail; add
  Adzuna, Jooble and JSearch.
- **Phase 3:** Telegram job channels; watch startup careers pages for changes;
  optional Chrome extension that scores the job page you're viewing.
