"""Notificadores de vagas (Telegram e Newsletter HTML)."""

from vagas_radar.notifiers.base import BaseNotifier
from vagas_radar.notifiers.email_newsletter import EmailNewsletterNotifier
from vagas_radar.notifiers.telegram import TelegramNotifier

__all__ = [
    "BaseNotifier",
    "EmailNewsletterNotifier",
    "TelegramNotifier",
]
