"""Scraper HTML configurável para páginas de carreiras e portais locais de Manaus/AM."""

import logging
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

TECH_OR_INTERNSHIP_KEYWORDS: tuple[str, ...] = (
    "estagio",
    "estágio",
    "estagiario",
    "estagiário",
    "intern",
    "bolsista",
    "python",
    "java",
    "desenvolvedor",
    "developer",
    "software",
    "dados",
    "qa",
    "ti",
    "tecnologia",
    "sistemas",
)


@dataclass(frozen=True)
class LocalBoardTarget:
    """Configuração de uma página HTML local a ser monitorada."""

    company: str
    url: str
    link_selector: str = "a[href]"
    default_location: str = "Manaus - AM"


DEFAULT_LOCAL_TARGETS: tuple[LocalBoardTarget, ...] = (
    LocalBoardTarget(
        company="IEL-AM",
        url="https://www.fieam.org.br/iel/estagio/",
        default_location="Manaus - AM",
    ),
)


class ManausLocalScraper(BaseScraper):
    """Monitora portais regionais de estágio e páginas de carreiras de Manaus/AM."""

    source_name = "manaus_local"

    def __init__(
        self,
        targets: tuple[LocalBoardTarget, ...] = DEFAULT_LOCAL_TARGETS,
        timeout: float = 15.0,
    ) -> None:
        self.targets = targets
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Coleta links de vagas em HTML com BeautifulSoup4, isolando falhas por site."""
        jobs: list[JobOpportunity] = []
        headers = {"User-Agent": "Mozilla/5.0 (compatible; vagas-radar/0.1.0)"}

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for target in self.targets:
                try:
                    response = client.get(target.url)
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    logger.warning("Falha ao acessar fonte local %s (%s): %s", target.company, target.url, exc)
                    continue

                jobs.extend(self.parse_html(response.text, target))

        return jobs

    def parse_html(self, html: str, target: LocalBoardTarget) -> list[JobOpportunity]:
        """Extrai oportunidades relevantes do HTML de um portal local."""
        soup = BeautifulSoup(html, "html.parser")
        extracted: list[JobOpportunity] = []
        seen_urls: set[str] = set()

        for anchor in soup.select(target.link_selector):
            text = " ".join(anchor.get_text(" ", strip=True).split())
            href = str(anchor.get("href") or "").strip()
            if not text or len(text) < 8 or not href or href.startswith("#"):
                continue

            lower_text = text.lower()
            if not any(keyword in lower_text for keyword in TECH_OR_INTERNSHIP_KEYWORDS):
                continue

            full_url = urljoin(target.url, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            extracted.append(
                JobOpportunity(
                    external_id="",
                    source=self.source_name,
                    title=text[:240],
                    company=target.company,
                    url=full_url,
                    location=target.default_location,
                    description=text,
                    tags=["manaus", "local"],
                )
            )

        return extracted
