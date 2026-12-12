"""Scraper for Optiinfo Website Projects (https://www.optiinfo.com/our-works/)."""

import os
from playwright.async_api import Page

from app.models.project import WebsiteProject
from app.utils.browser import (
    auto_scroll_and_load_more,
    get_browser_page,
    navigate_with_retry,
)
from app.utils.cleaner import clean_url, normalize_text
from app.utils.logger import get_logger

logger = get_logger("website_scraper")

WEBSITE_PORTFOLIO_URL = os.getenv(
    "WEBSITE_PORTFOLIO_URL", "https://www.optiinfo.com/our-works/"
)

CARD_SELECTOR = ".stm_works_wr .stm_works .item"
NEXT_PAGE_SELECTORS = (
    ".pagination a.next",
    ".page-numbers a.next",
    ".nav-links a.next",
    "a.next.page-numbers",
)


async def _extract_cards_from_page(page: Page, base_url: str) -> list[dict]:
    """Extract raw website project dictionaries from the currently loaded DOM."""
    return await page.evaluate(
        """(selector) => {
            const cards = Array.from(document.querySelectorAll(selector));
            return cards.map((card) => {
                const titleEl = card.querySelector('.info .title a') || card.querySelector('.info .title');
                const catEl = card.querySelector('.info .category a span') || card.querySelector('.info .category');
                const siteEl = card.querySelector('.image .siteLink a') || card.querySelector('.info .title a');

                return {
                    project_name: titleEl ? titleEl.textContent : null,
                    project_site: siteEl ? siteEl.getAttribute('href') : null,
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


def _clean_and_deduplicate(raw_items: list[dict], base_url: str) -> list[WebsiteProject]:
    """Normalize text, validate URLs, drop empty names, and remove duplicates."""
    seen: set[tuple[str, str]] = set()
    projects: list[WebsiteProject] = []

    for item in raw_items:
        name = normalize_text(item.get("project_name"))
        if not name:
            continue

        site = clean_url(item.get("project_site"), base_url)
        category = normalize_text(item.get("project_category"))

        dedup_key = (name.casefold(), (site or "").casefold())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        projects.append(
            WebsiteProject(
                project_name=name,
                project_site=site,
                project_category=category,
            )
        )

    return projects


async def scrape_website_projects(
    url: str = WEBSITE_PORTFOLIO_URL,
    headless: bool = True,
) -> list[WebsiteProject]:
    """Scrape all website portfolio projects from Optiinfo using headless Chromium."""
    logger.info("Starting website projects scrape from %s", url)
    raw_items: list[dict] = []
    visited_urls: set[str] = set()
    current_url: str | None = url

    async with get_browser_page(headless=headless) as page:
        while current_url and current_url not in visited_urls:
            visited_urls.add(current_url)
            await navigate_with_retry(page, current_url, wait_selector=CARD_SELECTOR)
            await auto_scroll_and_load_more(page, item_selector=CARD_SELECTOR)

            page_items = await _extract_cards_from_page(page, page.url)
            logger.info("Extracted %d raw website cards from %s", len(page_items), page.url)
            raw_items.extend(page_items)

            next_url = await _find_next_page_url(page)
            current_url = next_url if next_url and next_url not in visited_urls else None

    projects = _clean_and_deduplicate(raw_items, url)
    logger.info(
        "Completed website projects scrape: %d unique valid projects (from %d raw cards)",
        len(projects),
        len(raw_items),
    )
    return projects
