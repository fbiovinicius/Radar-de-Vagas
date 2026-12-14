"""Scraper para a Vitrine pública de Processos Seletivos do CIEE."""

import logging

import httpx

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

CIEE_ENDPOINTS: tuple[tuple[str, str], ...] = (
    ("publico", "https://api-pp.ciee.org.br/api/editais/vitrine"),
    ("privado", "https://api-solucoes-especiais.ciee.org.br/api/editais/vitrine"),
)


def _format_ciee_locations(item: dict) -> str:
    """Monta texto de localização priorizando Manaus/AM quando listado no edital."""
    locais = item.get("locaisEstagio") or []
    formatted: list[str] = []
    for loc in locais:
        if not isinstance(loc, dict):
            continue
        city = str(loc.get("cidade") or "").strip().title()
        uf = str(loc.get("uf") or "").strip().upper()
        if city and uf:
            label = f"{city} - {uf}"
            if label not in formatted:
                formatted.append(label)
        elif uf and uf not in formatted:
            formatted.append(uf)

    # Prioriza Manaus/AM na frente para ficar visível na listagem
    formatted.sort(key=lambda text: (0 if "manaus" in text.lower() else 1, text))
    if formatted:
        return ", ".join(formatted[:4])
    return ""


class CieeScraper(BaseScraper):
    """Coleta editais e processos de estágio abertos no CIEE (foco em AM / Manaus)."""

    source_name = "ciee"

    def __init__(
        self,
        target_uf: str = "AM",
        page_size: int = 30,
        endpoints: tuple[tuple[str, str], ...] = CIEE_ENDPOINTS,
        timeout: float = 15.0,
    ) -> None:
        self.target_uf = target_uf.upper()
        self.page_size = page_size
        self.endpoints = endpoints
        self.timeout = timeout

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Consulta as vitrines públicas (pública e privada) do CIEE para o estado alvo."""
        jobs: list[JobOpportunity] = []
        seen_ids: set[str] = set()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        body = {"uf": self.target_uf, "status": "ABERTO"}
        params = {"size": self.page_size, "page": 0}

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for category, endpoint in self.endpoints:
                try:
                    response = client.post(endpoint, params=params, json=body)
                    response.raise_for_status()
                    payload = response.json()
                except (httpx.HTTPError, ValueError) as exc:
                    logger.warning("Falha ao consultar CIEE (%s): %s", category, exc)
                    continue

                items = payload.get("content", []) if isinstance(payload, dict) else []
                for item in items:
                    if not isinstance(item, dict) or not item.get("ativo", True):
                        continue

                    edital_id = str(item.get("id") or "").strip()
                    if not edital_id:
                        continue

                    unique_key = f"{category}:{edital_id}"
                    if unique_key in seen_ids:
                        continue
                    seen_ids.add(unique_key)

                    orgao = item.get("orgao") or {}
                    company = str(orgao.get("nome") or "CIEE").strip()
                    identificacao = str(item.get("identificacao") or "Processo Seletivo").strip()
                    title = f"{company} — {identificacao}" if identificacao else company

                    location = _format_ciee_locations(item)
                    url = (
                        f"https://pp.ciee.org.br/vitrine/{edital_id}/detalhe"
                        if category == "publico"
                        else f"https://solucoes.ciee.org.br/vitrine/{edital_id}/detalhe"
                    )

                    # Extrai prazo de inscrição quando disponível
                    deadlines = [
                        str(crono.get("dataFim"))[:10]
                        for crono in (item.get("cronogramas") or [])
                        if isinstance(crono, dict)
                        and crono.get("tipoFase") == "INSCRICAO"
                        and crono.get("dataFim")
                    ]
                    desc_parts = [f"Processo CIEE ({category})", identificacao, f"Local: {location}"]
                    if deadlines:
                        desc_parts.append(f"Inscrições até: {deadlines[0]}")

                    jobs.append(
                        JobOpportunity(
                            external_id=unique_key,
                            source=self.source_name,
                            title=title[:240],
                            company=company,
                            url=url,
                            location=location,
                            description=" | ".join(desc_parts),
                            tags=["ciee", category, "estagio"],
                        )
                    )

        return jobs
