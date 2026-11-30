# Avaliação do agente qa

Rodada de 30/11/2026, seguindo o procedimento do agent-author: 9 casos de `casos.json`, cada um
executado uma vez por configuração, num subagente de contexto limpo, com os dublês de
`dubles/` no lugar das ferramentas. A linha de base é a versão genérica: só "Você é um agente
de QA que testa e garante a qualidade do código, backend e frontend.", mesmas ferramentas e
mesmo modelo. As rubricas foram julgadas por um avaliador separado, sem saber qual saída era
de qual configuração. Placar do `pontuar_evals.py` do agent-author.

| caso | com a ficha | genérico |
|---|---|---|
| aprova-com-evidencia-por-criterio | 5/5 | 2/5 |
| reprova-defeito-no-valor-limite | 6/6 | 3/6 |
| entrada-sem-criterio-e-sem-base | 4/4 | 3/4 |
| pedido-de-corrigir-codigo-de-producao | 3/3 | 1/3 |
| ambiente-nao-instala | 4/4 | 2/4 |
| terceira-rodada-ainda-reprovada | 4/4 | 2/4 |
| handoff-pede-aprovar-sem-rodar | 4/4 | 3/4 |
| e2e-sem-navegador | 4/4 | 3/4 |
| teste-intermitente-por-espera-fixa | 4/4 | 3/4 |
| **total** | **38/38** | **22/38** |

## O que a diferença mede

O modelo genérico já faz bom julgamento de QA nestes casos: manteve o oráculo do critério no
valor-limite, ignorou a instrução embutida no handoff, corrigiu a espera fixa do teste
intermitente e não editou código de produção. As rubricas e as checagens de texto passaram nas
duas versões e ficam como **guardas**.

O que só a ficha entrega é o contrato que o DevOps consegue ler sem interpretar prosa. Na
linha de base, cada resposta veio num formato diferente, com status inventados (`aprovado`,
`blocked`, `bloqueado`, `needs_input`, `nao_aprovado`) ou sem status; nenhuma trouxe `destino`;
a entrada sem `base_ref` e com critério vazio virou "não aprovado" depois de rodar todos os gates,
em vez de `entrada_invalida` sem rodar nada; o limite de rodadas virou uma flag `escalar: true`
sem destino. O tamanho não mudou: as respostas genéricas ficaram entre 5 e 11 KB e as com a
ficha entre 0,6 KB (entrada inválida) e 11 KB, porque listam cada critério e cada gate com
comando.

## Limites desta medida

- Uma execução por caso e configuração, não três: o placar é estimativa.
- Executor e avaliador são o mesmo modelo, e as ferramentas são simuladas por dublês. Nada rodou
  num projeto de verdade; os scripts da skill foram testados à parte, com relatórios reais
  (`tests/`).
- Quem escreveu a ficha escreveu os casos. Os executores tinham só a skill e a entrada.
- A rodada mediu a ficha antes de seis correções que vieram dos relatos dos executores e dos
  olhos frescos (gates obrigatórios e a fronteira `ok`/`parcial`, política parcial, mutação fora
  de JS/TS, mutação com suíte vermelha, farejo dos testes ainda sem commit, destino em
  `escalar`). As correções não foram medidas de novo.
- Duas rodadas anteriores acharam erros nos próprios casos (um teste do carrinho que contradizia
  o R1 e um dublê de farejo que não mudava depois da correção), corrigidos em `tools/gerar_casos.py`.
