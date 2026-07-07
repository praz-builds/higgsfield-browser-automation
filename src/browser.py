"""Launch a persistent Playwright browser context with saved session."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from playwright.sync_api import Playwright, BrowserContext
from config import BROWSER_DATA_DIR, HEADLESS


def launch_browser(pw: Playwright, headless: bool | None = None) -> BrowserContext:
    os.makedirs(BROWSER_DATA_DIR, exist_ok=True)
    return pw.chromium.launch_persistent_context(
        user_data_dir=BROWSER_DATA_DIR,
        headless=headless if headless is not None else HEADLESS,
        viewport={"width": 1280, "height": 900},
        accept_downloads=True,
        args=["--disable-blink-features=AutomationControlled"],
    )
