"""Scraper for Optiinfo App Projects (https://www.optiinfo.com/app-portfolio/)."""

import os
from playwright.async_api import Page

from app.models.project import AppProject
from app.utils.browser import (
    auto_scroll_and_load_more,
    get_browser_page,
    navigate_with_retry,
)
from app.utils.cleaner import normalize_text
from app.utils.logger import get_logger

logger = get_logger("app_scraper")

APP_PORTFOLIO_URL = os.getenv(
    "APP_PORTFOLIO_URL", "https://www.optiinfo.com/app-portfolio/"
)

CARD_SELECTOR = "article .entry-content .wpb_column"
NEXT_PAGE_SELECTORS = (
    ".pagination a.next",
    ".page-numbers a.next",
    ".nav-links a.next",
    "a.next.page-numbers",
)


async def _extract_apps_from_page(page: Page) -> list[dict]:
    """Extract raw app project dictionaries from the currently loaded DOM."""
    return await page.evaluate(
        """(selector) => {
            const cols = Array.from(document.querySelectorAll(selector));
            return cols.map((col) => {
                const titleEl = col.querySelector('.wpb_text_column h4') || col.querySelector('h4');
                const catEl = col.querySelector('.category, [class*="cat"]');
                return {
                    project_name: titleEl ? titleEl.textContent : null,
                    project_category: catEl ? catEl.textContent : null,
                };
            });
        }""",
        CARD_SELECTOR,
    )


async def _find_next_page_url(page: Page) -> str | None:
    """Check if a pagination 'next' link exists and return its href if visible."""
    for selector in NEXT_PAGE_SELECTORS:
        locator = page.locator(selector).first
        if await locator.count() > 0 and await locator.is_visible():
            href = await locator.get_attribute("href")
            if href and not href.strip().startswith("#"):
                return href.strip()
    return None


def _clean_and_deduplicate(raw_items: list[dict]) -> list[AppProject]:
    """Normalize text, drop empty names, preserve null categories, and deduplicate."""
    seen: set[str] = set()
    projects: list[AppProject] = []

    for item in raw_items:
        name = normalize_text(item.get("project_name"))
        if not name:
            continue

        category = normalize_text(item.get("project_category"))

        dedup_key = name.casefold()
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        projects.append(
            AppProject(
                project_name=name,
                project_category=category,
            )
        )

    return projects


async def scrape_app_projects(
    url: str = APP_PORTFOLIO_URL,
    headless: bool = True,
) -> list[AppProject]:
    """Scrape all app portfolio projects from Optiinfo using headless Chromium."""
    logger.info("Starting app projects scrape from %s", url)
    raw_items: list[dict] = []
    visited_urls: set[str] = set()
    current_url: str | None = url

    async with get_browser_page(headless=headless) as page:
        while current_url and current_url not in visited_urls:
            visited_urls.add(current_url)
            await navigate_with_retry(page, current_url, wait_selector=CARD_SELECTOR)
            await auto_scroll_and_load_more(page, item_selector=CARD_SELECTOR)

            page_items = await _extract_apps_from_page(page)
            logger.info("Extracted %d raw app cards from %s", len(page_items), page.url)
            raw_items.extend(page_items)

            next_url = await _find_next_page_url(page)
            current_url = next_url if next_url and next_url not in visited_urls else None

    projects = _clean_and_deduplicate(raw_items)
    logger.info(
        "Completed app projects scrape: %d unique valid projects (from %d raw cards)",
        len(projects),
        len(raw_items),
    )
    return projects
