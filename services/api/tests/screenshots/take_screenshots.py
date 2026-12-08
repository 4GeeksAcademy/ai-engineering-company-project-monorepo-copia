#!/usr/bin/env python3
"""
Playwright-based E2E screenshot capture for HealthCore Incident Manager.

Prerequisites:
  - API server running at http://127.0.0.1:8000
  - Next.js production server at http://127.0.0.1:3002
  - Playwright Chromium browser installed
  - 94 seeded incidents in the database

Takes 3 screenshots in docs/screenshots/:
  1. incident-form-error.png   — Form validation with empty required fields
  2. incident-list-data.png    — List page with 94 records
  3. incident-summary.png      — Summary page with metrics
"""

import asyncio
import os
import sys

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("Playwright not installed. Run: pip install playwright")
    sys.exit(1)

BASE_URL = "http://127.0.0.1:3002"
# Output to docs/screenshots/ (relative to repo root)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "..", ".."))
OUTPUT_DIR = os.path.join(REPO_ROOT, "docs", "screenshots")
os.makedirs(OUTPUT_DIR, exist_ok=True)

print(f"Output directory: {OUTPUT_DIR}")
print(f"Base URL: {BASE_URL}")


async def save_screenshot(page, name):
    """Take a full-page screenshot of the current page state."""
    path = os.path.join(OUTPUT_DIR, name)
    await page.screenshot(path=path, full_page=True)
    size_kb = os.path.getsize(path) / 1024
    print(f"  OK {name} ({size_kb:.1f} KB)")
    return path


async def main():
    print("=" * 55)
    print("  HealthCore - E2E Screenshots (docs/screenshots/)")
    print("=" * 55)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1400, "height": 900},
            locale="en-US",
        )
        page = await context.new_page()

        # --- 1. New incident form — client-side validation errors ---
        print("\n[1/3] Form client-side validation errors (empty submission)")
        await page.goto(f"{BASE_URL}/incidents/new", wait_until="networkidle", timeout=20000)
        await asyncio.sleep(0.5)

        # The form no longer has noValidate. Clicking submit triggers
        # client-side validation: fields turn red with inline messages
        # (title/description required, category/origin/branch must be selected).
        # No API call is made.
        submit_btn = page.locator('button[type="submit"]')
        await submit_btn.click()

        # Wait for error messages to render
        await asyncio.sleep(1.0)

        # Capture the page state showing red fields + inline error messages
        await save_screenshot(page, "incident-form-error.png")

        # --- 2. Incidents list page with all 94 records ---
        print("\n[2/3] Incidents list page (94 records)")
        await page.goto(f"{BASE_URL}/incidents", wait_until="networkidle", timeout=20000)
        await asyncio.sleep(0.5)
        await save_screenshot(page, "incident-list-data.png")

        # --- 3. Summary page ---
        print("\n[3/3] Summary page with metrics")
        await page.goto(f"{BASE_URL}/incidents/summary", wait_until="networkidle", timeout=20000)
        await asyncio.sleep(0.5)
        await save_screenshot(page, "incident-summary.png")

        await browser.close()
        print("\nDone - 3 screenshots captured.\n")


if __name__ == "__main__":
    asyncio.run(main())
