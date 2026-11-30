# Técnicas de design de casos

Leia no passo 4, ao transformar cada critério de aceite em casos. Um critério costuma pedir mais de
um caso: o "então" diz o valor; as técnicas dizem onde o código erra.

## Do critério ao caso

1. Separe o critério em **dado** (estado), **quando** (ação) e **então** (valor observável).
2. Liste as variáveis de entrada do "dado" e do "quando" (valor, papel do usuário, estado do
   recurso, data, idioma).
3. Aplique as técnicas abaixo a cada variável e combine só o que interage.
4. Cada caso diz o valor esperado, tirado do critério. Esperado copiado da saída do código não é
   oráculo: é fotografia do defeito.
5. Nome do teste com o id do critério (`R1.2 não dá desconto para 100,00`), para a
   rastreabilidade sair do próprio relatório de teste.

## Técnicas

| Técnica | Use quando | Casos que saem |
|---|---|---|
| Partição de equivalência | faixa ou categoria de entrada com o mesmo comportamento | um representante válido por partição e um por partição inválida |
| Valor-limite | regra com `>`, `≥`, `<`, `≤`, tamanho, prazo, quantidade | o limite, um passo abaixo e um acima (100,00 · 99,99 · 100,01); com dinheiro, o passo é o centavo |
| Tabela de decisão | duas ou mais condições que se combinam (cupom válido × subtotal × cliente novo) | uma coluna por combinação que muda o resultado |
| Transição de estado | recurso com ciclo de vida (pedido, sessão, assinatura) | cada transição válida e cada transição proibida a partir de cada estado |
| Pairwise | muitas variáveis independentes (navegador × idioma × moeda × plano) | todos os pares cobertos com poucos casos; ferramenta como PICT gera a matriz |
| Erro provável | campo de texto, data, número, arquivo | vazio, só espaço, muito longo, unicode e emoji, número negativo, zero, decimal com vírgula e ponto, fuso, 29/02, horário de verão |
| Negativo de segurança | rota autenticada, dado de outro usuário, entrada que vira consulta | sem token, token de outro papel, id de outro dono, injeção nos campos (ver `backend.md`) |
| Propriedade | função pura com invariante (soma, ordenação, ida e volta de serialização) | teste baseado em propriedade (fast-check, Hypothesis) com o invariante como asserção |

## Pirâmide e nível do teste

- **Unidade**: regra de negócio, cálculo, validação, formatação. Rápido e determinístico; é onde
  ficam a maioria dos casos de limite e de tabela de decisão.
- **Integração**: rota da API com banco real de teste, fila, cache, migração. Prova o contrato
  da API e a consulta.
- **Componente**: tela com Testing Library, buscando por papel e nome acessível como o usuário vê.
- **e2e**: o fluxo que só existe com navegador e todos os serviços juntos (checkout, login,
  pagamento de teste). Poucos, nos caminhos que não podem falhar.
- **Contrato**: quando backend e frontend são de agentes diferentes, o esquema (OpenAPI, Pact ou
  tipo compartilhado) testado dos dois lados.

Desça o caso ao nível mais baixo que o prova. e2e para conferir cálculo é lento e frágil; teste
de unidade para conferir que a tela anuncia o desconto não prova a tela.

## Exploração

Depois dos casos roteirizados, uma sessão curta guiada por charter ("explorar o cupom com datas
de borda e fuso") acha o que o critério não previu. Achado vira caso de teste e, se diverge do
esperado do produto, pergunta ao PO em `pendencias`, não regra inventada.
