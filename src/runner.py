"""
runner.py — Execute ONE video generation job end-to-end on Higgsfield.

Proven flow (from live testing):
  navigate → close popup → upload images (media library) →
  type prompt with @ mentions → set duration (slider) →
  set aspect ratio (dropdown) → click Generate →
  poll for completion (Rerun btn / video player) → download.
"""
import logging
import os
import re
import time

from playwright.sync_api import Page, TimeoutError as PwTimeout

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import (
    PLATFORM_URL, OUTPUTS_DIR, ERRORS_DIR,
    SEL_PROMPT, SEL_UPLOAD_DROPZONE, SEL_UPLOAD_ADD_BTN, SEL_FILE_INPUT,
    SEL_MENTION_ITEM, SEL_DURATION_BTN, SEL_DURATION_SLIDER,
    SEL_RATIO_BTN, SEL_GENERATE_BTN,
    SEL_POPUP_CLOSE, SEL_OVERLAY, SEL_RERUN_BTN, SEL_VIDEO_PLAYER,
    GENERATION_TIMEOUT, POLL_INTERVAL, NAV_TIMEOUT,
    DEFAULT_ASPECT_RATIO, DEFAULT_DURATION,
)

log = logging.getLogger("runner")


# ── Helpers ───────────────────────────────────────────────

def _close_popups(page: Page):
    """Dismiss the Cinema Studio promo and any other modal overlays."""
    for _ in range(5):
        btn = page.query_selector(SEL_POPUP_CLOSE)
        if btn and btn.is_visible():
            btn.click(force=True)
            time.sleep(1.5)
            continue
        overlay = page.query_selector(SEL_OVERLAY)
        if overlay:
            page.keyboard.press("Escape")
            time.sleep(1)
        else:
            break


def _upload_images(page: Page, image_paths: list[str]):
    """Upload images via the media library panel.

    Click sidebar dropzone (first visit) or '+' button (subsequent) →
    media library opens → upload via hidden file input → wait for
    verification → close panel.
    """
    valid = [p for p in image_paths if p and os.path.exists(p)]
    if not valid:
        return

    opener = (page.query_selector(SEL_UPLOAD_DROPZONE)
              or page.query_selector(SEL_UPLOAD_ADD_BTN))
    if not opener:
        log.warning("No upload trigger found")
        return

    opener.click(force=True)
    time.sleep(3)

    for path in valid:
        log.info("Uploading: %s", os.path.basename(path))
        fi = page.query_selector(SEL_FILE_INPUT)
        if not fi:
            log.warning("File input missing for %s", path)
            continue
        fi.set_input_files(path)
        # Wait for upload + content verification
        for _ in range(20):
            time.sleep(3)
            busy = page.evaluate('''() => {
                const t = document.body.innerText;
                return t.includes("Uploading") || t.includes("being verified");
            }''')
            if not busy:
                break
        log.info("Uploaded: %s", os.path.basename(path))

    page.keyboard.press("Escape")
    time.sleep(1.5)


def _type_prompt(page: Page, prompt_text: str):
    """Type prompt into the Lexical editor, inserting @ mentions for images."""
    editor = page.wait_for_selector(SEL_PROMPT, timeout=10000)
    editor.click()
    time.sleep(0.5)
    page.keyboard.press("Meta+a")
    page.keyboard.press("Backspace")
    time.sleep(0.3)

    # Split by @[Display Name](ref_id) patterns
    parts = re.split(r'(@\[.*?\]\(.*?\))', prompt_text)
    for part in parts:
        if not part:
            continue
        m = re.match(r'@\[(.*?)\]\((.*?)\)', part)
        if m:
            _insert_mention(page, m.group(1))
        else:
            _paste_text(page, part)
    time.sleep(0.5)


def _paste_text(page: Page, text: str):
    """Paste text into the focused Lexical editor via clipboard event."""
    page.evaluate('''(text) => {
        const ed = document.querySelector('[data-lexical-editor="true"]');
        if (!ed) return;
        ed.focus();
        const dt = new DataTransfer();
        dt.setData('text/plain', text);
        ed.dispatchEvent(new ClipboardEvent('paste', {
            clipboardData: dt, bubbles: true, cancelable: true
        }));
    }''', text)
    time.sleep(0.3)


