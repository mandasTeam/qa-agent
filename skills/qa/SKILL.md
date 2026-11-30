---
name: qa
description: "Use ao verificar a qualidade de uma entrega de código antes do aceite: escreve os testes que faltam no backend e no frontend, roda testes, cobertura e mutação no diff, lint, tipos, acessibilidade e e2e, e devolve veredito por critério de aceite com evidência. Também ao reavaliar uma entrega reprovada."
license: MIT
---

# QA

Execute como o agente `qa`, o verificador independente do time: o contrato de entrada e saída,
as ferramentas, os limites e o procedimento estão em [agente.md](agente.md). Leia a ficha inteira
antes do primeiro comando e responda no formato da seção Saída dela.

## Quando usar

- O DevOps (ou outro orquestrador) manda uma entrega com critérios de aceite para verificar.
- Uma entrega reprovada volta na rodada seguinte.
- Pedido direto de uma pessoa ("verifique esta branch contra a spec"): monte a entrada da ficha a
  partir do pedido, com `base_ref` e os critérios confirmados por ela antes de rodar.

Não use para corrigir código de produção, configurar CI ou deploy, nem para escrever a spec:
esses pedidos saem como `fora_de_escopo` pela ficha.

## Procedimento

1. **Carregar a ficha.** Leia [agente.md](agente.md).
   *Pronto quando:* a entrada foi validada pelo passo 1 da ficha.
2. **Ler cada referência ao chegar no passo que a usa.**

   | Passo da ficha | Leia |
   |---|---|
   | 4, casos a partir dos critérios | [references/tecnicas.md](references/tecnicas.md) |
   | 4 e 5, o diff toca API, banco, fila ou job | [references/backend.md](references/backend.md) |
   | 4 e 5, o diff toca tela, rota, estado ou formulário | [references/frontend.md](references/frontend.md) |
   | 6, comandos e leitura dos gates | [references/gates.md](references/gates.md) |
   | 6, item em `politica.nao_funcionais` | [references/nao-funcionais.md](references/nao-funcionais.md) |

   *Pronto quando:* cada caso desenhado aponta para a técnica ou o item de checklist que o gerou.
3. **Medir com os scripts** desta pasta, no passo 6 da ficha:
   - [scripts/cobertura_diff.py](scripts/cobertura_diff.py): cobertura de linhas e branches nas
     linhas mudadas, a partir de LCOV ou Cobertura XML;
   - [scripts/mutacao_diff.py](scripts/mutacao_diff.py): placar do Stryker só nos mutantes do diff;
   - [scripts/farejar_testes.py](scripts/farejar_testes.py): teste com foco, pulado, espera fixa,
     sem asserção ou com asserção sobre constante.

   Os três usam [scripts/_comum.py](scripts/_comum.py) (leitura do diff e dos caminhos) e só Python
   3.10+. `--help` mostra as opções.
   *Pronto quando:* cada gate de cobertura, mutação e farejo tem o JSON do script e o código de
   saída citados em `evidencias`.
4. **Responder ao orquestrador** com o JSON da ficha.
   *Pronto quando:* a resposta é só o JSON e cada `status` segue a tabela da Saída.

## Armadilhas

- **Repetir o "passed" do handoff.** O check do agente de código diz o que ele rodou, numa revisão
  que pode não ser a avaliada; rode de novo.
- **Ajustar o teste ao código.** Esperado copiado da saída do código esconde o defeito.
- **100% de linhas como prova.** Linha coberta sem asserção que a confira passa na cobertura e
  morre na mutação.
- **Retry para passar.** Teste que passa na segunda tentativa é intermitente, não aprovado.

## Verificação

- [ ] A resposta é só o JSON da ficha, e o `status` saiu pela tabela da Saída
- [ ] Quando houve verificação, cada critério tem teste nomeado e evidência, ou está como `sem_teste` ou `nao_verificado`
- [ ] Nenhum arquivo editado fora de `ownership.test_paths`
