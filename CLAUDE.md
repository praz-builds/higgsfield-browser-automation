# Higgsfield Browser Automation

## What this is
A standalone Python/Playwright script that automates video generation on [Higgsfield](https://higgsfield.ai/ai/video). It reads prompts from a Google Sheet, drives a real browser to generate each clip, and writes back `done=TRUE` + the video URL to the sheet when finished.

**No Claude tokens are consumed during execution.** This is a plain Python script. Run it in your terminal:

```bash
source .venv/bin/activate
python3 src/main.py
```

Claude Code was only used to BUILD this tool. The tool itself runs independently.

## How to run

### One-time setup (already done)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m playwright install chromium
python3 src/auth.py   # log in manually, close browser
```

### Every run
1. Fill rows in [the Google Sheet](https://docs.google.com/spreadsheets/d/1AHECcMmW-B8fiGGDGM_darzXnRLMP-dK1Xk9Sx54G9w)
2. Run: `source .venv/bin/activate && python3 src/main.py`
3. The script runs autonomously — generates each clip, marks done, pastes video URL
4. Check `outputs/` for downloaded videos, `state.json` for status, `run.log` for logs

### Poll a running generation
```bash
python3 src/poll.py                    # every 60s
python3 src/poll.py --interval 30      # every 30s
```

## Architecture
```
config.py          — Selectors, defaults, timeouts (edit this, not src/)
src/auth.py        — One-time manual login → saves session to browser_data/
src/browser.py     — Launches persistent Playwright Chromium context
src/jobs.py        — Loads from Google Sheet (gspread) or local CSV
                     Downloads Drive image links automatically
                     Writes back done + output_link via service account
src/state.py       — Local JSON ledger for crash-resume
src/runner.py      — Core: upload images → type prompt → set params → generate → poll → download
src/main.py        — Queue loop with retry (entry point)
src/poll.py        — Standalone poller for checking generation status
```

## Google Sheet columns
| Column | Direction | Notes |
|--------|-----------|-------|
| `id` | Read | Unique clip ID |
| `video_id` | Read | Groups clips into one video |
| `clip_number` | Read | Order within video |
| `prompt` | Read | Full prompt with `@[Image N]` refs |
| `image_1`, `image_2`, ... | Read | Drive links or filenames in `inputs/` |
| `aspect_ratio` | Read | Default: 9:16 |
| `duration (in secs)` | Read | Default: 12 |
| `done` | **Write** | Set to TRUE when complete |
| `output_link` | **Write** | Video MP4 URL |

Header typos (`imag_2`, `output_lik`, `duration (in secs)`) are auto-normalized.

## Key selectors (from live UI discovery)
- **Prompt**: `div[contenteditable="true"][role="textbox"][data-lexical-editor="true"]` — Lexical editor, text pasted via ClipboardEvent
- **Duration**: `button[aria-label="Duration"]` → slider, ArrowRight/ArrowLeft to adjust
- **Aspect ratio**: `button[aria-label="Ratio"]` → dropdown with `[role="option"]` items
- **Upload**: Click `div.border-dashed` or `button[class*="size-[48px]"]` → media library → `input[type="file"]`
- **@ mentions**: Type `@` → dropdown with `[role="menuitem"]` items
- **Completion**: "Processing" text appears then disappears
- **Popup**: `button[aria-label="Close"]` dismisses Cinema Studio promo

## Defaults
- Model: Seedance 2.0 unlimited
- Aspect ratio: 9:16
- Duration: 12s
- Resolution: 720p

## Credentials (INCLUDED IN REPO — make repo private after team imports)
- `.env` — contains `SHEET_ID` and path to service account JSON
- `service-account.json` — Google service account key for Sheet read/write
  - SA email: `sheets-access-sa@cultivated-era-479012-h4.iam.gserviceaccount.com`
  - Has Editor access to the Google Sheet
- `browser_data/` — saved Higgsfield login session (NOT in repo, each user runs `python3 src/auth.py` once)

### For a new team member cloning this repo:
1. Clone the repo
2. `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python3 -m playwright install chromium`
3. `python3 src/auth.py` — log in to Higgsfield in the browser that opens, then close it
4. Add rows to the [Google Sheet](https://docs.google.com/spreadsheets/d/1AHECcMmW-B8fiGGDGM_darzXnRLMP-dK1Xk9Sx54G9w)
5. `python3 src/main.py` — runs autonomously, no Claude needed
6. **After importing, make the repo PRIVATE** (it has credentials)

## Common issues
- See `MISTAKES.md` for known pitfalls and how to avoid them
- If browser session expires: run `python3 src/auth.py` again
- If generation times out: check `outputs/errors/` for screenshots