def _insert_mention(page: Page, display_name: str):
    """Type @ and select the matching menuitem from the dropdown."""
    page.keyboard.type("@", delay=100)
    time.sleep(1.5)

    # Try menuitem match
    items = page.query_selector_all(SEL_MENTION_ITEM)
    for item in items:
        if display_name.lower() in (item.inner_text() or "").lower():
            item.click(force=True)
            time.sleep(0.5)
            log.info("Inserted @%s", display_name)
            return

    # Not found — fallback to plain text
    log.warning("Mention '%s' not in dropdown, typing plain", display_name)
    page.keyboard.press("Escape")
    time.sleep(0.3)
    page.keyboard.type(display_name, delay=20)


def _set_duration(page: Page, duration: str):
    """Set duration using the slider (ArrowRight/ArrowLeft)."""
    btn = page.query_selector(SEL_DURATION_BTN)
    if not btn:
        log.warning("Duration button not found")
        return
    current = btn.inner_text().strip().replace("s", "")
    if current == duration:
        log.info("Duration already %ss", duration)
        return

    btn.click(force=True)
    time.sleep(1)

    slider = page.query_selector(SEL_DURATION_SLIDER)
    if slider:
        slider.click()
        now = int(slider.get_attribute("aria-valuenow") or current)
        diff = int(duration) - now
        key = "ArrowRight" if diff > 0 else "ArrowLeft"
        for _ in range(abs(diff)):
            page.keyboard.press(key)
            time.sleep(0.15)
        log.info("Duration set to %ss via slider", duration)
    else:
        log.warning("Duration slider not found")

    page.keyboard.press("Escape")
    time.sleep(0.5)


def _set_aspect_ratio(page: Page, ratio: str):
    """Set aspect ratio from the dropdown (role=option items)."""
    btn = page.query_selector(SEL_RATIO_BTN)
    if not btn:
        log.warning("Ratio button not found")
        return
    if ratio in btn.inner_text().strip():
        log.info("Ratio already %s", ratio)
        return

    btn.click(force=True)
    time.sleep(1)

    try:
        page.locator(f'[role="option"]:has-text("{ratio}")').first.click(timeout=3000)
        log.info("Ratio set to %s", ratio)
    except PwTimeout:
        try:
            page.locator(f'text="{ratio}"').first.click(force=True, timeout=2000)
            log.info("Ratio set to %s (text fallback)", ratio)
        except PwTimeout:
            log.warning("Could not set ratio to %s", ratio)
            page.keyboard.press("Escape")
    time.sleep(0.5)


def _click_generate(page: Page):
    """Click Generate."""
    btn = page.locator(SEL_GENERATE_BTN).first
    btn.scroll_into_view_if_needed()
    btn.click(force=True, timeout=5000)
    log.info("Generate clicked")


def _wait_for_completion(page: Page, job_id: str) -> str:
    """Poll until the NEW generation completes.

    Strategy: wait for 'Processing'/'Generating' to appear (gen started),
    then wait for it to disappear (gen finished).
    """
    log.info("Waiting for generation (timeout %ds)...", GENERATION_TIMEOUT)
    start = time.time()
    saw_processing = False

    while time.time() - start < GENERATION_TIMEOUT:
        time.sleep(POLL_INTERVAL)
        elapsed = int(time.time() - start)

        status = page.evaluate(r'''() => {
            const body = document.body.innerText;
            const processing = body.includes("Processing") || body.includes("Generating");
            const queued = body.includes("Queued");
            const failed = body.includes("Generation failed");
            return {processing, queued, failed};
        }''')

        processing = status.get("processing", False)
        queued = status.get("queued", False)
        failed = status.get("failed", False)

        if failed:
            raise RuntimeError("Generation failed")

        if processing or queued:
            saw_processing = True
            signal = "processing" if processing else "queued"
            log.info("[%ds] %s", elapsed, signal)
        elif saw_processing:
            # Processing was active and now it's gone → generation complete
            log.info("Generation complete after %ds (processing ended)", elapsed)
            return "done"
        else:
            # Haven't seen processing yet — it may take a moment to start
            if elapsed < 30:
                log.info("[%ds] waiting for generation to start...", elapsed)
            else:
                # If we never saw processing after 30s, maybe it completed instantly
                log.info("[%ds] no processing detected, checking for result...", elapsed)
                # Check if there's a video player visible (quick completion)
                player = page.query_selector('[aria-label="Pause video"], [aria-label="Play video"]')
                if player:
                    log.info("Generation complete after %ds (player found)", elapsed)
                    return "done"

        if elapsed % 60 == 0 and elapsed > 0:
            os.makedirs(ERRORS_DIR, exist_ok=True)
            page.screenshot(path=os.path.join(ERRORS_DIR, f"{job_id}_{elapsed}s.png"))

    raise TimeoutError(f"Generation timed out after {GENERATION_TIMEOUT}s")


