"""Scraper para a API JSON pública da Greenhouse (empresas tech com atuação no Brasil)."""

import html
import logging
import re
from datetime import datetime

import httpx

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

GREENHOUSE_API_BASE = "https://boards-api.greenhouse.io/v1/boards"
HTML_TAG_RE = re.compile(r"<[^>]+>")

DEFAULT_GREENHOUSE_BOARDS: tuple[tuple[str, str], ...] = (
    ("vtex", "VTEX"),
    ("quintoandar", "QuintoAndar"),
    ("brex", "Brex"),
    ("gympass", "Wellhub (Gympass)"),
    ("stone", "Stone"),
)


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    return " ".join(HTML_TAG_RE.sub(" ", unescaped).split())


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None


class GreenhouseScraper(BaseScraper):
    """Coleta vagas via API JSON pública da Greenhouse (sem autenticação)."""

    source_name = "greenhouse"

    def __init__(
        self,
        boards: tuple[tuple[str, str], ...] = DEFAULT_GREENHOUSE_BOARDS,
        timeout: float = 15.0,
    ) -> None:
        self.boards = boards
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta cada board público da Greenhouse e normaliza as vagas."""
        jobs: list[JobOpportunity] = []
        headers = {
            "Accept": "application/json",
            "User-Agent": "vagas-radar/0.1.0",
        }

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for slug, company_name in self.boards:
                url = f"{GREENHOUSE_API_BASE}/{slug}/jobs"
                try:
                    response = client.get(url, params={"content": "true"})
                    response.raise_for_status()
                    payload = response.json()
                except (httpx.HTTPError, ValueError) as exc:
                    logger.warning("Falha ao consultar Greenhouse '%s': %s", slug, exc)
                    continue

                raw_jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
                for item in raw_jobs:
                    if not isinstance(item, dict):
                        continue

                    job_id = str(item.get("id") or "").strip()
                    title = str(item.get("title") or "").strip()
                    job_url = str(item.get("absolute_url") or "").strip()
                    if not job_id or not title or not job_url:
                        continue

                    loc_obj = item.get("location") or {}
                    location = str(loc_obj.get("name") or "").strip()
                    content = _strip_html(str(item.get("content") or ""))

                    departments = [
                        str(dep.get("name") or "").strip()
                        for dep in (item.get("departments") or [])
                        if isinstance(dep, dict) and dep.get("name")
                    ]
                    tags = ["greenhouse", *departments[:4]]

                    jobs.append(
                        JobOpportunity(
                            external_id=f"{slug}:{job_id}",
                            source=self.source_name,
                            title=title,
                            company=company_name,
                            url=job_url,
                            location=location,
                            description=content[:4000],
                            tags=tags,
                            published_at=_parse_datetime(item.get("updated_at")),
                        )
                    )

        return jobs
