# Arquitetura

## Visao geral

A API e um monolito modular em tres camadas, organizado por dominio.

    Cliente HTTP
        |
        v
    Middlewares
        |
        v
    Router + schemas Pydantic
        |  injeta via Depends
        v
    Service
        |  lanca excecoes de dominio
        v
    Repository
        |  SQLAlchemy, sempre filtrado por user_id
        v
    PostgreSQL

Cada camada tem um papel claro. So o Service conhece regra de negocio. So o Repository fala SQL. So o Router fala HTTP.

## Responsabilidade de cada camada

| Camada | Faz | Nao faz |
|---|---|---|
| Router | Declara rota, status code, schemas. Injeta dependencias. Chama o servico. | Regra de negocio, SQL, try/except de erros de dominio |
| Schema | Valida e serializa dados. Documenta a API. | Acessar banco, conhecer modelo ORM alem de from_attributes |
| Service | Regras de negocio, orquestracao de repositorios, limites de transacao, excecoes de dominio | Conhecer HTTP (HTTPException, Request, status codes) |
| Repository | Consultas SQLAlchemy, filtros por user_id, paginacao, agregacoes | Decidir regra de negocio, fazer commit |
| Model | Mapear tabelas, constraints, relacionamentos | Logica de negocio |

## Fluxo de uma requisicao

1. Cliente faz POST /transfers com from_account_id, to_account_id, amount.
2. Middleware injeta request_id e loga a requisicao.
3. FastAPI valida o corpo contra TransferCreate. Se invalido, 422 antes de chegar ao service.
4. get_current_user decodifica o JWT e carrega o User do banco.
5. TransferService.create valida: contas existem, pertencem ao usuario, nao arquivadas, sao diferentes. Cria Transfer, cria duas Transaction ligadas por transfer_id, tudo na mesma transacao de banco.
6. Se algo falhar no meio, a sessao faz rollback e nada e gravado.
7. O router converte Transfer para TransferRead (Pydantic) e devolve 201.

## Onde ficam as excecoes

O Service lanca excecoes de dominio (NotFoundError, ConflictError, ValidationError, UnauthorizedError, ForbiddenError). Nao importa FastAPI. Handlers globais em core/exceptions.py traduzem para respostas HTTP:

| Excecao | HTTP | error.code |
|---|---|---|
| NotFoundError | 404 | not_found |
| ConflictError | 409 | conflict |
| ValidationError | 422 | validation_error |
| UnauthorizedError | 401 | unauthorized |
| ForbiddenError | 403 | forbidden |

Isso permite que o mesmo service seja usado por uma CLI ou worker de fila no futuro - nada nele depende de HTTP.

## Injecao de dependencias

Uso o sistema nativo do FastAPI (Depends) com Annotated. Sem framework de DI externo.

    SessionDep = Annotated[AsyncSession, Depends(get_session)]
    CurrentUser = Annotated[User, Depends(get_current_user)]
    AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]

Nos testes, app.dependency_overrides troca get_session por uma sessao de teste sem mudar codigo de producao.

## Dinheiro

- Banco: NUMERIC(14,2) + CHECK (amount > 0)
- Python: Decimal
- JSON: string com duas casas ("1000.00")

Pydantic com PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2), PlainSerializer(...)] garante que a validacao roda na borda e a serializacao sai como string.

## Transacoes e atomicidade

A sessao SQLAlchemy e aberta em get_session com async with session.begin(), que envolve a requisicao inteira em uma transacao. Se o service lanca excecao, a sessao faz rollback no __aexit__.

Para operacoes de multipla escrita (transferencias), os repositorios so fazem flush - nunca commit. O commit e implicito no fim do bloco begin(), quando o __aexit__ da sessao executa. Se qualquer flush falhar, o rollback desfaz tudo.

Teste de atomicidade em tests/test_transfers.py::test_transfer_atomicity_on_failure simula uma falha no meio (monkeypatch em TransactionRepository.create para explodir na segunda chamada) e confirma que nenhuma perna nem a transferencia foi gravada.

## Saldo materializado

O saldo é mantido na coluna `accounts.balance`. Toda escrita em `transactions` (create/delete) e toda transferência (create/delete) atualizam a coluna **na mesma transação de banco** que a escrita, sob `SELECT ... FOR UPDATE`:

- `TransactionService` trava a conta com `get_by_id_for_update` antes de calcular o delta
- `TransferService` trava as duas com `lock_two_accounts` (em ordem crescente de UUID) → sem deadlock
- O delta é aplicado no objeto ORM (`account.balance = account.balance + delta`) e o `flush` emite o `UPDATE`

O `GET /accounts/{id}/balance` lê a coluna (O(1)). A agregação SQL ainda existe em `TransactionRepository.balance_for_account` para o teste de consistência, mas não é usada em produção. Ver ADR-005.

## Rate limiting

`/auth/login` e `/auth/register` são limitados a **5 requisições por minuto por IP** via [`slowapi`](https://slowapi.readthedocs.io/) (wrapper do `limits`). A 6ª tentativa retorna `429` com `{"error": {"code": "rate_limited", "detail": "..."}}`.

- O limiter usa `get_client_ip()` que respeita `X-Forwarded-For` — necessário para funcionar atrás de proxy (Render, etc.).
- Em desenvolvimento/testes, o storage é memória local (`limits.storage.MemoryStorage`). Em produção com múltiplas instâncias, precisaria de um backend distribuído (Redis).
- O estado é resetado entre testes via `conftest.py` para isolar os casos de rate limit da suíte principal.
- `/auth/refresh` e `/auth/logout` **não** são limitados: `/refresh` já exige token opaco de alta entropia; `/logout` só revoga.

## Por que nao Clean Architecture completa

Clean/Hexagonal separaria entidade de dominio de modelo ORM, introduziria portas e adaptadores, casos de uso. Para um dominio pequeno como finanças pessoais, isso dobra o numero de classes sem ganho proporcional. A opcao por camadas simples + excecoes de dominio da 90% do beneficio com 30% do codigo.

## Por que async

SQLAlchemy assincrono (asyncpg) e coerente com FastAPI e demonstra dominio de async. Custo: lazy loading nao funciona, exige selectinload explicito, testes assincronos. A migracao posterior e trabalhosa, entao a decisao foi tomada desde o inicio.
