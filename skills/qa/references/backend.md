# Checklist de backend

Leia no passo 4 quando o diff toca API, serviço, banco, fila ou job. Cada linha vira caso só
quando o diff mexe naquilo; o resto é ruído.

## API

- **Contrato**: status, corpo e cabeçalhos conferidos contra o esquema (OpenAPI, tipo
  compartilhado, Pact). Campo novo opcional não quebra cliente antigo; campo removido é mudança
  incompatível e vai para `pendencias` se o critério não a autoriza.
- **Validação**: cada campo obrigatório ausente, tipo errado, fora da faixa e tamanho máximo →
  4xx com a mensagem do critério; nada chega ao banco.
- **Erros**: recurso inexistente (404), conflito (409), regra violada (422), dependência fora
  (5xx com corpo controlado, sem stack trace nem segredo).
- **Autenticação e autorização**: sem token, token expirado, papel sem permissão, id de recurso
  de outro usuário (IDOR). Cada um no status certo, sem vazar se o recurso existe.
- **Idempotência**: repetir POST ou PUT com a mesma chave não duplica efeito; retry de cliente
  depois de timeout é o caso real.
- **Paginação e filtros**: página vazia, última página, limite máximo, ordenação estável.
- **Limite de taxa**, quando a política ou o critério fala dele.

## Dados

- **Migração**: sobe num banco com dados de exemplo, desce (quando o projeto tem `down`) e sobe
  de novo; coluna nova com default em tabela que já tem linhas.
- **Transação**: falha no meio não deixa metade gravada.
- **Concorrência**: duas requisições na mesma linha (estoque, saldo, cupom de uso único) — teste
  com chamadas paralelas e asserção no estado final.
- **Dinheiro e tempo**: centavos inteiros ou decimal, nunca ponto flutuante na conta; datas em UTC
  na gravação e no fuso do critério na regra ("validade até 31/01" termina quando, e onde?).
- **Dado pessoal**: o que o critério não pede não sai na resposta nem no log.

## Segurança no código mudado

- Entrada que vira SQL, comando, caminho de arquivo, template ou URL: teste com carga de injeção
  e asserção de que ela é tratada como texto.
- Segredo, token e senha fora de log, de mensagem de erro e de resposta.
- Dependência nova: `npm audit`, `pip-audit`, `osv-scanner` ou o scanner que o projeto já usa;
  vulnerabilidade alta ou crítica alcançável vai para `defeitos` com o identificador do aviso.

## Ambiente de teste

- Banco, fila e serviços de teste sobem pelo que o projeto já tem (compose, Testcontainers,
  script). Não suba serviço apontando para produção nem use credencial real.
- Serviço externo (pagamento, e-mail) por dublê ou sandbox do fornecedor, com o contrato da
  resposta conferido.
- Relógio injetado ou congelado em toda regra com data.
