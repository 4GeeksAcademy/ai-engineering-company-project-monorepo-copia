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

BASE_URL = "http://localhost:3002"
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


async def extract_visible_text(page) -> str:
    """Return all visible text content from the page (for verification)."""
    return await page.evaluate(
        '() => document.body.innerText'
    )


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

        # ── 1. New incident form — client-side validation errors ──
        print("\n[1/3] Form client-side validation errors (empty submission)")
        await page.goto(f"{BASE_URL}/incidents/new", wait_until="networkidle", timeout=20000)
        # Wait until the title input is visible (form fully loaded)
        await page.wait_for_selector('#incident-title', state='visible', timeout=10000)

        # Click submit to trigger client-side validation
        submit_btn = page.locator('button[type="submit"]')
        await submit_btn.click()

        # Wait for at least one .field-error text to appear (client-side validation)
        await page.wait_for_selector('.field-error', state='visible', timeout=5000)
        # Wait for "Title is required." to be among the visible error texts
        await page.locator('text=Title is required.').first.wait_for(state='visible', timeout=5000)
        await asyncio.sleep(0.3)

        # Verify we actually see error messages
        form_text = await extract_visible_text(page)
        assert "Title is required." in form_text, \
            f"Expected 'Title is required.' in form page, got:\n{form_text}"
        assert "Description is required." in form_text, \
            f"Expected 'Description is required.' in form page, got:\n{form_text}"
        assert "Please select a category." in form_text, \
            f"Expected 'Please select a category.' in form page, got:\n{form_text}"

        await save_screenshot(page, "incident-form-error.png")

        # ── 2. Incidents list page with all 94 records ──
        print("\n[2/3] Incidents list page (94 records)")
        await page.goto(f"{BASE_URL}/incidents", wait_until="networkidle", timeout=20000)
        # Wait for the "94" total indicator to appear (not in loading state)
        await page.locator('text=94').first.wait_for(state='visible', timeout=15000)
        await asyncio.sleep(0.3)

        # Verify the list page shows 94 records and a table with rows
        list_text = await extract_visible_text(page)
        assert "94" in list_text, \
            f"Expected '94' in list page, got:\n{list_text}"
        assert "records" in list_text, \
            f"Expected 'records' in list page, got:\n{list_text}"

        await save_screenshot(page, "incident-list-data.png")

        # ── 3. Summary page with metrics ──
        print("\n[3/3] Summary page with metrics")
        await page.goto(f"{BASE_URL}/incidents/summary", wait_until="networkidle", timeout=20000)
        # Wait for the total metric to appear (94) — summary doesn't have "Loading…" anymore
        await page.locator('text=94').first.wait_for(state='visible', timeout=15000)
        # Wait for at least one breakdown section: "By status" heading
        await page.locator('text=By status').first.wait_for(state='visible', timeout=5000)
        await page.locator('text=By category').first.wait_for(state='visible', timeout=5000)
        await asyncio.sleep(0.3)

        # Verify summary metrics are visible
        summary_text = await extract_visible_text(page)
        assert "94" in summary_text, \
            f"Expected '94' in summary page, got:\n{summary_text}"
        assert "Registered incidents" in summary_text, \
            f"Expected 'Registered incidents' in summary page, got:\n{summary_text}"
        assert "By status" in summary_text, \
            f"Expected 'By status' in summary page, got:\n{summary_text}"
        assert "By category" in summary_text, \
            f"Expected 'By category' in summary page, got:\n{summary_text}"
        assert "By origin" in summary_text, \
            f"Expected 'By origin' in summary page, got:\n{summary_text}"
        assert "By branch" in summary_text, \
            f"Expected 'By branch' in summary page, got:\n{summary_text}"

        await save_screenshot(page, "incident-summary.png")

        await browser.close()
        print("\nDone - 3 screenshots captured.\n")


if __name__ == "__main__":
    asyncio.run(main())
