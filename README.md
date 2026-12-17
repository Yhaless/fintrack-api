# FinTrack API

API de financas pessoais multiusuario. Registra contas, lancamentos, transferencias atomicas, orcamentos mensais e devolve saldos e relatorios com agregacao SQL.

## Demo

- **API**: https://fintrack-api-0kaw.onrender.com
- **Swagger**: https://fintrack-api-0kaw.onrender.com/docs

> Hospedado no plano gratuito do Render. A primeira requisição após 15 min de inatividade pode levar 30-50s (cold start). Isso é normal.

## Stack

- Python 3.13, FastAPI, SQLAlchemy 2.0 (async), PostgreSQL 16, Alembic
- JWT de acesso curto + refresh token rotativo (opaco, guardado como hash SHA-256)
- Argon2id para senhas (pwdlib)
- Pytest + HTTPX contra Postgres real em container
- Ruff, mypy, pre-commit
- Docker, GitHub Actions
- **Ruff**, **mypy**, **pre-commit**, **slowapi** (rate limiting)
- **pre-commit** (ruff + mypy antes de cada commit)

## Como rodar

### Pre-requisitos

- Docker + Docker Compose
- Python 3.13 (recomendado: use uv, que gerencia o Python)
- uv

### Subir tudo com Docker

    cp .env.example .env
    docker compose up -d
    curl http://127.0.0.1:8000/health

A API fica em http://127.0.0.1:8000, Swagger em http://127.0.0.1:8000/docs.

### Rodar localmente (desenvolvimento)

    docker compose up -d db
    cp .env.example .env
    uv sync
    uv run alembic upgrade head
    uv run uvicorn fintrack.main:app --reload

    ### Popular dados de demonstração

    uv run python scripts/seed.py

Cria o usuário `demo@fintrack.dev` (senha `demo12345`) com 3 contas, 6 lançamentos, 1 transferência e 3 orçamentos no mês corrente. O script é idempotente: rodar de novo não duplica dados. Útil para quem abre o Swagger do deploy e quer ver o app com dados reais.

### Ativar hooks de pré-commit

    uv run pre-commit install

A partir daí, `git commit` roda `ruff check`, `ruff format` e `mypy src` automaticamente. Para pular em emergência: `git commit --no-verify`.

### Rodar os testes

    docker compose up -d db
    uv run pytest -q

### Verificacao de qualidade

    uv run ruff check .
    uv run ruff format --check .
    uv run mypy src

## Endpoints

### Autenticacao

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /auth/register | Cria usuario + 12 categorias padrao |
| POST | /auth/login | Devolve access_token + refresh_token |
| POST | /auth/refresh | Rotaciona o par (refresh antigo e revogado) |
| POST | /auth/logout | Revoga o refresh token |

### Usuario

| Metodo | Rota | Descricao |
|---|---|---|
| GET | /users/me | Perfil do usuario autenticado |

### Contas

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /accounts | Cria conta (checking, savings, wallet, credit) |
| GET | /accounts | Lista paginada |
| GET | /accounts/{id} | Detalhe |
| PATCH | /accounts/{id} | Atualiza nome, tipo ou is_archived |
| DELETE | /accounts/{id} | Bloqueado se houver lancamentos (409) |
| GET | /accounts/{id}/balance | Saldo calculado por agregacao SQL |

### Categorias

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /categories | Cria categoria (income ou expense) |
| GET | /categories | Lista paginada, filtra por ?type=income|expense |
| GET | /categories/{id} | Detalhe |
| PATCH | /categories/{id} | Atualiza nome |
| DELETE | /categories/{id} | Remove |

### Lancamentos

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /transactions | Cria lancamento |
| GET | /transactions | Lista com filtros: account_id, category_id, type, start_date, end_date, paginacao |
| GET | /transactions/{id} | Detalhe |
| PATCH | /transactions/{id} | Atualiza descricao/categoria (bloqueado em pernas de transferencia) |
| DELETE | /transactions/{id} | Bloqueado em pernas de transferencia (409) |

### Transferencias

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /transfers | Cria transferencia atomica (duas pernas na mesma transacao de banco) |
| GET | /transfers | Lista paginada |
| GET | /transfers/{id} | Detalhe |
| DELETE | /transfers/{id} | Apaga as duas pernas |

### Orcamentos

