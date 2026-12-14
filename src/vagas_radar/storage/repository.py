"""Repositório para persistência, deduplicação e consulta de vagas pendentes."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from vagas_radar.models.job import JobLevel, JobOpportunity, LocationMatch, WorkMode
from vagas_radar.storage.database import JobRecord


def _to_record(job: JobOpportunity) -> JobRecord:
    """Converte um schema Pydantic JobOpportunity em registro ORM JobRecord."""
    return JobRecord(
        fingerprint=job.fingerprint,
        external_id=job.external_id,
        source=job.source,
        title=job.title,
        company=job.company,
        url=job.url,
        location=job.location,
        description=job.description,
        level=job.level.value,
        work_mode=job.work_mode.value,
        location_match=job.location_match.value,
        tags_csv=",".join(job.tags),
        stipend=job.stipend,
        published_at=job.published_at,
        discovered_at=job.discovered_at,
    )


def _to_domain(record: JobRecord) -> JobOpportunity:
    """Converte um registro ORM JobRecord de volta para JobOpportunity."""
    tags = [tag for tag in record.tags_csv.split(",") if tag] if record.tags_csv else []
    return JobOpportunity(
        external_id=record.external_id,
        source=record.source,
        title=record.title,
        company=record.company,
        url=record.url,
        location=record.location,
        description=record.description,
        level=JobLevel(record.level),
        work_mode=WorkMode(record.work_mode),
        location_match=LocationMatch(record.location_match),
        tags=tags,
        stipend=record.stipend,
        published_at=record.published_at,
        discovered_at=record.discovered_at,
    )


class JobRepository:
    """Gerencia leitura e escrita de oportunidades no banco de dados."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._session_factory: sessionmaker[Session] = sessionmaker(
            bind=engine,
            expire_on_commit=False,
        )

    def save_new_jobs(self, jobs: list[JobOpportunity]) -> list[JobOpportunity]:
        """Persiste apenas vagas inéditas (por fingerprint) e retorna as novas."""
        if not jobs:
            return []

        unique_by_fp: dict[str, JobOpportunity] = {}
        for job in jobs:
            unique_by_fp.setdefault(job.fingerprint, job)

        fingerprints = list(unique_by_fp.keys())

        with self._session_factory() as session:
            existing_rows = session.scalars(
                select(JobRecord.fingerprint).where(JobRecord.fingerprint.in_(fingerprints))
            ).all()
            existing_fps = set(existing_rows)

            new_jobs = [
                job for fp, job in unique_by_fp.items() if fp not in existing_fps
            ]
            if not new_jobs:
                return []

            session.add_all([_to_record(job) for job in new_jobs])
            session.commit()
            return new_jobs

    def get_pending_instant_alerts(self) -> list[JobOpportunity]:
        """Retorna vagas ainda não enviadas via alerta instantâneo no Telegram."""
        with self._session_factory() as session:
            rows = session.scalars(
                select(JobRecord)
                .where(JobRecord.notified_telegram.is_(False))
                .order_by(JobRecord.discovered_at.desc())
            ).all()
            return [_to_domain(row) for row in rows]

    def mark_telegram_notified(self, fingerprints: list[str]) -> None:
        """Marca vagas como já notificadas no Telegram."""
        if not fingerprints:
            return
        with self._session_factory() as session:
            session.execute(
                update(JobRecord)
                .where(JobRecord.fingerprint.in_(fingerprints))
                .values(notified_telegram=True)
            )
            session.commit()

    def get_pending_newsletter_jobs(self) -> list[JobOpportunity]:
        """Retorna vagas novas ainda não incluídas na newsletter diária (mais novas primeiro)."""
        with self._session_factory() as session:
            rows = session.scalars(
                select(JobRecord)
                .where(JobRecord.included_in_newsletter.is_(False))
                .order_by(JobRecord.discovered_at.desc())
            ).all()
            return [_to_domain(row) for row in rows]

    def get_recent_sent_newsletter_jobs(self, days: int = 14) -> list[JobOpportunity]:
        """Retorna vagas já enviadas anteriormente nos últimos `days` dias (repetidas)."""
        cutoff = datetime.now(UTC) - timedelta(days=days)
        with self._session_factory() as session:
            rows = session.scalars(
                select(JobRecord)
                .where(
                    JobRecord.included_in_newsletter.is_(True),
                    JobRecord.discovered_at >= cutoff,
                )
                .order_by(JobRecord.discovered_at.desc())
            ).all()
            return [_to_domain(row) for row in rows]

    def mark_newsletter_sent(self, fingerprints: list[str]) -> None:
        """Marca vagas como já incluídas em uma edição da newsletter."""
        if not fingerprints:
            return
        with self._session_factory() as session:
            session.execute(
                update(JobRecord)
                .where(JobRecord.fingerprint.in_(fingerprints))
                .values(included_in_newsletter=True)
            )
            session.commit()
