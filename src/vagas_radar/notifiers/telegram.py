"""Notificador instantâneo via Telegram Bot API."""

import html
import logging

import httpx

from vagas_radar.models.job import JobOpportunity, LocationMatch
from vagas_radar.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)


def format_telegram_message(job: JobOpportunity) -> str:
    """Formata uma vaga em HTML seguro para envio no Telegram."""
    badge = "📍 Manaus/AM" if job.location_match == LocationMatch.MANAUS else "🌎 100% Remoto"
    lines = [
        f"🚨 <b>Nova vaga de Estágio!</b> ({badge})",
        "",
        f"<b>{html.escape(job.title)}</b>",
        f"🏢 <b>Empresa:</b> {html.escape(job.company)}",
    ]

    if job.location:
        lines.append(f"🗺️ <b>Local:</b> {html.escape(job.location)}")
    if job.stipend:
        lines.append(f"💰 <b>Bolsa/Salário:</b> {html.escape(job.stipend)}")
    if job.tags:
        safe_tags = ", ".join(html.escape(tag) for tag in job.tags[:6])
        lines.append(f"🏷️ <b>Tags:</b> {safe_tags}")

    lines.append(f"🔎 <b>Fonte:</b> {html.escape(job.source)}")
    lines.append("")
    lines.append(f'👉 <a href="{html.escape(job.url, quote=True)}">Abrir vaga</a>')
    return "\n".join(lines)


class TelegramNotifier(BaseNotifier):
    """Dispara alertas em tempo real para estágios em Manaus ou 100% Remoto."""

    def __init__(self, bot_token: str, chat_id: str, timeout: float = 15.0) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout

    def send(self, jobs: list[JobOpportunity]) -> int:
        """Envia uma mensagem formatada por vaga para o chat configurado."""
        if not jobs:
            return 0
        if not self.bot_token or not self.chat_id:
            logger.info("Telegram não configurado (TELEGRAM_BOT_TOKEN/CHAT_ID vazios); pulando envio.")
            return 0

        endpoint = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        sent = 0

        with httpx.Client(timeout=self.timeout) as client:
            for job in jobs:
                payload = {
                    "chat_id": self.chat_id,
                    "text": format_telegram_message(job),
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                }
                try:
                    response = client.post(endpoint, json=payload)
                    response.raise_for_status()
                    sent += 1
                except httpx.HTTPError as exc:
                    logger.warning("Erro ao enviar alerta Telegram para '%s': %s", job.title, exc)

        return sent
