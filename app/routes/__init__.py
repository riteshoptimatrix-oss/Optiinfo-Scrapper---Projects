"""FastAPI routes package."""

from app.routes.scraper import router as scraper_router

__all__ = ["scraper_router"]
