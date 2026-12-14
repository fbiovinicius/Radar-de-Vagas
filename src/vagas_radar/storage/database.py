"""Modelos ORM SQLAlchemy 2.0 e helpers de conexão com o banco."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Engine, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Classe base para modelos ORM do SQLAlchemy."""


class JobRecord(Base):
    """Tabela de vagas persistidas para deduplicação e controle de envios."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    external_id: Mapped[str] = mapped_column(String(255), default="")
    source: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(255))
    company: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(255), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    level: Mapped[str] = mapped_column(String(32), index=True)
    work_mode: Mapped[str] = mapped_column(String(32), default="nao_informado")
    location_match: Mapped[str] = mapped_column(String(32), index=True)
    tags_csv: Mapped[str] = mapped_column(Text, default="")
    stipend: Mapped[str | None] = mapped_column(String(128), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
    notified_telegram: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    included_in_newsletter: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


def create_db_engine(database_url: str) -> Engine:
    """Cria a engine do SQLAlchemy a partir da URL de conexão."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)


def init_db(engine: Engine) -> None:
    """Cria as tabelas no banco caso ainda não existam."""
    Base.metadata.create_all(bind=engine)
