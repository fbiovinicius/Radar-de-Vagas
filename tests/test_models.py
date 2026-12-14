"""Testes iniciais para os modelos de domínio."""

from vagas_radar.models import JobLevel, JobOpportunity, LocationMatch, WorkMode


def test_job_opportunity_defaults() -> None:
    """Garante os valores padrão dos enums ao instanciar uma vaga."""
    job = JobOpportunity(
        external_id="123",
        source="github_issues",
        title="Estágio em Desenvolvimento Python",
        company="Empresa Exemplo",
        url="https://example.com/vaga/123",
    )

    assert job.level == JobLevel.OTHER
    assert job.work_mode == WorkMode.UNKNOWN
    assert job.location_match == LocationMatch.OTHER
    assert job.tags == []


def test_job_opportunity_fingerprint_is_deterministic() -> None:
    """Garante que o fingerprint SHA-256 seja determinístico e normalize maiúsculas/espaços."""
    job_a = JobOpportunity(
        external_id="ABC-42",
        source="Gupy",
        title="Estágio Backend",
        company="SIDIA",
        url="https://example.com/vagas/42",
    )
    job_b = JobOpportunity(
        external_id=" abc-42 ",
        source="gupy",
        title="Estágio Backend (Atualizado)",
        company="SIDIA",
        url="https://example.com/vagas/42",
    )

    assert len(job_a.fingerprint) == 64
    assert job_a.fingerprint == job_b.fingerprint


def test_job_opportunity_fingerprint_fallback_without_external_id() -> None:
    """Garante geração de fingerprint usando empresa + título + url sem external_id."""
    job = JobOpportunity(
        external_id="",
        source="manaus_local",
        title="Estagiário de TI",
        company="Instituto Local",
        url="https://example.com/manaus/ti",
    )

    assert len(job.fingerprint) == 64
