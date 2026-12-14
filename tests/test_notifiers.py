"""Testes unitários dos notificadores (Telegram e Newsletter HTML)."""

from pathlib import Path

import httpx
import respx

from vagas_radar.models import JobLevel, JobOpportunity, LocationMatch
from vagas_radar.notifiers import EmailNewsletterNotifier, TelegramNotifier
from vagas_radar.notifiers.email_newsletter import RESEND_API_URL
from vagas_radar.notifiers.telegram import format_telegram_message


def _sample_jobs() -> list[JobOpportunity]:
    return [
        JobOpportunity(
            external_id="1",
            source="gupy",
            title="Estágio em Python & QA",
            company="SIDIA",
            url="https://sidia.gupy.io/jobs/1",
            location="Manaus - AM",
            level=JobLevel.INTERNSHIP,
            location_match=LocationMatch.MANAUS,
            stipend="R$ 1.800,00",
            tags=["python", "qa"],
        ),
        JobOpportunity(
            external_id="2",
            source="github_issues",
            title="[Remoto] Desenvolvedor Júnior",
            company="Startup Remota",
            url="https://github.com/backend-br/vagas/issues/2",
            location="Remoto",
            level=JobLevel.JUNIOR,
            location_match=LocationMatch.REMOTE_BR,
        ),
    ]


@respx.mock
def test_telegram_notifier_sends_formatted_message() -> None:
    route = respx.post("https://api.telegram.org/botFAKE_TOKEN/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )

    jobs = [_sample_jobs()[0]]
    text = format_telegram_message(jobs[0])
    assert "Estágio em Python &amp; QA" in text
    assert "Manaus/AM" in text

    notifier = TelegramNotifier(bot_token="FAKE_TOKEN", chat_id="123456")
    sent = notifier.send(jobs)

    assert sent == 1
    assert route.called


@respx.mock
def test_email_newsletter_renders_preview_and_sends_via_resend(tmp_path: Path) -> None:
    route = respx.post(RESEND_API_URL).mock(
        return_value=httpx.Response(200, json={"id": "email_123"})
    )

    notifier = EmailNewsletterNotifier(
        provider="resend",
        email_from="onboarding@resend.dev",
        email_to="dev@example.com",
        resend_api_key="re_test_key",
    )

    jobs = _sample_jobs()
    repeated_job = JobOpportunity(
        external_id="3",
        source="ciee",
        title="Flextronics — Estágio em Tecnologia",
        company="Flextronics",
        url="https://solucoes.ciee.org.br/vitrine/14146/detalhe",
        location="Manaus - AM",
        level=JobLevel.INTERNSHIP,
        location_match=LocationMatch.MANAUS,
    )
    preview_file = notifier.save_preview(
        jobs,
        tmp_path / "preview.html",
        repeated_jobs=[repeated_job],
    )
    html_content = preview_file.read_text(encoding="utf-8")
    assert "Novas Vagas — Mais Recentes (1)" in html_content
    assert "Vagas Repetidas — Já Enviadas Anteriormente (1)" in html_content
    assert "NOVA" in html_content
    assert "REPETIDA" in html_content
    assert "SIDIA" in html_content
    assert "Flextronics" in html_content

    sent = notifier.send([jobs[0]], repeated_jobs=[repeated_job])
    assert sent == 2
    assert route.called
