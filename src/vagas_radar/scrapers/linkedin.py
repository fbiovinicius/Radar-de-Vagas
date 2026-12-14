"""Scraper em modo público (sem login) para a listagem de vagas do LinkedIn."""

import logging
import re
import time
from datetime import datetime

import httpx
from bs4 import BeautifulSoup

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

LINKEDIN_GUEST_SEARCH_URL = (
    "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
)

# 2 consultas enxutas (Manaus + Remoto Brasil) para reduzir risco de rate limit (HTTP 429)
DEFAULT_LINKEDIN_QUERIES: tuple[dict[str, str | int], ...] = (
    {
        "keywords": "estágio",
        "location": "Manaus, Amazonas, Brazil",
        "f_TPR": "r604800",
        "start": 0,
    },
    {
        "keywords": "estágio remoto tecnologia OR desenvolvedor OR dados",
        "location": "Brazil",
        "f_WT": "2",
        "f_TPR": "r604800",
        "start": 0,
    },
)

JOB_ID_FROM_URL_RE = re.compile(r"/view/(?:[^/?#]+-)?(\d+)")
JOB_ID_FROM_URN_RE = re.compile(r"jobPosting:(\d+)")


def _extract_job_id(href: str, entity_urn: str) -> str:
    """Extrai o ID numérico da vaga a partir da URL ou do data-entity-urn."""
    urn_match = JOB_ID_FROM_URN_RE.search(entity_urn)
    if urn_match:
        return urn_match.group(1)
    url_match = JOB_ID_FROM_URL_RE.search(href)
    if url_match:
        return url_match.group(1)
    return ""


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None


class LinkedInPublicScraper(BaseScraper):
    """Coleta links de vagas públicas do LinkedIn sem autenticação (modo guest)."""

    source_name = "linkedin"

    def __init__(
        self,
        queries: tuple[dict[str, str | int], ...] = DEFAULT_LINKEDIN_QUERIES,
        delay_seconds: float = 5.0,
        timeout: float = 15.0,
    ) -> None:
        self.queries = queries
        self.delay_seconds = delay_seconds
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta a busca pública do LinkedIn com pausas e parada graciosa em 429/authwall."""
        jobs: list[JobOpportunity] = []
        seen_ids: set[str] = set()
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        }

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for index, params in enumerate(self.queries):
                if index > 0 and self.delay_seconds > 0:
                    time.sleep(self.delay_seconds)

                try:
                    response = client.get(LINKEDIN_GUEST_SEARCH_URL, params=params)
                except httpx.HTTPError as exc:
                    logger.warning("Erro de rede ao consultar LinkedIn (%s): %s", params, exc)
                    continue

                if response.status_code in {429, 403, 999}:
                    logger.warning(
                        "LinkedIn aplicou rate limit/bloqueio (HTTP %d); encerrando fonte mantendo %d vaga(s) já coletadas.",
                        response.status_code,
                        len(jobs),
                    )
                    break

                if "authwall" in str(response.url).lower() or "/login" in str(response.url).lower():
                    logger.warning(
                        "LinkedIn redirecionou para login/authwall; encerrando fonte mantendo %d vaga(s).",
                        len(jobs),
                    )
                    break

                if response.status_code != 200:
                    logger.warning(
                        "LinkedIn retornou HTTP %d para consulta %s.",
                        response.status_code,
                        params.get("keywords"),
                    )
                    continue

                parsed = self.parse_html(response.text)
                for job in parsed:
                    if job.external_id and job.external_id not in seen_ids:
                        seen_ids.add(job.external_id)
                        jobs.append(job)

        return jobs

    def parse_html(self, html: str) -> list[JobOpportunity]:
        """Extrai cards de vaga da resposta HTML da busca pública do LinkedIn."""
        soup = BeautifulSoup(html, "html.parser")
        extracted: list[JobOpportunity] = []

        for card in soup.select("div.base-card, li"):
            title_el = card.select_one(".base-search-card__title")
            link_el = card.select_one("a.base-card__full-link, a.base-search-card--link")
            if not title_el or not link_el:
                continue

            title = " ".join(title_el.get_text(" ", strip=True).split())
            raw_href = str(link_el.get("href") or "").strip()
            entity_urn = str(card.get("data-entity-urn") or "")
            job_id = _extract_job_id(raw_href, entity_urn)
            if not title or not job_id:
                continue

            company_el = card.select_one(".base-search-card__subtitle")
            company = (
                " ".join(company_el.get_text(" ", strip=True).split())
                if company_el
                else "Empresa via LinkedIn"
            )

            location_el = card.select_one(".job-search-card__location")
            location = (
                " ".join(location_el.get_text(" ", strip=True).split())
                if location_el
                else ""
            )

            time_el = card.select_one("time")
            published_at = _parse_datetime(time_el.get("datetime") if time_el else None)

            clean_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
            extracted.append(
                JobOpportunity(
                    external_id=job_id,
                    source=self.source_name,
                    title=title,
                    company=company,
                    url=clean_url,
                    location=location,
                    description="",
                    tags=["linkedin"],
                    published_at=published_at,
                )
            )

        return extracted
