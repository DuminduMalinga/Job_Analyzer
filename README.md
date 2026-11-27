# Job Radar

A personal job-alert service. Every 30 minutes it checks job sources, skips
posts it has already seen, asks Claude how well each new post fits your CV,
and sends a Telegram message for good matches (score 70+ by default).
It runs on GitHub Actions for free, so it works even when your PC is off.

```
job sources ──> skip seen (Neon DB) ──> keyword filter ──> Claude score ──> Telegram alert
```

## What's watched now

| Source | What it gives | Key needed |
|---|---|---|
| Remotive | Remote software jobs (checked every ~6 hours, as Remotive asks) | No |
| Arbeitnow | Remote jobs from a European job board | No |
| Hacker News "Who is hiring?" | Monthly startup hiring thread, remote posts only | No |
| Greenhouse / Lever / Workable | Open jobs of the companies you list in `config.toml` | No |

## Files

| File | What it's for |
|---|---|
| `profile.json` | Your profile from your CV. The AI scores jobs against this. Edit it when your CV changes. |
| `config.toml` | Alert score, keyword filter, AI model, which sources and companies to watch |
| `jobradar/main.py` | One run from start to finish |
| `jobradar/sources/` | One file per job source |
| `jobradar/scoring.py` | The Claude prompt and scoring |
| `jobradar/notify.py` | Telegram messages |
| `jobradar/db.py`, `schema.sql` | Remembers seen jobs in Neon |
| `.github/workflows/job-radar.yml` | The 30-minute schedule |

## Setup

### 1. Accounts (all free)

1. **Neon**: create a project at [neon.tech](https://neon.tech) and copy the
   connection string (Dashboard > Connect). The table is created on the first run.
2. **Telegram bot**: in Telegram, message `@BotFather`, send `/newbot`, and copy the token.
   Then open your new bot and send it any message.
3. **Anthropic API key**: create one at [console.anthropic.com](https://console.anthropic.com).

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
   `DATABASE_URL`, `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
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
- **AI cost:** `claude-opus-5-5` is the default and the most accurate. To cut cost a
  lot, set `model = "claude-haiku-5-5"` in `config.toml` (or an `AI_MODEL`
  repository variable). The keyword filter already stops most jobs before the AI.
- **Add a company:** find its board name in its careers page URL, test it with
  `python -m jobradar.check_board greenhouse <name>`, then add it to `config.toml`.

## Roadmap

- **Phase 2:** read LinkedIn, Wellfound and YC job-alert emails from Gmail; add
  topjobs.lk, Rooster Jobs and xpress.jobs (RSS or listing page); add Adzuna, Jooble
  and JSearch.
- **Phase 3:** Telegram job channels; watch startup careers pages for changes;
  optional Chrome extension that scores the job page you're viewing.
