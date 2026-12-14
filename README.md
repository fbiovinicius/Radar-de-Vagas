# Radar de Vagas — Monitor Automatizado de Estágios Tech

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon%20%2F%20Local-4169E1?logo=postgresql&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-24%2F7-2088FF?logo=githubactions&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-25%20passed%20(pytest)-16a34a?logo=pytest&logoColor=white)

Sistema automatizado de monitoramento de job boards focado em **estágios na área de tecnologia, dados e computação**, que coleta oportunidades de múltiplas fontes, aplica filtragem inteligente, deduplica em banco de dados e dispara **newsletters HTML agendadas por e-mail**.

---

## Motivação

Encontrar vagas de estágio em tecnologia exige acompanhar dezenas de portais diferentes todos os dias, e grande parte dos resultados mistura vagas de outros estados, áreas não relacionadas ou anúncios marcados como "remoto" que exigem residência em outra cidade.

O **Radar de Vagas** automatiza todo esse processo: monitora 7 fontes de forma periódica, filtra ruídos e envia uma newsletter organizada destacando exatamente **quais vagas são inéditas** e **quais continuam abertas desde envios anteriores**.

---

## Principais Funcionalidades

- **Coleta multi-fonte (Padrão Adapter):** cada plataforma implementa uma interface comum (`BaseScraper`), com isolamento de falhas por fonte:
  - **GitHub Issues** (API oficial — 9 repositórios brasileiros de vagas tech)
  - **Gupy** (extração via `__NEXT_DATA__` de portais de empresas e institutos de P&D)
  - **Greenhouse** (API JSON pública de empresas tech com atuação no Brasil)
  - **IEL Carreiras** (parsing HTML com `BeautifulSoup4`)
  - **CIEE** (vitrines públicas de processos seletivos privados e públicos)
  - **Programathor** (listagens de vagas remotas e em Manaus)
  - **LinkedIn (modo público sem login)** com pausas entre requisições e parada graciosa em *rate limit* (`HTTP 429`)
- **Classificação e filtragem inteligente:**
  - Identifica estágios por sinônimos (`estágio`, `estagiário`, `intern`, `bolsista`, `programa de estágio`, `jovem talento`).
  - Filtra área de **tecnologia, dados e computação**, inclusive detectando na descrição da vaga cursos como *Ciência da Computação*, *Engenharia da Computação* e *Engenharia de Software*.
  - Descarta vagas presenciais de outros estados e **"falsos remotos"** (ex.: anúncios que exigem residência ou modelo híbrido fora da região alvo).
  - Extrai automaticamente menções de bolsa-auxílio/salário quando presentes no texto.
- **Deduplicação e persistência incremental:**
  - Gera um `fingerprint` **SHA-256** determinístico por vaga, evitando duplicações entre execuções.
  - Salva incrementalmente no banco a cada fonte coletada e oferece exportação opcional linha a linha em CSV (`--csv`).
- **Newsletter HTML inteligente (Novas vs. Repetidas):**
  - Renderizada com **Jinja2** em layout responsivo.
  - Separa visualmente **Novas Vagas (Mais Recentes)** com selo `NOVA` das **Vagas Repetidas (Já Enviadas Anteriormente)** com selo `REPETIDA` e data de entrada no radar.
  - Envio via **Resend API** ou **SMTP** (ex.: Gmail), além de suporte opcional a alertas instantâneos via **Telegram Bot API**.

---

## Arquitetura

```mermaid
flowchart TD
    A["GitHub Actions (Cron a cada 4h)"] --> B["CLI: vagas-radar --mode all"]
    B --> C["Scrapers (Adapter Pattern) - GitHub, Gupy, Greenhouse, IEL, CIEE, Programathor, LinkedIn"]
    C --> D["JobClassifier - Estágio + Manaus/100% Remoto + Tech/Dados/Computação"]
    D --> E[("PostgreSQL (Neon) / SQLite - Deduplicação SHA-256")]
    E --> F["EmailNewsletterNotifier (Jinja2 + Resend/SMTP) - Novas vs. Repetidas"]
    E --> G["TelegramNotifier (Opcional) - Alertas Instantâneos"]
```

---

## Stack Tecnológica

| Camada | Tecnologias |
|---|---|
| **Linguagem** | Python 3.12+ |
| **HTTP & Parsing** | `httpx`, `BeautifulSoup4` |
| **Modelagem & Config** | `Pydantic v2`, `pydantic-settings`, `python-dotenv` |
| **Banco de Dados** | `SQLAlchemy 2.0`, `PostgreSQL` (`psycopg 3`), `SQLite` (local) |
| **E-mail & Templates** | `Jinja2`, `Resend API`, `SMTP` |
| **Qualidade & Testes** | `pytest`, `respx` (mocks HTTP), `ruff` |
| **Infra & Automação** | `GitHub Actions`, `Docker`, `Docker Compose`, `Neon (PostgreSQL)` |

