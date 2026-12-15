# ADR-004: SQLAlchemy assincrono

## Status

Aceita.

## Contexto

SQLAlchemy 2.0 oferece modo sincrono e assincrono (com asyncpg). Alternativas: sincrono desde o inicio, assincrono desde o inicio, sincrono com migracao futura.

## Decisao

SQLAlchemy assincrono com asyncpg, rotas async def, expire_on_commit=False no sessionmaker.

## Razoes

- Coerente com FastAPI (async def em todas as rotas).
- Demonstra dominio de async, que vagas backend pedem cada vez mais.
- Com expire_on_commit=False + lazy="raise", o MissingGreenlet (erro classico de lazy loading em async) se transforma em aviso imediato em teste.
- Async e a "forma" do FastAPI.

## Consequencias

- Lazy loading nao funciona: exige selectinload explicito.
- Testes assincronos: pytest-asyncio com asyncio_mode = "auto" e asyncio_default_fixture_loop_scope = "session".
- Custo didatico: quem nunca trabalhou com async em Python vai estranhar.
- Migracao posterior e trabalhosa.