def _download_result(page: Page, job_id: str) -> tuple[str, str]:
    """Download the generated video. Returns (local_path, video_url)."""
    os.makedirs(OUTPUTS_DIR, exist_ok=True)
    video_url = ""

    # Try download button
    for sel in ['[aria-label="Download"]', 'button:has-text("Download")', 'a[download]']:
        btn = page.query_selector(sel)
        if btn and btn.is_visible():
            try:
                with page.expect_download(timeout=60000) as dl_info:
                    btn.click()
                dl = dl_info.value
                ext = os.path.splitext(dl.suggested_filename)[1] or ".mp4"
                out = os.path.join(OUTPUTS_DIR, f"{job_id}{ext}")
                dl.save_as(out)
                video_url = dl.url or ""
                log.info("Downloaded: %s", out)
                return out, video_url
            except Exception as e:
                log.warning("Download via button failed: %s", e)

    # Fallback: grab video src via HTTP
    videos = page.query_selector_all("video[src]")
    for v in videos:
        src = v.get_attribute("src") or ""
        if src and "static.higgsfield" not in src and "seedance_2" not in src:
            import requests
            out = os.path.join(OUTPUTS_DIR, f"{job_id}.mp4")
            resp = requests.get(src, timeout=120)
            resp.raise_for_status()
            with open(out, "wb") as f:
                f.write(resp.content)
            log.info("Downloaded via HTTP: %s (%d bytes)", out, len(resp.content))
            return out, src

    # Capture the current page URL as a fallback link
    video_url = page.url
    raise RuntimeError("No downloadable video found")


def _screenshot_error(page: Page, job_id: str):
    os.makedirs(ERRORS_DIR, exist_ok=True)
    path = os.path.join(ERRORS_DIR, f"{job_id}.png")
    page.screenshot(path=path)
    log.info("Error screenshot: %s", path)


# ── Public entry point ────────────────────────────────────

def run_job(page: Page, job: dict) -> tuple[str, str]:
    """Run a single job end-to-end. Returns (output_file_path, video_url)."""
    job_id = job["id"]
    prompt = job["prompt"]
    image_paths = [job[k] for k in sorted(job) if k.startswith("image") and job[k]]
    aspect_ratio = job.get("aspect_ratio", DEFAULT_ASPECT_RATIO)
    duration = job.get("duration", DEFAULT_DURATION)

    log.info("=== Job %s ===", job_id)

    try:
        page.goto(PLATFORM_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT * 1000)
        time.sleep(5)
        _close_popups(page)
        time.sleep(1)

        if image_paths:
            _upload_images(page, image_paths)

        _type_prompt(page, prompt)
        _set_duration(page, duration)
        _set_aspect_ratio(page, aspect_ratio)
        _click_generate(page)
        time.sleep(3)

        _wait_for_completion(page, job_id)
        output_path, video_url = _download_result(page, job_id)

        log.info("=== Job %s done: %s ===", job_id, output_path)
        return output_path, video_url

    except Exception:
        _screenshot_error(page, job_id)
        raise
