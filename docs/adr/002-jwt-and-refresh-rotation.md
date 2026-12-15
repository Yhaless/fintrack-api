# ADR-002: JWT curto + refresh token rotativo

## Status

Aceita.

## Contexto

Autenticacao em API REST. Alternativas: sessao stateful, JWT sem refresh, JWT + refresh opaco guardado no banco.

## Decisao

- Access token: JWT HS256, TTL 15 min, sub = user_id.
- Refresh token: string opaca (secrets.token_urlsafe(48)), guardada no banco como SHA-256. TTL 7 dias.
- Rotacao: cada uso do refresh emite um novo e revoga o anterior. Reutilizar um refresh revogado devolve 401.
- Logout: revoga o refresh. O access token continua valido ate expirar (15 min).

## Razoes

- JWT sozinho nao permite logout real nem revogacao.
- Sessao stateful funciona mas exige cookie + CSRF + store de sessoes.
- Refresh opaco (nao JWT) porque:
  - Permite revogacao real.
  - Guardado como hash: se o banco vazar, ninguem usa o token.
  - Rotacao detecta roubo.
- Access curto (15 min) limita a janela de exposicao de um access token roubado.

## Consequencias

- Apos logout, o access token continua valido por ate 15 min.
- Rotacao exige que o cliente guarde o refresh mais recente.
- Sem deteccao de roubo proativa (revogar todos os refresh do usuario quando um refresh revogado e reutilizado). Entra como diferencial futuro.