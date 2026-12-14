"""Testes unitários dos scrapers com respostas HTTP simuladas (respx)."""

import json

import httpx
import respx

from vagas_radar.scrapers import (
    CieeScraper,
    GitHubIssuesScraper,
    GreenhouseScraper,
    GupyScraper,
    IelScraper,
    LinkedInPublicScraper,
    ManausLocalScraper,
    ProgramathorScraper,
)
from vagas_radar.scrapers.greenhouse import GREENHOUSE_API_BASE
from vagas_radar.scrapers.linkedin import LINKEDIN_GUEST_SEARCH_URL
from vagas_radar.scrapers.manaus_local import LocalBoardTarget


@respx.mock
def test_github_issues_scraper_parses_issues_and_ignores_prs() -> None:
    respx.get("https://api.github.com/repos/backend-br/vagas/issues").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "number": 999,
                    "title": "[Remoto] Estágio Backend Python na TechBR",
                    "html_url": "https://github.com/backend-br/vagas/issues/999",
                    "body": "Vaga remota de estágio com bolsa de R$ 1.500,00.",
                    "labels": [{"name": "Remoto"}, {"name": "Estágio"}],
                    "created_at": "2026-12-10T14:00:00Z",
                },
                {
                    "number": 1000,
                    "title": "PR ignorado",
                    "html_url": "https://github.com/backend-br/vagas/pull/1000",
                    "pull_request": {"url": "https://api.github.com/pull/1000"},
                },
            ],
        )
    )

    scraper = GitHubIssuesScraper(repositories=("backend-br/vagas",))
    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].external_id == "backend-br/vagas#999"
    assert jobs[0].company == "TechBR"
    assert jobs[0].location == "Remoto"
    assert "Estágio" in jobs[0].tags


@respx.mock
def test_gupy_scraper_parses_next_data_from_career_page() -> None:
    next_data = {
        "props": {
            "pageProps": {
                "careerPage": {"name": "Instituto Eldorado"},
                "jobs": [
                    {
                        "id": 55501,
                        "title": "Estágio em Engenharia de Software",
                        "type": "vacancy_type_internship",
                        "department": "P&D Manaus",
                        "workplace": {
                            "address": {"city": "Manaus", "stateShortName": "AM"},
                            "workplaceType": "on-site",
                        },
                    }
                ],
            }
        }
    }
    html = (
        '<html><body><script id="__NEXT_DATA__" type="application/json">'
        f"{json.dumps(next_data)}"
        "</script></body></html>"
    )
    respx.get("https://institutoeldorado.gupy.io/").mock(
        return_value=httpx.Response(200, text=html)
    )

    scraper = GupyScraper(subdomains=("institutoeldorado",))
    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].company == "Instituto Eldorado"
    assert jobs[0].location == "Manaus - AM"
    assert jobs[0].url == "https://institutoeldorado.gupy.io/jobs/55501"
    assert "estagio" in jobs[0].tags


def test_manaus_local_scraper_extracts_relevant_links() -> None:
    html = """
    <html>
      <body>
        <a href="/sobre">Sobre nós</a>
        <a href="/vagas/estagio-ti-manaus">Estágio em Tecnologia da Informação - Manaus</a>
        <a href="/vagas/auxiliar-cozinha">Auxiliar de Cozinha</a>
      </body>
    </html>
    """
    target = LocalBoardTarget(company="IEL-AM", url="https://iel.example.org/estagio/")
    scraper = ManausLocalScraper(targets=(target,))

    jobs = scraper.parse_html(html, target)

    assert len(jobs) == 1
    assert jobs[0].company == "IEL-AM"
    assert jobs[0].url == "https://iel.example.org/vagas/estagio-ti-manaus"


def test_iel_scraper_parses_carreiras_card() -> None:
    html = """
    <html><body>
      <a href="/AM/vaga/estagio/33828/estagio-em-ti">
        <div>
          <h1>Estágio</h1>
          <h1>10/12/2026</h1>
          <span>Estágio em Tecnologia da Informação</span>
          <span>EMPRESA MANAUS TECH</span>
          <span>Manaus</span><span>/</span><span>AM</span>
          <span>Presencial</span>
          <span>R$ 1.200,00</span>
          <span>Quero esta vaga</span>
        </div>
      </a>
    </body></html>
    """
    scraper = IelScraper()
    jobs = scraper.parse_html(html)

    assert len(jobs) == 1
    assert jobs[0].external_id == "33828"
    assert jobs[0].title == "Estágio em Tecnologia da Informação"
    assert jobs[0].company == "EMPRESA MANAUS TECH"
    assert "Manaus" in jobs[0].location
    assert jobs[0].stipend == "R$ 1.200,00"


