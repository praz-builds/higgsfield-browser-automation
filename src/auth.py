"""
One-time manual login.
Run this, log in to Higgsfield in the browser that opens, then close it.
Session is saved in browser_data/ for all future runs.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from playwright.sync_api import sync_playwright
from src.browser import launch_browser
from config import PLATFORM_URL


def main():
    print(f"Opening {PLATFORM_URL}")
    print("Log in manually, then CLOSE the browser window.")
    with sync_playwright() as pw:
        ctx = launch_browser(pw, headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(PLATFORM_URL, wait_until="domcontentloaded", timeout=30000)
        try:
            page.wait_for_event("close", timeout=0)
        except Exception:
            pass
        ctx.close()
    print("Session saved to browser_data/. You can now run main.py.")


if __name__ == "__main__":
    main()
