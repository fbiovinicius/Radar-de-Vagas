"""Scraper via API oficial do GitHub para repositórios de vagas tech BR."""

import logging
import re
from datetime import datetime

import httpx

from vagas_radar.models.job import JobOpportunity
from vagas_radar.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

DEFAULT_REPOS: tuple[str, ...] = (
    "backend-br/vagas",
    "frontendbr/vagas",
    "react-brasil/vagas",
    "qa-brasil/vagas",
    "soujava/vagas-java",
    "androiddevbr/vagas",
    "datascience-br/vagas",
    "dotnetdevbr/vagas",
    "flutterbr/vagas",
)

BRACKET_LOCATION_RE = re.compile(r"^\[([^\]]+)\]\s*(.+)$")
COMPANY_SPLIT_RE = re.compile(r"\s+(?:na|no|@|at|-)\s+([^|\[\]]+)$", re.IGNORECASE)


def _extract_location_and_title(raw_title: str) -> tuple[str, str]:
    """Separa prefixo `[Remoto]` / `[Manaus]` do título quando presente."""
    match = BRACKET_LOCATION_RE.match(raw_title.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return "", raw_title.strip()


def _extract_company(clean_title: str, repo: str) -> str:
    """Tenta inferir o nome da empresa a partir do padrão do título da issue."""
    match = COMPANY_SPLIT_RE.search(clean_title)
    if match:
        candidate = match.group(1).strip(" -|[]")
        if 2 <= len(candidate) <= 60:
            return candidate
    return repo


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class GitHubIssuesScraper(BaseScraper):
    """Coleta vagas publicadas como Issues em repositórios brasileiros de tecnologia."""

    source_name = "github_issues"

    def __init__(
        self,
        repositories: tuple[str, ...] = DEFAULT_REPOS,
        github_token: str = "",
        per_page: int = 30,
        timeout: float = 15.0,
    ) -> None:
        self.repositories = repositories
        self.github_token = github_token
        self.per_page = per_page
        self.timeout = timeout

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "vagas-radar/0.1.0",
        }
        if self.github_token:
            headers["Authorization"] = f"Bearer {self.github_token}"
        return headers

    def fetch_jobs(self) -> list[JobOpportunity]:
        """Busca issues abertas recentes e converte em JobOpportunity."""
        jobs: list[JobOpportunity] = []
        headers = self._build_headers()

        with httpx.Client(headers=headers, timeout=self.timeout, follow_redirects=True) as client:
            for repo in self.repositories:
                url = f"https://api.github.com/repos/{repo}/issues"
                params = {"state": "open", "per_page": self.per_page, "sort": "created", "direction": "desc"}
                try:
                    response = client.get(url, params=params)
                    response.raise_for_status()
                    payload = response.json()
                except httpx.HTTPError as exc:
                    logger.warning("Falha ao consultar repositório %s: %s", repo, exc)
                    continue

                if not isinstance(payload, list):
                    continue

                for issue in payload:
                    if not isinstance(issue, dict) or "pull_request" in issue:
                        continue

                    raw_title = str(issue.get("title") or "").strip()
                    html_url = str(issue.get("html_url") or "").strip()
                    if not raw_title or not html_url:
                        continue

                    location, clean_title = _extract_location_and_title(raw_title)
                    labels = [
                        str(label.get("name", "")).strip()
                        for label in issue.get("labels", [])
                        if isinstance(label, dict) and label.get("name")
                    ]
                    company = _extract_company(clean_title, repo)
                    body = str(issue.get("body") or "")

                    jobs.append(
                        JobOpportunity(
                            external_id=f"{repo}#{issue.get('number', issue.get('id', ''))}",
                            source=self.source_name,
                            title=raw_title,
                            company=company,
                            url=html_url,
                            location=location,
                            description=body[:4000],
                            tags=labels,
                            published_at=_parse_iso_datetime(issue.get("created_at")),
                        )
                    )

        return jobs