| Metodo | Rota | Descricao |
|---|---|---|
| POST | /budgets | Define orcamento mensal por categoria (unico por user+category+month) |
| GET | /budgets | Lista, filtra por ?month=YYYY-MM |
| GET | /budgets/{id} | Detalhe |
| PATCH | /budgets/{id} | Atualiza valor |
| DELETE | /budgets/{id} | Remove |
| GET | /budgets/{id}/consumption | amount, spent, remaining do mes |

### Relatorios

| Metodo | Rota | Descricao |
|---|---|---|
| GET | /reports/monthly?month=YYYY-MM | total_income, total_expense, balance, by_category |

### Health

| Metodo | Rota | Descricao |
|---|---|---|
| GET | /health | Verifica conexao com o banco |

## Regras de negocio

- RN01: todo recurso e filtrado por user_id. Acesso a recurso de outro usuario devolve 404, nunca 403.
- RN02/RN03: dinheiro e NUMERIC(14,2) no banco, Decimal no Python, string no JSON. Nunca ponto flutuante.
- RN04: categoria do lancamento precisa ter o mesmo tipo do lancamento.
- RN06: transferencia cria duas pernas na mesma transacao de banco. Se uma falha, nenhuma e gravada.
- RN08: perna de transferencia nao pode ser editada nem apagada isoladamente (409).
- RN10: conta com lancamentos nao pode ser apagada, so arquivada.
- RN11: nome de conta e categoria e unico por usuario, case-insensitive.
- RN12: um orcamento por categoria por mes.

## Segurança

- Senhas com **Argon2id** (`pwdlib`).
- JWT de acesso curto (15 min) + refresh token opaco rotativo guardado como SHA-256.
- **Rate limiting**: `/auth/login` e `/auth/register` limitados a **5 tentativas/minuto por IP** (`slowapi`). A 6ª tentativa retorna `429` com `{"error": {"code": "rate_limited", ...}}`.
- Isolamento por usuário em todas as rotas (`user_id` sempre filtrado no repositório).

## Arquitetura

Monolito modular em tres camadas, organizado por dominio:

    Cliente HTTP -> Middleware -> Router -> Service -> Repository -> PostgreSQL

- Router: HTTP, validacao de entrada/saida (Pydantic), injecao de dependencia. Sem regra de negocio, sem SQL.
- Service: regras de negocio, limites de transacao, excecoes de dominio (NotFoundError, ConflictError, ValidationError). Nao conhece HTTP.
- Repository: SQLAlchemy, filtros, paginacao, agregacoes. Recebe user_id e aplica sempre.

Excecoes de dominio viram respostas HTTP em handlers globais. Detalhes em docs/architecture.md.

## Decisoes arquiteturais

- ADR-001: PostgreSQL desde o primeiro dia (docs/adr/001-postgres-from-day-one.md)
- ADR-002: JWT curto + refresh rotativo (docs/adr/002-jwt-and-refresh-rotation.md)
- ADR-003: Camadas router/service/repository (docs/adr/003-layered-architecture.md)
- ADR-004: SQLAlchemy assincrono (docs/adr/004-async-sqlalchemy.md)
- [ADR-005: Saldo materializado com `SELECT ... FOR UPDATE`](docs/adr/005-materialized-balance-with-for-update.md)

## Estrutura de pastas

    src/fintrack/
      main.py           app, routers, exception handlers
      core/             config, database, security, exceptions
      shared/           Base ORM, dependencies, pagination, money, dates
      auth/             register, login, refresh, logout
      users/            perfil
      accounts/         contas + saldo
      categories/       categorias + padroes no registro
      transactions/     lancamentos + transferencias
      budgets/          orcamentos + consumo
      reports/          relatorio mensal
      health/           /health
      scripts/            seed.py (dados de demonstração)

    migrations/         Alembic
    tests/              Pytest + HTTPX contra Postgres real
    docs/               architecture.md + ADRs

## Limitacoes conhecidas

- O deploy gratuito adormece a aplicacao apos inatividade; a primeira requisicao pode levar 30-60s.
- O saldo por conta é **materializado** na coluna `accounts.balance`, atualizado a cada lançamento/transferência sob `SELECT ... FOR UPDATE`. O `GET /accounts/{id}/balance` é O(1).
- Sem rate limiting em /auth/login e /auth/register.
- Sem export CSV, sem lancamentos recorrentes, sem login social.
- O rate limiter usa **memória local** (não Redis), então não compartilha estado entre instâncias. Em produção com múltiplas instâncias, seria necessário um backend distribuído.
