"""
main.py — The queue loop.
Loads jobs (sorted by video_id → clip_number), skips done,
runs each serially, persists state + writes back to sheet after every job.
"""
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from playwright.sync_api import sync_playwright
from src.browser import launch_browser
from src.jobs import load_jobs, mark_done
from src.state import load_state, update_job_state, get_job_state
from src.runner import run_job
from config import MAX_RETRIES, RETRY_BACKOFF, OUTPUTS_DIR, ERRORS_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("run.log")],
)
log = logging.getLogger("main")


def main():
    os.makedirs(OUTPUTS_DIR, exist_ok=True)
    os.makedirs(ERRORS_DIR, exist_ok=True)

    jobs = load_jobs()
    if not jobs:
        log.error("No jobs found. Add to data/jobs.csv or set SHEET_CSV_URL.")
        return

    state = load_state()
    log.info("Loaded %d jobs, state has %d entries", len(jobs), len(state))

    # Group by video_id for logging
    video_ids = set(j.get("video_id", "") for j in jobs)
    log.info("Videos: %s", ", ".join(sorted(video_ids)) if video_ids else "none")

    with sync_playwright() as pw:
        ctx = launch_browser(pw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        for job in jobs:
            jid = job["id"]
            vid = job.get("video_id", "")
            clip = job.get("clip_number", "?")
            js = get_job_state(state, jid)

            if js["status"] == "done":
                log.info("Skip %s [%s clip %s] (done)", jid, vid, clip)
                continue
            if js["attempts"] >= MAX_RETRIES:
                log.warning("Skip %s [%s clip %s] (max retries)", jid, vid, clip)
                continue

            log.info("=== %s [%s clip %s] attempt %d/%d ===",
                     jid, vid, clip, js["attempts"] + 1, MAX_RETRIES)
            update_job_state(state, jid, status="running", attempts=js["attempts"] + 1)

            try:
                output_path, output_link = run_job(page, job)
                update_job_state(state, jid, status="done",
                                 output_file=output_path, error=None)
                # Write back to sheet
                mark_done(jid, output_link)
                log.info("Job %s done: %s", jid, output_path)

            except Exception as e:
                msg = str(e)[:500]
                update_job_state(state, jid, status="failed", error=msg)
                log.error("Job %s failed (%d/%d): %s",
                          jid, js["attempts"] + 1, MAX_RETRIES, msg)
                if js["attempts"] + 1 < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF)

        ctx.close()
    log.info("Done. See state.json for results.")


if __name__ == "__main__":
    main()
