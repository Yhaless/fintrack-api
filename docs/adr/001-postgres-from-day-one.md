# ADR-001: PostgreSQL desde o primeiro dia

## Status

Aceita.

## Contexto

O projeto usa banco relacional. Alternativas: SQLite (zero setup), PostgreSQL em container (setup local trivial com Docker), PostgreSQL gerenciado (custo).

## Decisao

Usar PostgreSQL 16 via Docker desde o primeiro dia, em desenvolvimento, testes e producao.

## Razoes

- SQLite diverge em tipos (NUMERIC em SQLite e dinamico), locks (write lock no arquivo inteiro), constraints (CHECK mais permissivo) e funcionalidades (RETURNING parcial).
- Testar em SQLite esconde bugs que aparecem em Postgres: divergencia de NUMERIC, ON DELETE RESTRICT em FKs compostas, lower() em indices funcionais.
- Docker torna o setup de Postgres local trivial. Nao ha mais custo de "nao ter Postgres instalado".
- O CI roda Postgres em service container. Producao usa Postgres gerenciado em plano gratuito (Neon, Supabase, Railway).

## Consequencias

- O dev precisa ter Docker instalado. Documentado no README.
- Testes de integracao contra Postgres real sao mais lentos que SQLite em memoria.
- Ganho: os testes testam o que roda em producao. Se passou, e porque funciona.