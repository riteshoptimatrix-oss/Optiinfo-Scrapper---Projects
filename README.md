# Optiinfo Portfolio Scraper

A production-quality, fully automated web scraping and REST API solution built with **Playwright (Async)**, **FastAPI**, **Uvicorn**, and **Pydantic** to extract website and mobile app portfolio projects from Optiinfo in headless Chromium and store them as clean, structured JSON.

## Features

- **Headless Chromium Automation**: Runs completely in the background (`headless=True`) with automatic navigation, retries, scrolling, lazy-load / Load More handling, and guaranteed resource cleanup.
- **Two Dedicated Scrapers**:
  - **Website Projects** (`https://www.optiinfo.com/our-works/`): Extracts `project_name`, `project_site` (external URL only, `null` when unavailable), and `project_category`.
  - **App Projects** (`https://www.optiinfo.com/app-portfolio/`): Extracts `project_name` and `project_category` (`null` when not listed on the page).
- **Data Cleaning & Deduplication**: Normalizes whitespace, preserves Unicode, validates URLs, filters empty names, and removes duplicate records.
- **Atomic JSON Persistence**: Writes UTF-8 JSON (`indent=4`, `ensure_ascii=False`) to `data/website_projects.json`, `data/app_projects.json`, and `data/all_projects.json`.
- **FastAPI Backend**: Exposes endpoints to trigger scraping on demand or serve previously saved JSON data, protected by an `asyncio.Lock` to prevent concurrent write conflicts.
- **Resilient Error Handling & Logging**: Logs all operations to `logs/scraper.log` and console; continues scraping the second source if one fails.

## Technology Stack

- Python 3.11+
- Playwright (Python async API + Chromium)
- FastAPI & Uvicorn
- Pydantic v2
- python-dotenv

## Project Structure

```text
.
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── project.py
│   ├── routes/
│   │   ├── __init__.py
│   │   └── scraper.py
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── app_scraper.py
│   │   └── website_scraper.py
│   └── utils/
│       ├── __init__.py
│       ├── browser.py
│       ├── cleaner.py
│       ├── json_handler.py
│       └── logger.py
├── data/
│   ├── website_projects.json
│   ├── app_projects.json
│   └── all_projects.json
├── logs/
│   └── scraper.log
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── run.py
```

## Installation

1. **Create and activate a virtual environment** (optional if already active):

   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # Linux/macOS:
   source venv/bin/activate
   ```

2. **Install Python dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

3. **Install Playwright Chromium browser**:

   ```bash
   playwright install chromium
   ```

4. **Configure environment variables** (optional):

   Copy `.env.example` to `.env` and adjust settings if needed.

## Usage

### 1. Run Complete Scraper (CLI)

Execute both scrapers and generate all three JSON files in one command:

```bash
python run.py
```

### 2. Start FastAPI Server

```bash
uvicorn app.main:app --reload
```

Interactive Swagger documentation is available at:

- http://127.0.0.1:8000/docs

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Check API health and whether a scrape is currently running |
| `GET` | `/api/scrape/websites` | Scrape website projects, save JSON, and return results |
| `GET` | `/api/scrape/apps` | Scrape app projects, save JSON, and return results |
| `GET` | `/api/scrape/all` | Scrape both portfolios, save all 3 JSON files, and return combined data |
| `GET` | `/api/projects/websites` | Return saved website projects from `data/website_projects.json` |
| `GET` | `/api/projects/apps` | Return saved app projects from `data/app_projects.json` |
| `GET` | `/api/projects/all` | Return combined data from `data/all_projects.json` |

## JSON Output Examples

### `data/website_projects.json`

```json
[
    {
        "project_name": "Kutch Buisness Forum",
        "project_site": "https://www.kutchbusinessforum.in/",
        "project_category": "Corporate Website"
    }
]
```

### `data/app_projects.json`

```json
[
    {
        "project_name": "Parliament of Sierra Leone",
        "project_category": null
    }
]
```

### `data/all_projects.json`

```json
{
    "website_projects": [...],
    "app_projects": [...],
    "summary": {
        "total_website_projects": 124,
        "total_app_projects": 18,
        "total_projects": 142
    }
}
```

## Troubleshooting

- **Chromium fails to launch**: Run `playwright install chromium` inside the active Python environment.
- **Navigation timeouts**: Increase `PLAYWRIGHT_TIMEOUT_MS` in `.env` (default `60000` ms) and verify internet access.
- **409 Conflict on `/api/scrape/*`**: Another scrape is currently in progress; wait for it to finish before starting a new one.
- **404 Not Found on `/api/projects/*`**: Run `python run.py` or call `/api/scrape/all` first to generate the JSON files.
