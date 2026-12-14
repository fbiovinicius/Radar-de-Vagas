"""Interface base (padrão Adapter) para todos os scrapers de vagas."""

from abc import ABC, abstractmethod

from vagas_radar.models.job import JobOpportunity


class BaseScraper(ABC):
    """Contrato padrão que todo coletor de job board deve implementar."""

    source_name: str = "base"

    @abstractmethod
    def fetch_jobs(self) -> list[JobOpportunity]:
        """Coleta e retorna uma lista normalizada de oportunidades de vaga."""
        raise NotImplementedError
