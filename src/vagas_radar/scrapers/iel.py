"""Scraper para o portal IEL Carreiras (foco em Amazonas/Manaus e Remoto)."""

import logging
import re
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

IEL_BASE_URL = "https://carreiras.iel.org.br"
DEFAULT_IEL_URLS: tuple[str, ...] = (
    "https://carreiras.iel.org.br/AM",
    "https://carreiras.iel.org.br/",
)

VAGA_ID_RE = re.compile(r"/vaga/[^/]+/(\d+)/")
STIPEND_RE = re.compile(r"R\$\s*[\d.,]+")


class IelScraper(BaseScraper):
    """Coleta oportunidades de estágio e vagas publicadas no portal IEL Carreiras."""

    source_name = "iel"

    def __init__(
        self,
        urls: tuple[str, ...] = DEFAULT_IEL_URLS,
        timeout: float = 15.0,
    ) -> None:
        self.urls = urls
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta as páginas configuradas do IEL Carreiras e extrai os cards de vaga."""
        jobs: list[JobOpportunity] = []
        seen_urls: set[str] = set()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
        }

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for url in self.urls:
                try:
                    response = client.get(url)
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    logger.warning("Falha ao consultar IEL (%s): %s", url, exc)
                    continue

                for job in self.parse_html(response.text, base_url=IEL_BASE_URL):
                    if job.url not in seen_urls:
                        seen_urls.add(job.url)
                        jobs.append(job)

        return jobs

    def parse_html(self, html: str, base_url: str = IEL_BASE_URL) -> list[JobOpportunity]:
        """Extrai vagas dos cards `a[href*='/vaga/']` do portal IEL Carreiras."""
        soup = BeautifulSoup(html, "html.parser")
        extracted: list[JobOpportunity] = []
        seen_hrefs: set[str] = set()

        for anchor in soup.select("a[href]"):
            href = str(anchor.get("href") or "").strip()
            if "/vaga/" not in href or href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            parts = [
                " ".join(text.split())
                for text in anchor.stripped_strings
                if text.strip() and text.strip() != "Quero esta vaga"
            ]
            if len(parts) < 3:
                continue

            vaga_type = parts[0]
            # Layout típico: [tipo, data, título, empresa, cidade, '/', UF, modalidade, bolsa?]
            title = parts[2] if len(parts) > 2 else parts[0]
            company = parts[3] if len(parts) > 3 else "IEL"

            joined = " ".join(parts)
            stipend_match = STIPEND_RE.search(joined)
            stipend = stipend_match.group(0) if stipend_match else None

            # Extrai cidade/UF e modalidade presentes no restante dos tokens
            location_tokens = [
                token
                for token in parts[4:]
                if token != "/" and not STIPEND_RE.search(token)
            ]
            location = " - ".join(location_tokens) if location_tokens else ""

            id_match = VAGA_ID_RE.search(href)
            external_id = id_match.group(1) if id_match else ""
            full_url = urljoin(base_url, href)

            tags = [vaga_type.lower()] if vaga_type else []
            if "/AM/vaga/" in href and "manaus" not in location.lower() and "am" not in location.lower():
                location = f"{location} - AM".strip(" -")

            extracted.append(
                JobOpportunity(
                    external_id=external_id,
                    source=self.source_name,
                    title=title,
                    company=company,
                    url=full_url,
                    location=location,
                    description=f"{vaga_type} | {joined}",
                    tags=tags,
                    stipend=stipend,
                )
            )

        return extracted
