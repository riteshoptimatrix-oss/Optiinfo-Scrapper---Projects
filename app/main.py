"""FastAPI application entrypoint for the Optiinfo Portfolio Scraper."""

from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from app.routes.scraper import router as scraper_router
from app.utils.json_handler import ensure_data_dir
from app.utils.logger import get_logger, setup_logging

load_dotenv()
setup_logging()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Ensure required directories exist on API startup."""
    ensure_data_dir()
    logger.info("Optiinfo Portfolio Scraper API started.")
    yield
    logger.info("Optiinfo Portfolio Scraper API shutting down.")


app = FastAPI(
    title="Optiinfo Portfolio Scraper API",
    description=(
        "Automated Playwright + FastAPI backend for scraping and serving "
        "Optiinfo website and mobile app portfolio projects."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(scraper_router)
