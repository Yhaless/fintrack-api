# FinTrack API

API de finanças pessoais multiusuário. Registra contas, lançamentos, transferências atômicas, orçamentos mensais e devolve saldos e relatórios com agregação SQL.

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

### Pré-requisitos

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

Cria o usuário `demo@fintrack.dev` (senha `demo12345`) com 3 contas, 6 lançamentos, 1 transferência e 3 orçamentos no mês corrente. O script é idempotente: rodar de novo não duplica dados.

### Ativar hooks de pré-commit

    uv run pre-commit install

A partir daí, `git commit` roda `ruff check`, `ruff format` e `mypy src` automaticamente. Para pular em emergência: `git commit --no-verify`.

### Rodar os testes

    docker compose up -d db
    uv run pytest -q

### Verificação de qualidade

    uv run ruff check .
    uv run ruff format --check .
    uv run mypy src

## Endpoints

### Autenticação

| Método | Rota | Descrição |
|---|---|---|
| POST | /auth/register | Cria usuário + 12 categorias padrão |
| POST | /auth/login | Devolve access_token + refresh_token |
| POST | /auth/refresh | Rotaciona o par (refresh antigo e revogado) |
| POST | /auth/logout | Revoga o refresh token |

### Usuário

| Método | Rota | Descrição |
|---|---|---|
| GET | /users/me | Perfil do usuário autenticado |

### Contas

| Método | Rota | Descrição |
|---|---|---|
| POST | /accounts | Cria conta (checking, savings, wallet, credit) |
| GET | /accounts | Lista paginada |
| GET | /accounts/{id} | Detalhe |
| PATCH | /accounts/{id} | Atualiza nome, tipo ou is_archived |
| DELETE | /accounts/{id} | Bloqueado se houver lançamentos (409) |
| GET | /accounts/{id}/balance | Saldo calculado por agregação SQL |

### Categorias

| Método | Rota | Descrição |
|---|---|---|
| POST | /categories | Cria categoria (income ou expense) |
| GET | /categories | Lista paginada, filtra por ?type=income|expense |
| GET | /categories/{id} | Detalhe |
| PATCH | /categories/{id} | Atualiza nome |
| DELETE | /categories/{id} | Remove |

### Lançamentos

| Método | Rota | Descrição |
|---|---|---|
| POST | /transactions | Cria lançamento |
| GET | /transactions | Lista com filtros: account_id, category_id, type, start_date, end_date, paginacao |
| GET | /transactions/{id} | Detalhe |
| PATCH | /transactions/{id} | Atualiza descrição/categoria (bloqueado em pernas de transferência) |
| DELETE | /transactions/{id} | Bloqueado em pernas de transferência (409) |

### Transferências

| Método | Rota | Descrição |
|---|---|---|
| POST | /transfers | Cria transferência atômica (duas pernas na mesma transação de banco) |
| GET | /transfers | Lista paginada |
| GET | /transfers/{id} | Detalhe |
| DELETE | /transfers/{id} | Apaga as duas pernas |

### Orçamentos

| Método | Rota | Descrição |
|---|---|---|
| POST | /budgets | Define orçamento mensal por categoria (unico por user+category+month) |
| GET | /budgets | Lista, filtra por ?month=YYYY-MM |
| GET | /budgets/{id} | Detalhe |
| PATCH | /budgets/{id} | Atualiza valor |
| DELETE | /budgets/{id} | Remove |
| GET | /budgets/{id}/consumption | amount, spent, remaining do mês |

### Relatórios

| Método | Rota | Descrição |
|---|---|---|
| GET | /reports/monthly?month=YYYY-MM | total_income, total_expense, balance, by_category |

### Health

| Método | Rota | Descrição |
|---|---|---|
| GET | /health | Verifica conexão com o banco |

## Regras de negócio

- RN01: todo recurso e filtrado por user_id. Acesso a recurso de outro usuário devolve 404, nunca 403.
- RN02/RN03: dinheiro é NUMERIC(14,2) no banco, Decimal no Python, string no JSON. Nunca ponto flutuante.
- RN04: categoria do lançamento precisa ter o mesmo tipo do lançamento.
- RN06: transferência cria duas pernas na mesma transação de banco. Se uma falha, nenhuma é gravada.
- RN08: perna de transferência não pode ser editada nem apagada isoladamente (409).
- RN10: conta com lançamentos nao pode ser apagada, so arquivada.
- RN11: nome de conta e categoria é unico por usuário, case-insensitive.
- RN12: um orçamento por categoria por mês.

## Segurança

- Senhas com **Argon2id** (`pwdlib`).
- JWT de acesso curto (15 min) + refresh token opaco rotativo guardado como SHA-256.
- **Rate limiting**: `/auth/login` e `/auth/register` limitados a **5 tentativas/minuto por IP** (`slowapi`). A 6ª tentativa retorna `429` com `{"error": {"code": "rate_limited", ...}}`.
- Isolamento por usuário em todas as rotas (`user_id` sempre filtrado no repositório).

## Arquitetura

Monólito modular em três camadas, organizado por domínio:

    Cliente HTTP -> Middleware -> Router -> Service -> Repository -> PostgreSQL

- Router: HTTP, validação de entrada/saida (Pydantic), injeção de dependência. Sem regra de negócio, sem SQL.
- Service: regras de negócio, limites de transação, exceções de domínio (NotFoundError, ConflictError, ValidationError). Não conhece HTTP.
- Repository: SQLAlchemy, filtros, paginação, agregações. Recebe user_id e aplica sempre.

Exceções de domínio viram respostas HTTP em handlers globais. Detalhes em docs/architecture.md.

## Decisões arquiteturais

- ADR-001: PostgreSQL desde o primeiro dia (docs/adr/001-postgres-from-day-one.md)
- ADR-002: JWT curto + refresh rotativo (docs/adr/002-jwt-and-refresh-rotation.md)
- ADR-003: Camadas router/service/repository (docs/adr/003-layered-architecture.md)
- ADR-004: SQLAlchemy assíncrono (docs/adr/004-async-sqlalchemy.md)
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

## Limitações conhecidas

- O deploy gratuito adormece a aplicação apos inatividade; a primeira requisição pode levar 30-60s.
- O saldo por conta é **materializado** na coluna `accounts.balance`, atualizado a cada lançamento/transferência sob `SELECT ... FOR UPDATE`. O `GET /accounts/{id}/balance` é O(1).
- Sem rate limiting em /auth/login e /auth/register.
- Sem export CSV, sem lançamentos recorrentes, sem login social.
- O rate limiter usa **memória local** (não Redis), então não compartilha estado entre instâncias. Em produção com múltiplas instâncias, seria necessário um backend distribuído.