---

## Estrutura do Projeto

```text
Radar-de-Vagas/
├── .github/workflows/monitor.yml      # Pipeline agendado (a cada 4h) + disparo manual
├── src/vagas_radar/
│   ├── config.py                      # Configurações tipadas via variáveis de ambiente
│   ├── main.py                        # CLI (--mode monitor | newsletter | all, --dry-run, --csv)
│   ├── models/job.py                  # Enums de domínio e schema JobOpportunity (fingerprint SHA-256)
│   ├── scrapers/                      # Adapters isolados por fonte
│   │   ├── base.py
│   │   ├── github_issues.py
│   │   ├── gupy.py
│   │   ├── greenhouse.py
│   │   ├── iel.py
│   │   ├── ciee.py
│   │   ├── programathor.py
│   │   └── linkedin.py
│   ├── filters/classifier.py          # Regras de nível, localização, falso remoto e área tech
│   ├── storage/
│   │   ├── database.py                # Modelo ORM JobRecord (SQLAlchemy 2.0)
│   │   ├── repository.py              # Deduplicação e consultas de novas vs. repetidas
│   │   └── csv_exporter.py            # Exportador CSV incremental (linha a linha)
│   ├── notifiers/
│   │   ├── base.py
│   │   ├── email_newsletter.py        # Renderização Jinja2 + envio via Resend/SMTP
│   │   └── telegram.py                # Alertas instantâneos via Telegram Bot API
│   └── templates/newsletter.html      # Template HTML responsivo da newsletter
├── tests/                             # 25 testes unitários (pytest + respx)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

---

## Como Executar Localmente

### 1. Clonar e configurar o ambiente

```bash
git clone https://github.com/fbiovinicius/Radar-de-Vagas.git
cd Radar-de-Vagas

python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e ".[dev]"
```

### 2. Configurar variáveis de ambiente

Copie `.env.example` para `.env` e preencha suas credenciais:

```bash
cp .env.example .env
```

### 3. Testar localmente (modo `--dry-run`)

Você pode executar a coleta completa e gerar uma prévia visual da newsletter HTML sem enviar e-mails reais:

```bash
vagas-radar --mode monitor --dry-run --csv vagas_coletadas.csv
vagas-radar --mode newsletter --dry-run
```

Isso cria o arquivo `newsletter_preview.html` pronto para abrir no navegador.

### 4. Execução completa (coleta + envio da newsletter)

```bash
vagas-radar --mode all
```

### 5. Execução com Docker Compose

```bash
docker compose up --build
```

---

## Variáveis de Ambiente

| Variável | Obrigatória | Descrição |
|---|:---:|---|
| `DATABASE_URL` | Sim | String SQLAlchemy (`sqlite:///./vagas_radar.db` local ou `postgresql+psycopg://...` em produção) |
| `EMAIL_PROVIDER` | Não | Provedor de e-mail: `resend` (padrão) ou `smtp` |
| `RESEND_API_KEY` | Sim* | Chave de API do Resend (*obrigatória se `EMAIL_PROVIDER=resend`) |
| `EMAIL_FROM` | Sim | Endereço remetente (ex.: `onboarding@resend.dev`) |
| `EMAIL_TO` | Sim | E-mail de destino da newsletter |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` | Não | Credenciais SMTP (caso use `EMAIL_PROVIDER=smtp`) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Não | Alertas instantâneos opcionais no Telegram |
| `GITHUB_TOKEN` | Não | Aumenta o limite da API do GitHub de 60 para 5.000 req/hora |
| `TARGET_CITY` / `TARGET_STATE` | Não | Cidade e UF alvo (padrão: `Manaus` / `AM`) |
| `ENABLE_LINKEDIN_SCRAPER` | Não | Habilita ou desabilita o coletor público do LinkedIn (`true` / `false`) |

---

## Testes e Qualidade de Código

Os testes unitários cobrem modelos, regras de classificação, deduplicação em banco em memória, exportação CSV incremental, parsers de todos os scrapers (com respostas HTTP simuladas via `respx`) e renderização/envio dos notificadores:

```bash
pytest -v
ruff check src tests
```

---

## Boas Práticas de Coleta

- Prioriza **APIs públicas** e dados estruturados antes de recorrer a parsing HTML.
- Respeita limites de requisição (*rate limiting* com pausas entre chamadas e parada imediata em `HTTP 429`), sem uso de credenciais pessoais ou técnicas de contorno de proteções anti-bot.
- Falhas em uma fonte são isoladas e registradas em log sem interromper o restante do pipeline.