@respx.mock
def test_ciee_scraper_parses_vitrine_api() -> None:
    endpoint = "https://api-solucoes-especiais.ciee.org.br/api/editais/vitrine"
    respx.post(endpoint).mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [
                    {
                        "id": 14538,
                        "ativo": True,
                        "orgao": {"nome": "Flextronics"},
                        "identificacao": "Estágio em Engenharia de Software - Manaus",
                        "locaisEstagio": [{"cidade": "MANAUS", "uf": "AM"}],
                        "cronogramas": [
                            {"tipoFase": "INSCRICAO", "dataFim": "2027-01-15T23:59:00"}
                        ],
                    }
                ]
            },
        )
    )

    scraper = CieeScraper(target_uf="AM", endpoints=(("privado", endpoint),))
    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].company == "Flextronics"
    assert jobs[0].url == "https://solucoes.ciee.org.br/vitrine/14538/detalhe"
    assert "Manaus - AM" in jobs[0].location
    assert "2027-01-15" in jobs[0].description


def test_programathor_scraper_parses_remote_cards() -> None:
    html = """
    <html><body>
      <div class="cell-list">
        <a href="/jobs/33724-estagio-python-remoto">
          <h3>Estágio Python Remoto NOVO</h3>
          <div class="cell-list-content-icon">
            <span>Startup Tech</span>
            <span>Remoto</span>
          </div>
          <span class="tag-list">Python</span>
          <span class="tag-list">Estágio</span>
        </a>
      </div>
    </body></html>
    """
    scraper = ProgramathorScraper()
    jobs = scraper.parse_html(html)

    assert len(jobs) == 1
    assert jobs[0].title == "Estágio Python Remoto"
    assert jobs[0].company == "Startup Tech"
    assert jobs[0].location == "Remoto"
    assert "Python" in jobs[0].tags


@respx.mock
def test_linkedin_public_scraper_parses_cards_and_stops_on_429() -> None:
    html = """
    <li>
      <div class="base-card" data-entity-urn="urn:li:jobPosting:4123456789">
        <a class="base-card__full-link" href="https://br.linkedin.com/jobs/view/estagio-python-4123456789?trackingId=abc">
          <span class="sr-only">Estágio em Desenvolvimento Python</span>
        </a>
        <h3 class="base-search-card__title">Estágio em Desenvolvimento Python</h3>
        <h4 class="base-search-card__subtitle">SIDIA</h4>
        <span class="job-search-card__location">Manaus, Amazonas, Brazil</span>
        <time datetime="2026-12-12"></time>
      </div>
    </li>
    """
    route = respx.get(LINKEDIN_GUEST_SEARCH_URL).mock(
        side_effect=[
            httpx.Response(200, text=html),
            httpx.Response(429, text="Too Many Requests"),
        ]
    )

    scraper = LinkedInPublicScraper(
        queries=(
            {"keywords": "estágio python", "location": "Manaus, Amazonas, Brazil", "start": 0},
            {"keywords": "estágio dados", "location": "Brazil", "f_WT": "2", "start": 0},
            {"keywords": "estágio java", "location": "Brazil", "f_WT": "2", "start": 0},
        ),
        delay_seconds=0,
    )
    jobs = scraper.fetch_jobs()

    # Parou no 429 sem tentar a 3ª consulta, preservando o que já coletou
    assert route.call_count == 2
    assert len(jobs) == 1
    assert jobs[0].external_id == "4123456789"
    assert jobs[0].company == "SIDIA"
    assert jobs[0].url == "https://www.linkedin.com/jobs/view/4123456789/"
    assert "Manaus" in jobs[0].location


@respx.mock
def test_greenhouse_scraper_parses_public_board_api() -> None:
    respx.get(f"{GREENHOUSE_API_BASE}/vtex/jobs").mock(
        return_value=httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 778899,
                        "title": "Software Engineering Intern",
                        "absolute_url": "https://boards.greenhouse.io/vtex/jobs/778899",
                        "location": {"name": "Remote - Brazil"},
                        "content": "<p>Cursando Ciência da Computação ou Engenharia de Software.</p>",
                        "departments": [{"name": "Engineering"}],
                        "updated_at": "2026-12-13T12:00:00-03:00",
                    }
                ]
            },
        )
    )

    scraper = GreenhouseScraper(boards=(("vtex", "VTEX"),))
    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].external_id == "vtex:778899"
    assert jobs[0].company == "VTEX"
    assert jobs[0].location == "Remote - Brazil"
    assert "<p>" not in jobs[0].description
    assert "Engineering" in jobs[0].tags
