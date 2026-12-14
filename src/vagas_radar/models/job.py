"""Schemas Pydantic e enums representando oportunidades de vaga."""

import hashlib
from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class JobLevel(str, Enum):
    """Nível/senioridade identificado para a vaga."""

    INTERNSHIP = "estagio"
    TRAINEE = "trainee"
    JUNIOR = "junior"
    OTHER = "outro"


class WorkMode(str, Enum):
    """Modalidade de trabalho informada na vaga."""

    REMOTE = "remoto"
    HYBRID = "hibrido"
    ONSITE = "presencial"
    UNKNOWN = "nao_informado"


class LocationMatch(str, Enum):
    """Classificação geográfica com foco em Manaus/AM e Remoto Brasil."""

    MANAUS = "manaus"
    REMOTE_BR = "remoto_brasil"
    FAKE_REMOTE = "falso_remoto"
    OTHER = "outro"


class JobOpportunity(BaseModel):
    """Representação normalizada de uma vaga coletada em qualquer fonte."""

    external_id: str
    source: str
    title: str
    company: str
    url: str
    location: str = ""
    description: str = ""
    level: JobLevel = JobLevel.OTHER
    work_mode: WorkMode = WorkMode.UNKNOWN
    location_match: LocationMatch = LocationMatch.OTHER
    tags: list[str] = Field(default_factory=list)
    stipend: str | None = None
    published_at: datetime | None = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def fingerprint(self) -> str:
        """Gera hash SHA-256 determinístico para deduplicação da vaga."""
        if self.external_id.strip():
            raw_key = f"{self.source.strip().lower()}::{self.external_id.strip().lower()}"
        else:
            raw_key = "::".join(
                [
                    self.company.strip().lower(),
                    self.title.strip().lower(),
                    self.url.strip().lower(),
                ]
            )
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
