"""FastAPI endpoints for triggering scrapers and reading saved portfolio JSON data."""

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.models.project import AllProjectsData, AppProject, WebsiteProject
from app.scrapers.app_scraper import scrape_app_projects
from app.scrapers.website_scraper import scrape_website_projects
from app.utils.browser import AccessBlockedError, BrowserLaunchError
from app.utils.json_handler import (
    ALL_PROJECTS_FILE,
    APP_PROJECTS_FILE,
    WEBSITE_PROJECTS_FILE,
    load_json,
    save_all_projects,
    save_app_projects,
    save_website_projects,
)
from app.utils.logger import get_logger

logger = get_logger("api.scraper")

router = APIRouter(prefix="/api", tags=["Portfolio Scraper"])

_scrape_lock = asyncio.Lock()


def _load_existing_websites() -> list[WebsiteProject]:
    if not WEBSITE_PROJECTS_FILE.exists():
        return []
    raw = load_json(WEBSITE_PROJECTS_FILE)
    return [WebsiteProject(**item) for item in raw]


def _load_existing_apps() -> list[AppProject]:
    if not APP_PROJECTS_FILE.exists():
        return []
    raw = load_json(APP_PROJECTS_FILE)
    return [AppProject(**item) for item in raw]


@router.get("/health", summary="Health Check")
async def health_check() -> dict[str, str]:
    """Check whether the FastAPI service is running."""
    return {
        "status": "ok",
        "service": "Optiinfo Portfolio Scraper API",
        "scraping_in_progress": str(_scrape_lock.locked()).lower(),
    }


@router.get(
    "/scrape/websites",
    response_model=list[WebsiteProject],
    summary="Scrape Website Projects",
)
async def trigger_scrape_websites() -> list[WebsiteProject]:
    """Run the website projects scraper, save JSON, and return the extracted results."""
    if _scrape_lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A scraping job is already in progress. Please try again shortly.",
        )

    async with _scrape_lock:
        try:
            projects = await scrape_website_projects(headless=True)
            save_website_projects(projects)
            existing_apps = _load_existing_apps()
            save_all_projects(projects, existing_apps)
            return projects
        except AccessBlockedError as exc:
            logger.error("Website scrape blocked: %s", exc)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except BrowserLaunchError as exc:
            logger.error("Browser launch error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
            ) from exc
        except Exception as exc:
            logger.exception("Website scrape failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to scrape website projects: {exc}",
            ) from exc


@router.get(
    "/scrape/apps",
    response_model=list[AppProject],
    summary="Scrape App Projects",
)
async def trigger_scrape_apps() -> list[AppProject]:
    """Run the app projects scraper, save JSON, and return the extracted results."""
    if _scrape_lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A scraping job is already in progress. Please try again shortly.",
        )

    async with _scrape_lock:
        try:
            projects = await scrape_app_projects(headless=True)
            save_app_projects(projects)
            existing_websites = _load_existing_websites()
            save_all_projects(existing_websites, projects)
            return projects
        except AccessBlockedError as exc:
            logger.error("App scrape blocked: %s", exc)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except BrowserLaunchError as exc:
            logger.error("Browser launch error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
            ) from exc
        except Exception as exc:
            logger.exception("App scrape failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to scrape app projects: {exc}",
            ) from exc


@router.get(
    "/scrape/all",
    response_model=AllProjectsData,
    summary="Scrape All Projects",
)
async def trigger_scrape_all() -> AllProjectsData:
    """Run both website and app scrapers, save all JSON files, and return combined results."""
    if _scrape_lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A scraping job is already in progress. Please try again shortly.",
        )

    async with _scrape_lock:
        website_projects: list[WebsiteProject] = []
        app_projects: list[AppProject] = []
        errors: list[str] = []

        try:
            website_projects = await scrape_website_projects(headless=True)
            save_website_projects(website_projects)
        except Exception as exc:
            logger.exception("Website scrape failed during /scrape/all: %s", exc)
            errors.append(f"website_projects: {exc}")
            website_projects = _load_existing_websites()

        try:
            app_projects = await scrape_app_projects(headless=True)
            save_app_projects(app_projects)
        except Exception as exc:
            logger.exception("App scrape failed during /scrape/all: %s", exc)
            errors.append(f"app_projects: {exc}")
            app_projects = _load_existing_apps()

        if len(errors) == 2:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Both scrapers failed: {'; '.join(errors)}",
            )

        return save_all_projects(website_projects, app_projects)


@router.get(
    "/projects/websites",
    response_model=list[WebsiteProject],
    summary="Get Saved Website Projects",
)
async def get_saved_websites() -> Any:
    """Read and return existing website projects from JSON without scraping."""
    try:
        return load_json(WEBSITE_PROJECTS_FILE)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Website projects JSON not found. Run /api/scrape/websites or python run.py first.",
        ) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc


@router.get(
    "/projects/apps",
    response_model=list[AppProject],
    summary="Get Saved App Projects",
)
async def get_saved_apps() -> Any:
    """Read and return existing app projects from JSON without scraping."""
    try:
        return load_json(APP_PROJECTS_FILE)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="App projects JSON not found. Run /api/scrape/apps or python run.py first.",
        ) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc


@router.get(
    "/projects/all",
    response_model=AllProjectsData,
    summary="Get All Saved Projects",
)
async def get_saved_all() -> Any:
    """Read and return all saved projects from data/all_projects.json without scraping."""
    try:
        return load_json(ALL_PROJECTS_FILE)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Combined projects JSON not found. Run /api/scrape/all or python run.py first.",
        ) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc
