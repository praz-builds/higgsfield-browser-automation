"""
jobs.py — Load jobs from Google Sheet (via gspread) or local CSV.
          Handles Google Drive image links (auto-download).
          Write-back: marks done + pastes output link in the sheet.
"""
import csv
import io
import logging
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import requests
from config import DATA_DIR, INPUTS_DIR, SHEET_ID, SHEET_TAB, SHEET_CSV_URL, GOOGLE_SA_JSON

log = logging.getLogger("jobs")

# ── Column name normalization ─────────────────────────────
# Maps messy sheet headers to clean internal keys

_HEADER_MAP = {
    "id": "id",
    "video_id": "video_id",
    "clip_number": "clip_number",
    "prompt": "prompt",
    "aspect_ratio": "aspect_ratio",
    "done": "done",
    # Variations
    "duration": "duration",
    "duration (in secs)": "duration",
    "duration_secs": "duration",
    "output_link": "output_link",
    "output_lik": "output_link",
    "output_url": "output_link",
    "link": "output_link",
    "image_1": "image_1",
    "image_2": "image_2",
    "imag_2": "image_2",  # typo in the real sheet
    "image_3": "image_3",
    "image_4": "image_4",
    "image_5": "image_5",
}


def _normalize_headers(row: dict) -> dict:
    """Map raw sheet headers to clean internal keys."""
    out = {}
    for raw_key, val in row.items():
        clean = _HEADER_MAP.get(raw_key.strip().lower(), raw_key.strip().lower())
        out[clean] = val
    return out


# ── Google Drive helpers ──────────────────────────────────

_DRIVE_FILE_RE = re.compile(
    r"https?://drive\.google\.com/(?:file/d/|open\?id=|uc\?.*id=)([a-zA-Z0-9_-]+)"
)


def _extract_drive_id(url: str) -> str | None:
    m = _DRIVE_FILE_RE.search(url)
    return m.group(1) if m else None


def _download_drive_file(url: str, dest_dir: str) -> str:
    """Download a Google Drive shared file. Returns local path."""
    file_id = _extract_drive_id(url)
    if not file_id:
        raise ValueError(f"Cannot parse Drive file ID from: {url}")

    os.makedirs(dest_dir, exist_ok=True)
    dl_url = f"https://drive.google.com/uc?export=download&id={file_id}"
    resp = requests.get(dl_url, timeout=60, allow_redirects=True)
    resp.raise_for_status()

    cd = resp.headers.get("content-disposition", "")
    fname_match = re.search(r'filename="?([^";\n]+)"?', cd)
    if fname_match:
        fname = fname_match.group(1).strip()
    else:
        ct = resp.headers.get("content-type", "")
        ext = ".png" if "png" in ct else ".webp" if "webp" in ct else ".jpg"
        fname = f"{file_id}{ext}"

    dest = os.path.join(dest_dir, fname)
    with open(dest, "wb") as f:
        f.write(resp.content)
    log.info("Drive download: %s -> %s (%d bytes)", file_id[:12], fname, len(resp.content))
    return dest


def _download_url(url: str, dest_dir: str) -> str:
    """Download any URL. Returns local path."""
    os.makedirs(dest_dir, exist_ok=True)
    resp = requests.get(url, timeout=60, allow_redirects=True)
    resp.raise_for_status()

    cd = resp.headers.get("content-disposition", "")
    fname_match = re.search(r'filename="?([^";\n]+)"?', cd)
    if fname_match:
        fname = fname_match.group(1).strip()
    else:
        from urllib.parse import urlparse
        fname = os.path.basename(urlparse(url).path) or "download.jpg"

    dest = os.path.join(dest_dir, fname)
    with open(dest, "wb") as f:
        f.write(resp.content)
    log.info("Downloaded: %s -> %s", url[:60], fname)
    return dest


def _resolve_image(value: str) -> str:
    """Resolve an image value: Drive link / URL → download, filename → inputs/ path."""
    if not value or not str(value).strip():
        return ""
    value = str(value).strip()

    if "drive.google.com" in value:
        return _download_drive_file(value, INPUTS_DIR)
    if value.startswith("http://") or value.startswith("https://"):
        return _download_url(value, INPUTS_DIR)
    if not os.path.isabs(value):
        return os.path.join(INPUTS_DIR, value)
    return value


