"""JSON persistence utilities with UTF-8 encoding and atomic writes."""

import json
import os
from pathlib import Path
from typing import Any

from app.models.project import AllProjectsData, AppProject, ProjectsSummary, WebsiteProject
from app.utils.logger import get_logger

logger = get_logger("json_handler")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))

WEBSITE_PROJECTS_FILE = DATA_DIR / "website_projects.json"
APP_PROJECTS_FILE = DATA_DIR / "app_projects.json"
ALL_PROJECTS_FILE = DATA_DIR / "all_projects.json"


def ensure_data_dir() -> Path:
    """Create the data/ directory if it does not already exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def save_json(filepath: Path, payload: Any) -> Path:
    """Write JSON data atomically using UTF-8, indent=4, and ensure_ascii=False."""
    ensure_data_dir()
    filepath.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = filepath.with_suffix(f"{filepath.suffix}.tmp")

    try:
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=4, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp_path, filepath)
        logger.info("Saved JSON file: %s", filepath)
        return filepath
    except OSError as exc:
        logger.exception("Failed to write JSON file %s: %s", filepath, exc)
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise RuntimeError(f"Failed to save JSON file '{filepath}': {exc}") from exc


def load_json(filepath: Path) -> Any:
    """Read and parse a JSON file with UTF-8 encoding."""
    if not filepath.exists():
        raise FileNotFoundError(f"JSON file not found: {filepath}")

    try:
        with filepath.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except json.JSONDecodeError as exc:
        logger.exception("Invalid JSON in %s: %s", filepath, exc)
        raise ValueError(f"Corrupted JSON file '{filepath}': {exc}") from exc
    except OSError as exc:
        logger.exception("Failed to read JSON file %s: %s", filepath, exc)
        raise RuntimeError(f"Failed to read JSON file '{filepath}': {exc}") from exc


def save_website_projects(projects: list[WebsiteProject]) -> Path:
    """Persist website projects list to data/website_projects.json."""
    data = [p.model_dump() for p in projects]
    return save_json(WEBSITE_PROJECTS_FILE, data)


def save_app_projects(projects: list[AppProject]) -> Path:
    """Persist app projects list to data/app_projects.json."""
    data = [p.model_dump() for p in projects]
    return save_json(APP_PROJECTS_FILE, data)


def save_all_projects(
    website_projects: list[WebsiteProject],
    app_projects: list[AppProject],
) -> AllProjectsData:
    """Build and persist the combined payload to data/all_projects.json."""
    summary = ProjectsSummary(
        total_website_projects=len(website_projects),
        total_app_projects=len(app_projects),
        total_projects=len(website_projects) + len(app_projects),
    )
    combined = AllProjectsData(
        website_projects=website_projects,
        app_projects=app_projects,
        summary=summary,
    )
    save_json(ALL_PROJECTS_FILE, combined.model_dump())
    return combined
