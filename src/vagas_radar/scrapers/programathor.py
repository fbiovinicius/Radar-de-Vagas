"""Scraper para o portal Programathor (vagas tech Remotas e em Manaus)."""

import logging
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

PROGRAMATHOR_BASE_URL = "https://programathor.com.br"
DEFAULT_CITY_SLUGS: tuple[str, ...] = ("remoto", "manaus")


class ProgramathorScraper(BaseScraper):
    """Coleta vagas de tecnologia listadas no Programathor para Remoto e Manaus."""

    source_name = "programathor"

    def __init__(
        self,
        city_slugs: tuple[str, ...] = DEFAULT_CITY_SLUGS,
        timeout: float = 15.0,
    ) -> None:
        self.city_slugs = city_slugs
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta as listagens do Programathor por cidade/modalidade."""
        jobs: list[JobOpportunity] = []
        seen_urls: set[str] = set()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
        }

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for slug in self.city_slugs:
                url = f"{PROGRAMATHOR_BASE_URL}/jobs-city/{slug}"
                try:
                    response = client.get(url)
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    logger.warning("Falha ao consultar Programathor (%s): %s", slug, exc)
                    continue

                default_location = "Remoto" if slug == "remoto" else "Manaus - AM"
                for job in self.parse_html(response.text, default_location=default_location):
                    if job.url not in seen_urls:
                        seen_urls.add(job.url)
                        jobs.append(job)

        return jobs

    def parse_html(self, html: str, default_location: str = "Remoto") -> list[JobOpportunity]:
        """Extrai cards `.cell-list` da página HTML do Programathor."""
        soup = BeautifulSoup(html, "html.parser")
        extracted: list[JobOpportunity] = []

        for card in soup.select(".cell-list"):
            link = card.find("a", href=True)
            if not link:
                continue

            href = str(link["href"]).strip()
            if "/jobs/" not in href:
                continue

            title_el = card.find("h3")
            title = title_el.get_text(" ", strip=True) if title_el else ""
            if not title:
                continue

            # Remove rótulo visual "NOVO" ou similar se colado no título
            title = title.replace("NOVO", "").strip()

            full_text = card.get_text(" | ", strip=True)
            spans = [s.get_text(" ", strip=True) for s in card.select(".cell-list-content-icon span")]
            company = spans[0] if spans else "Empresa via Programathor"
            location = spans[1] if len(spans) > 1 else default_location
            tags = [tag.get_text(" ", strip=True) for tag in card.select(".tag-list")]

            full_url = urljoin(PROGRAMATHOR_BASE_URL, href)
            slug_id = href.rstrip("/").split("/")[-1]

            extracted.append(
                JobOpportunity(
                    external_id=slug_id,
                    source=self.source_name,
                    title=title,
                    company=company,
                    url=full_url,
                    location=location,
                    description=full_text,
                    tags=tags,
                )
            )

        return extracted
