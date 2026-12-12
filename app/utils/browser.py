"""Playwright browser lifecycle, navigation, scrolling, and dynamic loading utilities."""

from contextlib import asynccontextmanager
import os
from typing import AsyncIterator

from playwright.async_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)

from app.utils.logger import get_logger

logger = get_logger("browser")

DEFAULT_TIMEOUT_MS = int(os.getenv("PLAYWRIGHT_TIMEOUT_MS", "60000"))
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class BrowserLaunchError(RuntimeError):
    """Raised when Chromium cannot be launched."""


class AccessBlockedError(RuntimeError):
    """Raised when the target site blocks access (e.g., 403/429/CAPTCHA)."""


@asynccontextmanager
async def get_browser_page(headless: bool = True) -> AsyncIterator[Page]:
    """Launch headless Chromium, yield a configured Page, and guarantee cleanup."""
    playwright = None
    browser: Browser | None = None
    context: BrowserContext | None = None
    page: Page | None = None

    try:
        playwright = await async_playwright().start()
        try:
            browser = await playwright.chromium.launch(
                headless=headless,
                args=["--disable-blink-features=AutomationControlled"],
            )
        except Exception as exc:
            logger.exception("Failed to launch Chromium browser: %s", exc)
            raise BrowserLaunchError(
                "Unable to launch headless Chromium. Ensure 'playwright install chromium' has been run."
            ) from exc

        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=DEFAULT_USER_AGENT,
        )
        page = await context.new_page()
        page.set_default_timeout(DEFAULT_TIMEOUT_MS)
        page.set_default_navigation_timeout(DEFAULT_TIMEOUT_MS)
        yield page
    finally:
        if page is not None:
            try:
                await page.close()
            except Exception:
                pass
        if context is not None:
            try:
                await context.close()
            except Exception:
                pass
        if browser is not None:
            try:
                await browser.close()
            except Exception:
                pass
        if playwright is not None:
            try:
                await playwright.stop()
            except Exception:
                pass


async def _check_access_blocked(page: Page, status: int | None) -> None:
    """Detect HTTP or CAPTCHA/bot blocks without attempting to bypass them."""
    if status in (403, 429):
        raise AccessBlockedError(
            f"Access blocked by target website (HTTP {status}) at {page.url}."
        )

    title = (await page.title()).lower()
    if any(marker in title for marker in ("just a moment", "attention required", "access denied")):
        raise AccessBlockedError(
            f"Access appears gated by anti-bot protection ('{title}') at {page.url}."
        )


async def navigate_with_retry(
    page: Page,
    url: str,
    wait_selector: str | None = None,
    max_retries: int = 3,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
) -> None:
    """Navigate to a URL with retries for transient network or timeout failures."""
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            logger.info("Navigating to %s (attempt %d/%d)", url, attempt, max_retries)
            response = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            status = response.status if response else None
            await _check_access_blocked(page, status)

            if response and status and status >= 400:
                raise PlaywrightError(f"Unexpected HTTP status {status} for {url}")

            if wait_selector:
                await page.locator(wait_selector).first.wait_for(
                    state="attached", timeout=timeout_ms
                )

            try:
                await page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeoutError:
                logger.debug("Networkidle timeout reached for %s; continuing with DOM.", url)

            return
        except AccessBlockedError:
            raise
        except (PlaywrightTimeoutError, PlaywrightError) as exc:
            last_error = exc
            logger.warning(
                "Navigation attempt %d/%d failed for %s: %s",
                attempt,
                max_retries,
                url,
                exc,
            )

    raise RuntimeError(f"Failed to load {url} after {max_retries} attempts: {last_error}")


async def auto_scroll_and_load_more(
    page: Page,
    item_selector: str,
    max_scroll_rounds: int = 25,
) -> None:
    """Scroll incrementally and click Load More buttons if present until items stabilize."""
    load_more_selectors = [
        "button:has-text('Load More')",
        "a:has-text('Load More')",
        ".load-more a",
        ".load-more button",
        ".vc_pageable-load-more-btn a",
        ".e-load-more-anchor",
    ]

    previous_count = await page.locator(item_selector).count()
    stable_rounds = 0

    for _ in range(max_scroll_rounds):
        # Scroll to bottom in steps to trigger lazy-loaded elements
        await page.evaluate(
            """async () => {
                const step = Math.max(400, Math.floor(window.innerHeight * 0.8));
                for (let y = 0; y <= document.body.scrollHeight; y += step) {
                    window.scrollTo(0, y);
                    await new Promise(r => setTimeout(r, 80));
                }
                window.scrollTo(0, document.body.scrollHeight);
            }"""
        )

        clicked_load_more = False
        for selector in load_more_selectors:
            btn = page.locator(selector).first
            if await btn.count() > 0 and await btn.is_visible():
                try:
                    await btn.scroll_into_view_if_needed()
                    await btn.click(timeout=5000)
                    clicked_load_more = True
                    logger.info("Clicked Load More control (%s)", selector)
                    await page.wait_for_load_state("networkidle", timeout=10000)
                    break
                except PlaywrightError:
                    continue

        if not clicked_load_more:
            try:
                await page.wait_for_load_state("networkidle", timeout=2000)
            except PlaywrightTimeoutError:
                pass

        current_count = await page.locator(item_selector).count()
        if current_count > previous_count:
            previous_count = current_count
            stable_rounds = 0
        else:
            stable_rounds += 1
            if stable_rounds >= 2 and not clicked_load_more:
                break

    # Return to top after scrolling
    await page.evaluate("window.scrollTo(0, 0)")
