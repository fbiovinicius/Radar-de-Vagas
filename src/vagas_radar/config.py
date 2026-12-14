"""Configurações da aplicação carregadas via variáveis de ambiente."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações tipadas para execução do monitor e da newsletter."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./vagas_radar.db"

    # Opcional: aumenta o rate limit da API do GitHub de 60 para 5.000 req/hora
    github_token: str = ""

    # Scraper público do LinkedIn (sem login; pode sofrer rate limit em IPs de nuvem)
    enable_linkedin_scraper: bool = True

    # Telegram Bot (alertas instantâneos de estágio)
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # E-mail / Newsletter diária (resend ou smtp)
    email_provider: str = "resend"
    resend_api_key: str = ""
    email_from: str = "onboarding@resend.dev"
    email_to: str = ""

    # Configurações opcionais para envio via SMTP (ex.: Gmail com Senha de App)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    target_city: str = "Manaus"
    target_state: str = "AM"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Retorna instância em cache das configurações da aplicação."""
    return Settings()
