# Vagas Radar — Monitor de Estágios e Vagas Tech (Manaus & Remoto)

Sistema automatizado de monitoramento de job boards com foco em **vagas de estágio em tecnologia** (100% remoto ou presenciais/híbridas em **Manaus/AM**), combinando **alertas instantâneos no Telegram** e **newsletter diária em HTML por e-mail**.

## Arquitetura (Execução 100% Gratuita)

```text
[GitHub Actions (Cron 30 min / Diário 18h Manaus)]
                    │
                    ▼
[Worker Python: Scrapers (Adapter) + Classificador]
                    │
                    ├──► Deduplicação & Persistência (PostgreSQL - Neon/Supabase)
                    │
                    ├──► Estágio novo (Manaus ou Remoto)? ──► Telegram Bot API
                    │
                    └──► Resumo diário (18h) ───────────────► Newsletter HTML (Resend/SMTP)
```

## Stack Tecnológica

- **Linguagem:** Python 3.12+
- **Coleta & Parsing:** `httpx`, `BeautifulSoup4`
- **Validação & Config:** `Pydantic v2`, `pydantic-settings`
- **Banco de Dados:** `SQLAlchemy 2.0`, `PostgreSQL` (`psycopg`) / `SQLite` (local)
- **Templates de E-mail:** `Jinja2`
- **Testes & Qualidade:** `pytest`, `respx`, `ruff`
- **Infra & CI:** `Docker`, `Docker Compose`, `GitHub Actions`

## Estrutura do Projeto

```text
vagas-radar/
├── .github/workflows/monitor.yml   # Agendamento automático (24/7)
├── src/vagas_radar/
│   ├── config.py                   # Configurações via variáveis de ambiente
│   ├── main.py                     # CLI principal (--mode monitor | newsletter)
│   ├── models/                     # Schemas Pydantic e Enums de domínio
│   ├── scrapers/                   # Padrão Adapter (GitHub, Gupy, Greenhouse, IEL, CIEE, Programathor, LinkedIn)
│   ├── filters/                    # Classificador (nível, remoto real vs falso remoto)
│   ├── storage/                    # ORM SQLAlchemy e repositório de deduplicação
│   ├── notifiers/                  # Telegram Bot e Newsletter HTML por e-mail
│   └── templates/newsletter.html   # Template HTML responsivo da newsletter
├── tests/                          # Testes unitários com pytest
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

## Como Rodar Localmente

1. Crie e ative o ambiente virtual:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Instale o projeto em modo editável com dependências de desenvolvimento:
   ```powershell
   pip install -e ".[dev]"
   ```

3. Configure as variáveis de ambiente:
   ```powershell
   copy .env.example .env
   ```

4. Teste localmente sem precisar configurar Telegram/E-mail ainda (modo `--dry-run`, com CSV incremental opcional):
   ```powershell
   vagas-radar --mode monitor --dry-run --csv vagas_coletadas.csv
   vagas-radar --mode newsletter --dry-run
   ```
   O segundo comando gera um arquivo `newsletter_preview.html` que você pode abrir direto no navegador.

5. Quando configurar o `.env` com suas chaves, execute em modo real (coleta + envio do e-mail juntos):
   ```powershell
   vagas-radar --mode all
   ```

6. Rode os testes e o linter:
   ```powershell
   pytest
   ruff check src tests
   ```

## Configuração no GitHub Actions (Nuvem Gratuita)

No seu repositório do GitHub, acesse **Settings → Secrets and variables → Actions** e cadastre os *Repository Secrets*:

- `DATABASE_URL`: String de conexão do PostgreSQL (ex.: Neon ou Supabase)
- `TELEGRAM_BOT_TOKEN`: Token gerado pelo `@BotFather`
- `TELEGRAM_CHAT_ID`: ID do chat/canal de destino
- `RESEND_API_KEY`: Chave da API do Resend
- `EMAIL_FROM`: Remetente autorizado
- `EMAIL_TO`: E-mail que receberá a newsletter diária
