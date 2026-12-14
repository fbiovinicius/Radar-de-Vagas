"""Testes unitários para persistência e deduplicação no repositório SQLAlchemy."""

from pathlib import Path

from vagas_radar.models import JobLevel, JobOpportunity, LocationMatch
from vagas_radar.storage import IncrementalCsvExporter, JobRepository, create_db_engine, init_db


def _make_job(external_id: str, title: str = "Estágio Python") -> JobOpportunity:
    return JobOpportunity(
        external_id=external_id,
        source="gupy",
        title=title,
        company="INDT",
        url=f"https://example.com/jobs/{external_id}",
        location="Manaus - AM",
        level=JobLevel.INTERNSHIP,
        location_match=LocationMatch.MANAUS,
        tags=["python", "manaus"],
    )


def test_save_new_jobs_deduplicates_within_batch_and_across_runs() -> None:
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    repo = JobRepository(engine)

    job1 = _make_job("101")
    job1_dup = _make_job("101", title="Estágio Python (Repetida)")
    job2 = _make_job("102", title="Estágio QA")

    first_insert = repo.save_new_jobs([job1, job1_dup, job2])
    assert len(first_insert) == 2

    second_insert = repo.save_new_jobs([job1, job2, _make_job("103", title="Estágio Dados")])
    assert len(second_insert) == 1
    assert second_insert[0].external_id == "103"


def test_marks_telegram_and_newsletter_flags() -> None:
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    repo = JobRepository(engine)

    job = _make_job("201")
    repo.save_new_jobs([job])

    assert len(repo.get_pending_instant_alerts()) == 1
    assert len(repo.get_pending_newsletter_jobs()) == 1

    repo.mark_telegram_notified([job.fingerprint])
    assert len(repo.get_pending_instant_alerts()) == 0
    assert len(repo.get_pending_newsletter_jobs()) == 1

    repo.mark_newsletter_sent([job.fingerprint])
    assert len(repo.get_pending_newsletter_jobs()) == 0
    assert len(repo.get_recent_sent_newsletter_jobs(days=14)) == 1


def test_incremental_csv_exporter_writes_and_deduplicates_rows(tmp_path: Path) -> None:
    csv_file = tmp_path / "vagas.csv"
    exporter = IncrementalCsvExporter(csv_file)

    job1 = _make_job("301", title="Estágio Python")
    job2 = _make_job("302", title="Estágio Dados")

    assert exporter.append_jobs([job1, job2]) == 2
    # Segunda gravação com duplicata + 1 nova (reabrindo o exportador)
    exporter_reloaded = IncrementalCsvExporter(csv_file)
    assert exporter_reloaded.append_jobs([job1, _make_job("303", title="Estágio QA")]) == 1

    lines = csv_file.read_text(encoding="utf-8-sig").strip().splitlines()
    assert len(lines) == 4  # cabeçalho + 3 vagas únicas
