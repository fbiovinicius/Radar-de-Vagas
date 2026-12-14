"""Ponto de entrada CLI do Vagas Radar."""

import argparse
import logging
from datetime import UTC, datetime
from pathlib import Path

from vagas_radar.config import Settings, get_settings
from vagas_radar.filters import JobClassifier
from vagas_radar.models import JobOpportunity
from vagas_radar.notifiers import EmailNewsletterNotifier, TelegramNotifier
from vagas_radar.scrapers import (
    BaseScraper,
    CieeScraper,
    GitHubIssuesScraper,
    GreenhouseScraper,
    GupyScraper,
    IelScraper,
    LinkedInPublicScraper,
    ProgramathorScraper,
)
from vagas_radar.storage import (
    IncrementalCsvExporter,
    JobRepository,
    create_db_engine,
    init_db,
)

logger = logging.getLogger(__name__)


def build_scrapers(settings: Settings) -> list[BaseScraper]:
    """Instancia os coletores ativos do MVP."""
    scrapers: list[BaseScraper] = [
        GitHubIssuesScraper(github_token=settings.github_token),
        GupyScraper(),
        GreenhouseScraper(),
        IelScraper(),
        CieeScraper(target_uf=settings.target_state),
        ProgramathorScraper(),
    ]
    if settings.enable_linkedin_scraper:
        scrapers.append(LinkedInPublicScraper())
    return scrapers


def run_monitor(
    settings: Settings,
    repository: JobRepository,
    dry_run: bool = False,
    csv_path: str | None = None,
) -> list[JobOpportunity]:
    """Executa coleta incremental, classificação, persistência e alertas instantâneos."""
    classifier = JobClassifier(
        target_city=settings.target_city,
        target_state=settings.target_state,
    )
    telegram = TelegramNotifier(
        bot_token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
    )
    csv_exporter = IncrementalCsvExporter(Path(csv_path)) if csv_path else None

    total_collected = 0
    all_new_jobs: list[JobOpportunity] = []
    total_csv_written = 0

    for scraper in build_scrapers(settings):
        logger.info("Executando scraper: %s", scraper.source_name)
        try:
            jobs = scraper.fetch_jobs()
            classified = [classifier.classify(job) for job in jobs]
            matched = [job for job in classified if classifier.is_relevant_job(job)]
            total_collected += len(classified)

            # Salvamento incremental no banco (e opcionalmente no CSV) a cada fonte
            new_from_source = repository.save_new_jobs(matched)
            all_new_jobs.extend(new_from_source)
            if csv_exporter and new_from_source:
                total_csv_written += csv_exporter.append_jobs(new_from_source)

            logger.info(
                "Scraper %s retornou %d vaga(s) (%d estágios tech/dados/computação em Manaus ou Remoto; %d nova(s)).",
                scraper.source_name,
                len(classified),
                len(matched),
                len(new_from_source),
            )
        except Exception:
            logger.exception("Erro inesperado no scraper %s", scraper.source_name)

    instant_candidates = [
        job for job in all_new_jobs if classifier.should_notify_immediately(job)
    ]

    sent_count = 0
    if dry_run:
        logger.info(
            "[DRY-RUN] %d vaga(s) elegível(is) para alerta instantâneo no Telegram:",
            len(instant_candidates),
        )
        for job in instant_candidates[:15]:
            logger.info(
                "  - [%s | %s] %s (%s) -> %s",
                job.level.value,
                job.location_match.value,
                job.title,
                job.company,
                job.url,
            )
    else:
        sent_count = telegram.send(instant_candidates)
        if sent_count > 0:
            repository.mark_telegram_notified([job.fingerprint for job in instant_candidates])

    if csv_exporter:
        logger.info(
            "CSV incremental atualizado: %s (+%d linha(s)).",
            csv_exporter.csv_path.resolve(),
            total_csv_written,
        )

    logger.info(
        "Monitor finalizado | coletadas=%d novas=%d elegiveis_estagio=%d alertas_telegram=%d",
        total_collected,
        len(all_new_jobs),
        len(instant_candidates),
        sent_count,
    )
    return all_new_jobs


def run_newsletter(
    settings: Settings,
    repository: JobRepository,
    dry_run: bool = False,
    preview_path: str | None = None,
) -> int:
    """Envia a newsletter diária com as vagas pendentes do banco."""
    notifier = EmailNewsletterNotifier(
        provider=settings.email_provider,
        email_from=settings.email_from,
        email_to=settings.email_to,
        resend_api_key=settings.resend_api_key,
        smtp_host=settings.smtp_host,
        smtp_port=settings.smtp_port,
        smtp_user=settings.smtp_user,
        smtp_password=settings.smtp_password,
    )

    new_jobs = repository.get_pending_newsletter_jobs()
    repeated_jobs = repository.get_recent_sent_newsletter_jobs(days=14)
    if not new_jobs and not repeated_jobs:
        logger.info(
            "Nenhuma vaga disponível para a newsletter de %s.",
            datetime.now(UTC).date(),
        )
        return 0

    if preview_path or dry_run:
        output = Path(preview_path or "newsletter_preview.html")
        saved = notifier.save_preview(new_jobs, output, repeated_jobs=repeated_jobs)
        logger.info("Prévia HTML da newsletter salva em: %s", saved.resolve())

    if dry_run:
        logger.info(
            "[DRY-RUN] Envio de e-mail pulado (%d nova(s), %d repetida(s) na prévia).",
            len(new_jobs),
            len(repeated_jobs),
        )
        return 0

    sent_count = notifier.send(new_jobs, repeated_jobs=repeated_jobs)
    if sent_count > 0 and new_jobs:
        repository.mark_newsletter_sent([job.fingerprint for job in new_jobs])

    logger.info(
        "Newsletter finalizada | novas=%d repetidas=%d enviadas=%d",
        len(new_jobs),
        len(repeated_jobs),
        sent_count,
    )
    return sent_count


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Processa argumentos da linha de comando."""
    parser = argparse.ArgumentParser(description="Vagas Radar CLI")
    parser.add_argument(
        "--mode",
        choices=("monitor", "newsletter", "all"),
        default="monitor",
        help="Modo de execução: monitor (coleta), newsletter (e-mail) ou all (coleta + e-mail).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Executa sem disparar Telegram/E-mail (gera newsletter_preview.html no modo newsletter).",
    )
    parser.add_argument(
        "--preview-html",
        default=None,
        help="Caminho opcional para salvar a prévia HTML da newsletter.",
    )
    parser.add_argument(
        "--csv",
        default=None,
        help="Caminho opcional para exportar vagas novas incrementalmente (linha a linha) em CSV.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Inicializa configurações, banco de dados e executa o modo escolhido."""
    args = parse_args(argv)
    settings = get_settings()

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    engine = create_db_engine(settings.database_url)
    init_db(engine)
    repository = JobRepository(engine)

    if args.mode in ("monitor", "all"):
        run_monitor(settings, repository, dry_run=args.dry_run, csv_path=args.csv)
    if args.mode in ("newsletter", "all"):
        run_newsletter(
            settings,
            repository,
            dry_run=args.dry_run,
            preview_path=args.preview_html,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
