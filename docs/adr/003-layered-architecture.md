# ADR-003: Camadas router/service/repository

## Status

Aceita.

## Contexto

Organizacao de codigo backend. Alternativas: tudo nos routers, camadas simples (router -> service -> repository), Clean/Hexagonal completa.

## Decisao

Camadas simples: router -> service -> repository, organizado por dominio (auth/, accounts/, transactions/...), nao por tipo (routers/, services/, models/).

## Razoes

- Tudo no router mistura HTTP com regra de negocio. Testar regra de negocio exige subir a API.
- Clean/Hexagonal completa dobra o numero de classes sem ganho proporcional em dominio pequeno.
- Camadas simples capturam o essencial: SQL num lugar, regra de negocio em outro, HTTP em outro.
- Por dominio (e nao por tipo): para entender "transferencias", voce abre uma pasta (transactions/), nao cinco.

## Consequencias

- Um pouco mais de arquivos que "tudo no router". Compensado pela testabilidade.
- Repositorios podem virar repasse de session.get() se nao tomarmos cuidado. Regra pratica: se um metodo de repositorio tem uma linha e nenhum filtro, provavelmente nao precisa existir.
- Servico nao conhece HTTP. Excecoes de dominio sao traduzidas em handlers globais.