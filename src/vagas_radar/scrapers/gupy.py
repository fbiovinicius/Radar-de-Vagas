"""Scraper para páginas de carreiras hospedadas na Gupy via __NEXT_DATA__."""

import json
import logging

import httpx
from bs4 import BeautifulSoup

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

# Subdomínios ativos de empresas/institutos com presença em Manaus e/ou remoto
DEFAULT_GUPY_SUBDOMAINS: tuple[str, ...] = (
    "institutoeldorado",
    "bemol",
    "sidi",
    "positivo",
    "ambevtech",
    "globo",
    "vivo",
    "localiza",
    "sicredi",
)


def _format_workplace(workplace: dict | None) -> tuple[str, list[str]]:
    """Extrai localização formatada e tags de modalidade a partir do objeto workplace."""
    if not isinstance(workplace, dict):
        return "", []

    address = workplace.get("address") or {}
    city = str(address.get("city") or "").strip()
    state = str(address.get("stateShortName") or address.get("state") or "").strip()
    workplace_type = str(workplace.get("workplaceType") or "").strip().lower()

    parts = [part for part in (city, state) if part]
    city_state = " - ".join(parts)

    tags: list[str] = []
    if workplace_type == "remote":
        tags.append("remoto")
        location = f"Remoto ({city_state})" if city_state else "Remoto"
    elif workplace_type == "hybrid":
        tags.append("hibrido")
        location = f"Híbrido ({city_state})" if city_state else "Híbrido"
    elif workplace_type == "on-site":
        tags.append("presencial")
        location = city_state or "Presencial"
    else:
        location = city_state

    return location, tags


class GupyScraper(BaseScraper):
    """Coleta vagas diretamente das páginas de carreiras Gupy (Next.js __NEXT_DATA__)."""

    source_name = "gupy"

    def __init__(
        self,
        subdomains: tuple[str, ...] = DEFAULT_GUPY_SUBDOMAINS,
        timeout: float = 15.0,
    ) -> None:
        self.subdomains = subdomains
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta cada portal Gupy configurado e extrai as vagas em aberto."""
        jobs: list[JobOpportunity] = []
        headers = {
            "Accept": "text/html,application/xhtml+xml",
            "User-Agent": "Mozilla/5.0 (compatible; vagas-radar/0.1.0)",
        }

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for subdomain in self.subdomains:
                base_url = f"https://{subdomain}.gupy.io/"
                try:
                    response = client.get(base_url)
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    logger.warning("Falha ao consultar portal Gupy '%s': %s", subdomain, exc)
                    continue

                jobs.extend(self.parse_portal_html(response.text, subdomain))

        return jobs

    def parse_portal_html(self, html: str, subdomain: str) -> list[JobOpportunity]:
        """Extrai e normaliza as vagas embutidas no script __NEXT_DATA__ da página."""
        soup = BeautifulSoup(html, "html.parser")
        script = soup.find("script", id="__NEXT_DATA__")
        if script is None or not script.string:
            logger.warning("Portal Gupy '%s' não retornou __NEXT_DATA__.", subdomain)
            return []

        try:
            payload = json.loads(script.string)
        except json.JSONDecodeError as exc:
            logger.warning("JSON inválido em __NEXT_DATA__ do portal '%s': %s", subdomain, exc)
            return []

        page_props = payload.get("props", {}).get("pageProps", {})
        career_page = page_props.get("careerPage") or {}
        company_name = str(career_page.get("name") or subdomain).strip()
        raw_jobs = page_props.get("jobs") or []

        jobs: list[JobOpportunity] = []
        for item in raw_jobs:
            if not isinstance(item, dict):
                continue

            job_id = str(item.get("id") or "").strip()
            title = str(item.get("title") or "").strip()
            if not job_id or not title:
                continue

            location, tags = _format_workplace(item.get("workplace"))
            job_type = str(item.get("type") or "").strip()
            department = str(item.get("department") or "").strip()

            if job_type == "vacancy_type_internship":
                tags.append("estagio")
            elif job_type:
                tags.append(job_type)
            if department:
                tags.append(department)

            jobs.append(
                JobOpportunity(
                    external_id=f"{subdomain}:{job_id}",
                    source=self.source_name,
                    title=title,
                    company=company_name,
                    url=f"https://{subdomain}.gupy.io/jobs/{job_id}",
                    location=location,
                    description=f"Departamento: {department}" if department else "",
                    tags=tags,
                )
            )

        return jobs
