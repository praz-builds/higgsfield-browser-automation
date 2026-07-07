"""
poll.py — Poll Higgsfield every 1 minute to detect when a video finishes rendering.

Run after clicking Generate (manually or via the automator).
Prints status updates so you know the moment a clip is done.

Usage:
    python src/poll.py
    python src/poll.py --interval 30   # poll every 30s instead of 60s
"""
import argparse
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from playwright.sync_api import sync_playwright
from src.browser import launch_browser
from config import (
    PLATFORM_URL, OUTPUTS_DIR, ERRORS_DIR,
    SEL_POPUP_CLOSE, SEL_RERUN_BTN, SEL_VIDEO_PLAYER,
    POLL_SCRIPT_INTERVAL,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("poll")

MAX_POLLS = 30  # 30 polls × 60s = 30 min default


def _detect_status(page) -> dict:
    """Check generation status on the page."""
    return page.evaluate(r'''() => {
        const btns = [...document.querySelectorAll("button")];
        const body = document.body.innerText;
        const result = {status: "unknown", details: "", completedCount: 0};

        // Completed signals
        const rerun = btns.find(b => b.innerText?.trim() === "Rerun");
        const player = document.querySelector('[aria-label="Pause video"], [aria-label="Play video"]');
        if (rerun || player) {
            result.status = "completed";
            result.details = rerun ? "Rerun button" : "Video player";
        }
        // In progress
        else if (body.includes("Processing") || body.includes("Generating")) {
            result.status = "generating";
        }
        else if (body.includes("Queued")) {
            result.status = "queued";
        }
        else if (body.includes("Generation failed")) {
            result.status = "failed";
        }

        // Count completed results
        result.completedCount = document.querySelectorAll('[aria-label="Pause video"], [aria-label="Play video"]').length;
        return result;
    }''')


def _try_download(page, name: str = "latest") -> str | None:
    """Try to download the most recent video."""
    os.makedirs(OUTPUTS_DIR, exist_ok=True)

    # Look for video src
    videos = page.query_selector_all("video[src]")
    for v in videos:
        src = v.get_attribute("src") or ""
        if src and "static.higgsfield" not in src and "seedance_2" not in src:
            import requests
            out = os.path.join(OUTPUTS_DIR, f"{name}.mp4")
            try:
                resp = requests.get(src, timeout=120)
                resp.raise_for_status()
                with open(out, "wb") as f:
                    f.write(resp.content)
                log.info("Downloaded: %s (%d bytes)", out, len(resp.content))
                return out
            except Exception as e:
                log.warning("Download failed: %s", e)
    return None


def main():
    parser = argparse.ArgumentParser(description="Poll Higgsfield for generation completion")
    parser.add_argument("--interval", type=int, default=POLL_SCRIPT_INTERVAL, help="Poll interval in seconds")
    parser.add_argument("--max-polls", type=int, default=MAX_POLLS, help="Max number of polls")
    args = parser.parse_args()

    interval = args.interval
    max_polls = args.max_polls

    log.info("Polling every %ds (max %d polls = %d min)", interval, max_polls, interval * max_polls // 60)

    with sync_playwright() as pw:
        ctx = launch_browser(pw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(PLATFORM_URL, wait_until="domcontentloaded", timeout=30000)
        time.sleep(5)

        # Close popup
        btn = page.query_selector(SEL_POPUP_CLOSE)
        if btn:
            btn.click(force=True)
            time.sleep(2)

        # Click History tab
        try:
            page.locator('button:has-text("History")').first.click(force=True)
            time.sleep(2)
        except Exception:
            pass

        prev = None
        for i in range(max_polls):
            st = _detect_status(page)
            status = st["status"]
            details = st["details"]
            count = st["completedCount"]

            if status != prev:
                log.info("STATUS CHANGED: %s -> %s (%s, %d completed)", prev, status, details, count)
                os.makedirs(ERRORS_DIR, exist_ok=True)
                page.screenshot(path=os.path.join(ERRORS_DIR, f"poll_{i}_{status}.png"))
            else:
                log.info("[%d/%d] %s | %s | completed: %d", i + 1, max_polls, status, details, count)

            if status == "completed":
                log.info("DONE! Generation complete.")
                out = _try_download(page)
                if out:
                    log.info("Saved: %s", out)
                break

            if status == "failed":
                log.error("FAILED! Generation error.")
                break

            prev = status
            time.sleep(interval)
        else:
            log.warning("Max polls reached. May still be generating.")

        ctx.close()


if __name__ == "__main__":
    main()
