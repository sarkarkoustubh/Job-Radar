"""Data shapes shared by the job connectors, the search service and the API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class JobItem(BaseModel):
    """One job opening, in the same shape whatever site it came from."""

    source: str  # platform (greenhouse, lever, ..., feed, notices, remotive, un, ...) or job board (adzuna, jooble, google)
    external_id: str  # unique within the source
    title: str
    company: str = ""
    location: str = ""
    is_remote: bool | None = None
    employment_type: str | None = None
    department: str | None = None
    experience_level: str | None = None
    salary: str | None = None
    url: str
    description: str | None = None  # plain text; None means "fetch it when the job is opened"
    detail_ref: str | None = None  # where to fetch the full description from, when it is not in the list
    posted_at: str | None = None  # YYYY-MM-DD
    apply_by: str | None = None  # YYYY-MM-DD, the last date to apply (government posts usually give one)
    apply_url: str | None = None  # where the job board says to apply (often the employer's own page)


class SourceSpec(BaseModel):
    """Where a company's jobs come from: a hiring platform and its board identifiers."""

    platform: str
    params: dict[str, str] = Field(default_factory=dict)

    @property
    def key(self) -> str:
        """A stable identity for the source, used to avoid adding the same company twice."""
        return self.platform + ":" + "|".join(f"{k}={self.params[k]}" for k in sorted(self.params)).lower()


class Query(BaseModel):
    """What the user is looking for. Sites with a search box are searched with it; others are filtered locally."""

    keywords: str = ""
    location: str = ""

    @property
    def cache_key(self) -> str:
        return f"{self.keywords.strip().lower()}|{self.location.strip().lower()}"


class FetchResult(BaseModel):
    """What a connector returned for one company or job board."""

    items: list[JobItem] = Field(default_factory=list)
    complete: bool = True  # True when this is the full list of open jobs (closed jobs can then be removed)
    error: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
