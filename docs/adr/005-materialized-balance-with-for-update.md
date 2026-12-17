# ADR-005: Saldo materializado com SELECT ... FOR UPDATE

## Status

Aceita.

## Contexto

Ate o Marco 9, o saldo por conta (GET /accounts/{id}/balance) era calculado por agregacao a cada chamada:

    SELECT COALESCE(SUM(CASE WHEN type='INCOME' THEN amount ELSE -amount END), 0)
    FROM transactions
    WHERE account_id = :id

Isso e sempre correto, mas fica mais lento com o volume de transacoes - o custo e O(n) no numero de lancamentos da conta. Atualizar saldos via concorrencia (duas transferencias simultaneas na mesma conta) exigiria lock mesmo sem coluna.

## Decisao

Adicionar uma coluna balance NUMERIC(14,2) NOT NULL DEFAULT 0 em accounts, atualizada atomicamente a cada lancamento e a cada transferencia, sob lock de linha (SELECT ... FOR UPDATE). O GET /accounts/{id}/balance passa a ler a coluna (O(1)).

### Lock order para evitar deadlock

Transferencia entre A e B precisa travar as duas contas. Se dois pedidos A->B e B->A chegam juntos e cada um trava a primeira conta que ve, deadlock. Solucao: lock_two_accounts faz dois SELECT ... FOR UPDATE em ordem crescente de UUID. Ambos os pedidos travam o menor id primeiro; um espera, nao ha ciclo.

### Pontos de escrita atualizados

- TransactionService.create: trava a conta, cria a transacao, aplica +amount (INCOME) ou -amount (EXPENSE)
- TransactionService.delete: trava, aplica delta inverso, deleta
- TransferService.create: trava as duas em ordem de id, cria as duas pernas, aplica -amount na origem e +amount no destino
- TransferService.delete: trava as duas, aplica delta inverso, deixa o CASCADE apagar as pernas
- TransactionService.update: nao mexe em saldo (so descricao/categoria; amount e type sao imutaveis)

## Consequencias

### Positivas

- GET /accounts/{id}/balance e O(1).
- Teste de concorrencia (test_concurrent_transfers_preserve_balance) prova que duas transferencias simultaneas nao perdem update. Sem FOR UPDATE, uma leria o saldo antigo, a outra tambem, ambas escreveriam o mesmo valor - a coluna ficaria inconsistente. Com o lock, a segunda espera e le o saldo ja atualizado.
- A historia de entrevista e boa: "comecei com agregacao, medi o custo, migrei para coluna com FOR UPDATE, provei a concorrencia com teste".

### Negativas / cuidados

- Consistencia entre coluna e transacoes: se algum codigo escrever em transactions sem passar por um dos services acima (ex.: script de seed que insere direto), a coluna diverge. Mitigacao: o teste test_balance_column_matches_aggregation valida a coluna contra a agregacao apos varios ciclos. Uma futura verificacao periodica poderia comparar as duas em background.
- Migracao de dados existentes: a migracao faz backfill com SUM sobre as transacoes existentes. Em bases com muitas transacoes, a migracao demora (o UPDATE e full-scan). Para o MVP, irrelevante; em producao grande, seria feita em batches ou com janela de manutencao.
- Banco de dados real: o FOR UPDATE no Postgres e row-level. Numa base com READ COMMITTED (default), o SELECT ... FOR UPDATE bloqueia leituras e escritas na linha ate o commit. O app usa o default, entao funciona.
- Volume: cada transferencia atualiza 2 contas e 2 transacoes na mesma transacao de banco. O custo e 4 operacoes + o lock. Aceitavel para o dominio.

## Alternativas consideradas

- Manter a agregacao: correto, simples, mas O(n) por leitura. Para MVP, era aceitavel; para evolucao, mostra que voce mediu o problema.
- Contador em memoria (Redis): rapido mas sem persistencia; inconsistente em crash.
- Trigger no banco: atualiza a coluna automaticamente em INSERT/UPDATE/DELETE em transactions. Mais robusto contra escritas diretas, mas: (a) logica fica escondida no banco, (b) dificil de testar, (c) o projeto e de portfolio - a logica no service e mais legivel e testavel. Escolhemos o service.

## Testes

- tests/test_balance_consistency.py::test_balance_column_matches_aggregation - apos income, expense, delete e transfer, coluna == agregacao
- tests/test_balance_concurrency.py::test_concurrent_transfers_preserve_balance - duas transferencias simultaneas, saldo final exato
- tests/test_balance_concurrency.py::test_concurrent_income_and_expense_same_account - income e expense simultaneos na mesma conta, sem lost update