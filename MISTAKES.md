# Mistakes & Learnings

Things that went wrong during development. Read this before modifying the code.

---

## 1. Re-generating already-completed videos
**What happened:** The script re-submitted the same prompt even though the video had already been generated from a previous run.

**Root cause:** `state.json` was reset between runs, so the script didn't know the job was already done. The sheet's `done` column wasn't being checked either.

**Fix applied:** `jobs.py` now skips rows where `done` is `TRUE`/`YES`/`1`/`DONE` in the sheet. Double protection: `state.json` also tracks status locally. Never reset `state.json` unless you genuinely want to re-run all jobs.

**Rule:** Always check the sheet's `done` column AND `state.json` before generating.

---

## 2. Completion detection matched OLD results
**What happened:** After clicking Generate, the completion detector immediately found a "Rerun" button — but it belonged to a PREVIOUS generation, not the new one.

**First bad fix:** Counting total Rerun buttons before/after. Failed because old history items paginate off-screen, making the count DROP (13 → 12) even though a new one completed.

**Second bad fix:** Looking for "30%" text as a progress indicator. It matched an unrelated "30% OFF" discount badge on the page, so it reported "30%" forever while the actual generation had already completed.

**Fix applied:** Track the generation lifecycle: wait for "Processing"/"Generating" text to APPEAR (confirming the new gen started), then wait for it to DISAPPEAR (confirming it finished). Simple and reliable.

**Rule:** Never count absolute DOM elements for completion. Track state transitions instead.

---

## 3. File input disappears after first image upload
**What happened:** Uploading Image 1 via the media library's `input[type="file"]` worked. But when trying to upload Image 2, the file input was gone.

**Root cause:** The media library re-renders after each upload (shows "Uploading..." → "Verifying..." → grid updates). The file input gets destroyed and recreated.

**Fix needed:** Re-query `input[type="file"]` before each upload, or re-open the media library between uploads.

**Status:** Partially fixed. Works for single image uploads. Multi-image upload in one session needs the file input to be re-queried after each upload completes.

---

## 4. Popup modal blocks all clicks
**What happened:** A "Cinema Studio" promo modal appears on every page load with a semi-transparent backdrop overlay. ALL clicks on the page fail with "element intercepts pointer events" until the modal is dismissed.

**Fix applied:** Click `button[aria-label="Close"]` before doing anything else. The `_close_popups()` function handles this.

**Rule:** Always call `_close_popups()` after every page navigation.

---

## 5. Headless mode is harder to debug
**What happened:** Popup overlays, animation timing, and element visibility behaved differently in headless vs headed mode.

**Fix applied:** Default `HEADLESS=False` in config. The browser window is visible during automation, making debugging easier. Can set `HEADLESS=True` for unattended server runs once everything is stable.

---

## 6. Duration control is a slider, not a dropdown
**What happened:** Initial code tried to find and click a dropdown option for duration. Duration is actually a slider with `[role="slider"]` and `aria-valuemin/max/now` attributes.

**Fix applied:** Click the slider, then use ArrowRight/ArrowLeft keyboard presses to adjust. Each press = 1 second.

---

## 7. Prompt paste needs ClipboardEvent, not keyboard.type()
**What happened:** `page.keyboard.type(long_text)` was unreliable with the Lexical rich-text editor — characters got lost or duplicated.

**Fix applied:** Paste via JavaScript ClipboardEvent:
```python
page.evaluate('''(text) => {
    const ed = document.querySelector('[data-lexical-editor="true"]');
    const dt = new DataTransfer();
    dt.setData('text/plain', text);
    ed.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
}''', text)
```

---

## 8. Video URL is on a different CDN than thumbnails
**What happened:** Thumbnails use `cdn.higgsfield.ai`, but actual videos use `d8j0ntlcm91z4.cloudfront.net`. Trying to construct the video URL from the thumbnail URL (by changing the extension) returned 404.

**Fix applied:** Click on the completed result in History → a `<video>` element appears with the real CloudFront URL as its `src`. Extract from there.

---

## 9. Running the script through Claude Code wastes tokens
**What happened:** During development, the automation was triggered via Claude Code tool calls, consuming API tokens for every poll cycle and status check.

**This is wrong.** The script is standalone Python. Run it directly in terminal:
```bash
source .venv/bin/activate && python3 src/main.py
```

Claude Code should only be used for MODIFYING the code, not for RUNNING the automation.
