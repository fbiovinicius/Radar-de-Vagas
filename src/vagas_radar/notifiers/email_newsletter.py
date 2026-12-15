"""Notificador de newsletter diária em HTML via Resend ou SMTP."""

import logging
import smtplib
from datetime import UTC, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape

from vagas_radar.models.job import JobLevel, JobOpportunity
from vagas_radar.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
RESEND_API_URL = "https://api.resend.com/emails"


def _sort_newest_first(jobs: list[JobOpportunity]) -> list[JobOpportunity]:
    """Ordena vagas colocando as mais recentes (publicação ou descoberta) primeiro."""
    return sorted(
        jobs,
        key=lambda job: (job.published_at or job.discovered_at),
        reverse=True,
    )


class EmailNewsletterNotifier(BaseNotifier):
    """Renderiza `newsletter.html` com Jinja2 destacando vagas novas vs repetidas."""

    def __init__(
        self,
        provider: str,
        email_from: str,
        email_to: str,
        resend_api_key: str = "",
        smtp_host: str = "smtp.gmail.com",
        smtp_port: int = 587,
        smtp_user: str = "",
        smtp_password: str = "",
        timeout: float = 15.0,
    ) -> None:
        self.provider = provider.strip().lower()
        self.email_from = email_from
        self.email_to = email_to
        self.resend_api_key = resend_api_key
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.timeout = timeout
        self._jinja_env = Environment(
            loader=FileSystemLoader(TEMPLATES_DIR),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def render_html(
        self,
        jobs: list[JobOpportunity],
        date_label: str,
        repeated_jobs: list[JobOpportunity] | None = None,
    ) -> str:
        """Renderiza o template HTML separando claramente vagas novas e repetidas."""
        new_internships = _sort_newest_first(
            [job for job in jobs if job.level == JobLevel.INTERNSHIP]
        )
        repeated_internships = _sort_newest_first(
            [job for job in (repeated_jobs or []) if job.level == JobLevel.INTERNSHIP]
        )
        template = self._jinja_env.get_template("newsletter.html")
        return template.render(
            date_label=date_label,
            new_jobs=new_internships,
            repeated_jobs=repeated_internships,
            new_count=len(new_internships),
            repeated_count=len(repeated_internships),
            total_count=len(new_internships) + len(repeated_internships),
        )

    def save_preview(
        self,
        jobs: list[JobOpportunity],
        output_path: Path,
        repeated_jobs: list[JobOpportunity] | None = None,
    ) -> Path:
        """Salva uma prévia HTML local da newsletter para visualização no navegador."""
        date_label = datetime.now(UTC).strftime("%d/%m/%Y")
        html_content = self.render_html(
            jobs,
            date_label=date_label,
            repeated_jobs=repeated_jobs,
        )
        output_path.write_text(html_content, encoding="utf-8")
        return output_path

    def send(
        self,
        jobs: list[JobOpportunity],
        repeated_jobs: list[JobOpportunity] | None = None,
    ) -> int:
        """Envia a newsletter HTML detalhando vagas novas e já enviadas anteriormente."""
        repeated = repeated_jobs or []
        total_jobs = len(jobs) + len(repeated)
        if total_jobs == 0:
            return 0
        if not self.email_to:
            logger.info("EMAIL_TO não configurado; pulando envio da newsletter.")
            return 0

        date_label = datetime.now(UTC).strftime("%d/%m/%Y")
        if jobs:
            subject = (
                f"Vagas Radar ({date_label}) — {len(jobs)} NOVA(S) "
                f"• {len(repeated)} repetida(s)"
            )
        else:
            subject = (
                f"Vagas Radar ({date_label}) — 0 novas hoje "
                f"• {len(repeated)} já enviada(s)"
            )

        html_content = self.render_html(
            jobs,
            date_label=date_label,
            repeated_jobs=repeated,
        )

        if self.provider == "smtp":
            return self._send_via_smtp(subject, html_content, total_jobs)
        return self._send_via_resend(subject, html_content, total_jobs)

    def _send_via_resend(self, subject: str, html_content: str, job_count: int) -> int:
        if not self.resend_api_key:
            logger.info("RESEND_API_KEY não configurada; pulando envio via Resend.")
            return 0

        headers = {
            "Authorization": f"Bearer {self.resend_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "from": self.email_from,
            "to": [self.email_to],
            "subject": subject,
            "html": html_content,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(RESEND_API_URL, headers=headers, json=payload)
                response.raise_for_status()
            return job_count
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Erro HTTP ao enviar newsletter via Resend (%d): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return 0
        except httpx.HTTPError as exc:
            logger.warning("Erro de rede ao enviar newsletter via Resend: %s", exc)
            return 0

    def _send_via_smtp(self, subject: str, html_content: str, job_count: int) -> int:
        if not self.smtp_user or not self.smtp_password:
            logger.info("SMTP_USER/SMTP_PASSWORD não configurados; pulando envio via SMTP.")
            return 0

        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = self.email_from or self.smtp_user
        message["To"] = self.email_to
        message.attach(MIMEText(html_content, "html", "utf-8"))

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(message["From"], [self.email_to], message.as_string())
            return job_count
        except smtplib.SMTPException as exc:
            logger.warning("Erro ao enviar newsletter via SMTP: %s", exc)
            return 0
