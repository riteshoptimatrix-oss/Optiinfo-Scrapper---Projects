"""Pydantic schemas for Optiinfo portfolio projects."""

from typing import Optional

from pydantic import BaseModel, Field


class WebsiteProject(BaseModel):
    """Schema for a website portfolio project."""

    project_name: str = Field(..., min_length=1, description="Name of the website project")
    project_site: Optional[str] = Field(
        default=None, description="External URL of the project website"
    )
    project_category: Optional[str] = Field(
        default=None, description="Category of the website project"
    )


class AppProject(BaseModel):
    """Schema for a mobile app portfolio project (no project_site field)."""

    project_name: str = Field(..., min_length=1, description="Name of the app project")
    project_category: Optional[str] = Field(
        default=None, description="Category of the app project"
    )


class ProjectsSummary(BaseModel):
    """Summary counts for all scraped projects."""

    total_website_projects: int = Field(..., ge=0)
    total_app_projects: int = Field(..., ge=0)
    total_projects: int = Field(..., ge=0)


class AllProjectsData(BaseModel):
    """Combined payload stored in data/all_projects.json."""

    website_projects: list[WebsiteProject] = Field(default_factory=list)
    app_projects: list[AppProject] = Field(default_factory=list)
    summary: ProjectsSummary
