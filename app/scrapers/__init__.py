"""Scrapers package."""

from app.scrapers.app_scraper import APP_PORTFOLIO_URL, scrape_app_projects
from app.scrapers.website_scraper import WEBSITE_PORTFOLIO_URL, scrape_website_projects

__all__ = [
    "WEBSITE_PORTFOLIO_URL",
    "APP_PORTFOLIO_URL",
    "scrape_website_projects",
    "scrape_app_projects",
]