# ── Loading ───────────────────────────────────────────────

def _process_rows(rows: list[dict]) -> list[dict]:
    """Normalize headers, resolve images, skip done, sort."""
    jobs = []
    for raw_row in rows:
        row = _normalize_headers(raw_row)

        if not row.get("id") or not row.get("prompt"):
            continue

        # Skip done rows
        done_val = str(row.get("done", "")).strip().upper()
        if done_val in ("TRUE", "YES", "1", "DONE"):
            log.info("Skip %s (done in sheet)", row["id"])
            continue

        # Resolve image columns
        for key in list(row.keys()):
            if key.startswith("image") and row[key]:
                try:
                    row[key] = _resolve_image(row[key])
                except Exception as e:
                    log.warning("Image resolve failed for %s/%s: %s", row["id"], key, e)
                    row[key] = ""

        jobs.append(row)

    # Sort by video_id then clip_number
    def sort_key(j):
        vid = j.get("video_id", "")
        try:
            clip = int(j.get("clip_number", 0))
        except (ValueError, TypeError):
            clip = 0
        return (vid, clip)

    jobs.sort(key=sort_key)
    return jobs


def _get_sheet_client():
    """Get gspread worksheet. Returns None if not configured."""
    if not SHEET_ID or not GOOGLE_SA_JSON or not os.path.exists(GOOGLE_SA_JSON):
        return None
    try:
        import gspread
        gc = gspread.service_account(filename=GOOGLE_SA_JSON)
        return gc.open_by_key(SHEET_ID).worksheet(SHEET_TAB)
    except Exception as e:
        log.warning("Sheet connection failed: %s", e)
        return None


def load_jobs() -> list[dict]:
    """Load jobs from Sheet (gspread) or CSV. Returns sorted list."""
    # Prefer direct gspread access (supports write-back)
    if SHEET_ID and GOOGLE_SA_JSON:
        ws = _get_sheet_client()
        if ws:
            log.info("Loading jobs from Google Sheet: %s", SHEET_ID[:20])
            rows = ws.get_all_records()
            return _process_rows(rows)

    # Fallback: CSV export URL (read-only)
    if SHEET_CSV_URL:
        log.info("Loading jobs from Sheet CSV URL")
        resp = requests.get(SHEET_CSV_URL, timeout=30)
        resp.raise_for_status()
        return _process_rows(list(csv.DictReader(io.StringIO(resp.text))))

    # Local CSV
    csv_path = os.path.join(DATA_DIR, "jobs.csv")
    if not os.path.exists(csv_path):
        return []
    log.info("Loading jobs from %s", csv_path)
    with open(csv_path, newline="", encoding="utf-8") as f:
        return _process_rows(list(csv.DictReader(f)))


# ── Write-back ────────────────────────────────────────────

def mark_done(job_id: str, output_link: str = ""):
    """Write done=TRUE + output_link back to the sheet."""
    ws = _get_sheet_client()
    if not ws:
        log.info("Sheet write-back not configured, skipping")
        return

    try:
        cell = ws.find(str(job_id), in_column=1)
        if not cell:
            log.warning("Job '%s' not found in sheet column A", job_id)
            return

        row = cell.row
        headers = [h.strip().lower() for h in ws.row_values(1)]

        updates = []

        # Find 'done' column
        for i, h in enumerate(headers):
            if h == "done":
                updates.append({"range": f"{_col_letter(i+1)}{row}", "values": [["TRUE"]]})
                break

        # Find output_link column (handle typos)
        for i, h in enumerate(headers):
            if h in ("output_link", "output_lik", "output_url", "link"):
                if output_link:
                    updates.append({"range": f"{_col_letter(i+1)}{row}", "values": [[output_link]]})
                break

        if updates:
            ws.batch_update(updates)
            log.info("Sheet updated for %s: done + link", job_id)

    except Exception as e:
        log.warning("Sheet write-back failed for %s: %s", job_id, e)


def _col_letter(n: int) -> str:
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result
