"""
config.py — All platform-specific values live here.
Users edit this file. src/ files never need changes.
"""
import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# ── Platform ──────────────────────────────────────────────
PLATFORM_URL = "https://higgsfield.ai/ai/video"

# ── Browser ───────────────────────────────────────────────
BROWSER_DATA_DIR = os.path.join(os.path.dirname(__file__), "browser_data")
HEADLESS = False

# ── Defaults (applied when job CSV omits them) ────────────
DEFAULT_MODEL = "Seedance 2.0 unlimited"
DEFAULT_ASPECT_RATIO = "9:16"
DEFAULT_DURATION = "12"
DEFAULT_RESOLUTION = "720p"

# ── Selectors (discovered from the live Higgsfield UI) ────

# Prompt — Lexical rich-text editor
SEL_PROMPT = 'div[contenteditable="true"][role="textbox"][data-lexical-editor="true"]'

# Media upload triggers (sidebar dropzone OR the + button)
SEL_UPLOAD_DROPZONE = "div.border-dashed"
SEL_UPLOAD_ADD_BTN = 'button[class*="size-[48px]"][class*="bg-surface-secondary"]'
SEL_FILE_INPUT = 'input[type="file"]'

# @ mention dropdown items
SEL_MENTION_ITEM = '[role="menuitem"]'

# Parameter controls
SEL_DURATION_BTN = 'button[aria-label="Duration"]'
SEL_RATIO_BTN = 'button[aria-label="Ratio"]'
SEL_RESOLUTION_BTN = 'button[aria-label="Resolution"]'
SEL_MODEL_BTN = 'button[aria-label="Model"]'

# Duration slider (inside the popover after clicking duration btn)
SEL_DURATION_SLIDER = '[role="slider"]'

# Generate
SEL_GENERATE_BTN = 'button:has-text("Generate")'

# Popup / modal close
SEL_POPUP_CLOSE = 'button[aria-label="Close"]'
SEL_OVERLAY = 'div[data-state="open"].fixed.inset-0'

# Completion signals (in the History panel)
SEL_RERUN_BTN = 'button:has-text("Rerun")'
SEL_VIDEO_PLAYER = '[aria-label="Pause video"], [aria-label="Play video"]'

# ── Timeouts (seconds) ───────────────────────────────────
GENERATION_TIMEOUT = 600   # 10 min max wait per clip
POLL_INTERVAL = 15         # seconds between completion checks
POLL_SCRIPT_INTERVAL = 60  # poll.py interval (1 min)
NAV_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 30

# ── Paths ─────────────────────────────────────────────────
INPUTS_DIR = os.path.join(os.path.dirname(__file__), "inputs")
OUTPUTS_DIR = os.path.join(os.path.dirname(__file__), "outputs")
ERRORS_DIR = os.path.join(os.path.dirname(__file__), "outputs", "errors")
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")

# ── Google Sheet ──────────────────────────────────────────
# Read-only CSV export (no credentials needed)
SHEET_CSV_URL = os.environ.get("SHEET_CSV_URL", "")
# Write-back via service account (optional — marks done + pastes output link)
SHEET_ID = os.environ.get("SHEET_ID", "")
SHEET_TAB = os.environ.get("SHEET_TAB", "Sheet1")
GOOGLE_SA_JSON = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
