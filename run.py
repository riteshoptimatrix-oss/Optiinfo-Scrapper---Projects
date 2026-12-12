"""One-command execution script for the Optiinfo Portfolio Scraper."""

import asyncio
import sys

from dotenv import load_dotenv

from app.models.project import AppProject, WebsiteProject
from app.scrapers.app_scraper import APP_PORTFOLIO_URL, scrape_app_projects
from app.scrapers.website_scraper import WEBSITE_PORTFOLIO_URL, scrape_website_projects
from app.utils.json_handler import (
    APP_PROJECTS_FILE,
    ALL_PROJECTS_FILE,
    WEBSITE_PROJECTS_FILE,
    save_all_projects,
    save_app_projects,
    save_website_projects,
)
from app.utils.logger import get_logger, setup_logging


async def main() -> int:
    """Run both portfolio scrapers sequentially, save JSON outputs, and print summary."""
    load_dotenv()
    setup_logging()
    logger = get_logger("runner")

    print("=" * 52)
    print("           OPTIINFO PORTFOLIO SCRAPER")
    print("=" * 52)

    website_projects: list[WebsiteProject] = []
    app_projects: list[AppProject] = []
    website_status = "SUCCESS"
    app_status = "SUCCESS"
    website_error: str | None = None
    app_error: str | None = None

    # [1/2] Website Projects
    print(f"\n[1/2] Scraping Website Projects...\nSource: {WEBSITE_PORTFOLIO_URL}\n")
    try:
        website_projects = await scrape_website_projects(headless=True)
        save_website_projects(website_projects)
    except Exception as exc:
        website_status = "FAILED"
        website_error = str(exc)
        logger.exception("Website projects scraping failed: %s", exc)

    print(f"Status: {website_status}")
    print(f"Projects Extracted: {len(website_projects)}")
    if website_error:
        print(f"Error: {website_error}")

    # [2/2] App Projects
    print(f"\n[2/2] Scraping App Projects...\nSource: {APP_PORTFOLIO_URL}\n")
    try:
        app_projects = await scrape_app_projects(headless=True)
        save_app_projects(app_projects)
    except Exception as exc:
        app_status = "FAILED"
        app_error = str(exc)
        logger.exception("App projects scraping failed: %s", exc)

    print(f"Status: {app_status}")
    print(f"Projects Extracted: {len(app_projects)}")
    if app_error:
        print(f"Error: {app_error}")

    # Generate combined JSON only if at least one scraper succeeded
    overall_status = (
        "COMPLETED"
        if website_status == "SUCCESS" and app_status == "SUCCESS"
        else ("PARTIAL" if website_status == "SUCCESS" or app_status == "SUCCESS" else "FAILED")
    )

    if overall_status != "FAILED":
        combined = save_all_projects(website_projects, app_projects)
        total_web = combined.summary.total_website_projects
        total_app = combined.summary.total_app_projects
        total_all = combined.summary.total_projects
    else:
        total_web = 0
        total_app = 0
        total_all = 0

    print("\n" + "-" * 52)
    print("                   FINAL SUMMARY")
    print("-" * 52)
    print(f"Website Projects: {total_web}")
    print(f"App Projects: {total_app}")
    print(f"Total Projects: {total_all}")
    print("\nGenerated Files:\n")
    if WEBSITE_PROJECTS_FILE.exists():
        print("[+] data/website_projects.json")
    if APP_PROJECTS_FILE.exists():
        print("[+] data/app_projects.json")
    if ALL_PROJECTS_FILE.exists():
        print("[+] data/all_projects.json")
    print("\nBrowser Mode: HEADLESS")
    print(f"Scraping Status: {overall_status}")
    print("=" * 52)

    return 0 if overall_status != "FAILED" else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
