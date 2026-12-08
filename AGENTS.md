# Para quem mantém este repositório

O produto é a skill em `skills/qa/`: a ficha `agente.md` (contrato, ferramentas, procedimento e
limites do agente `qa`), o `SKILL.md` que a carrega, as referências e os scripts. O resto prova que
ela funciona e gera os arquivos de cada plataforma.

## Comandos

```bash
python -m unittest discover -s tests                 # scripts da skill, sem rede, com relatórios reais
python tools/gerar_adaptadores.py                    # regenera .claude/agents/qa.md e .codex/agents/qa.toml
python tools/gerar_adaptadores.py --verificar        # a CI roda este: falha se divergirem da ficha
python tools/instalar.py <projeto> --plataforma ambas      # instala agente e skill num projeto de teste
python tools/build_banner.py --readme                # regenera a folha do README e o alt (pip install -r tools/requirements.txt)
python tools/gerar_casos.py                          # regenera evals/casos.json e evals/dubles/ a partir de um lugar só
```

A ficha é a fonte única. `.claude/agents/qa.md` e `.codex/agents/qa.toml` não se editam à mão.
A ficha é auditada com o `scripts/auditar_agente.py` do
[agent-author](https://github.com/mandasTeam/agent-author), e a skill com o `tools/auditar_skill.py`
de lá:

```bash
python <agent-author>/skills/agent-author/scripts/auditar_agente.py skills/qa/agente.md
python <agent-author>/tools/auditar_skill.py skills/
```

O auditor do agente dá um INFO por não achar `evals/` ao lado da ficha: os casos ficam na raiz,
fora da pasta que se instala, para o agente não carregar as checagens.

## Ao mudar a ficha

A versão atual é a linha de base. Copie `skills/qa/` para uma pasta de trabalho fora do repo antes
de editar.

1. Rode cada caso de `evals/casos.json` com a versão atual e com a nova, cada execução num
   subagente de contexto limpo que recebe só a pasta da skill, `entrada.json` (o `prompt` do caso)
   e uma cópia do dublê. Nunca o `casos.json`, que entrega as checagens.
2. Rubricas: um avaliador diferente do executor, sem saber qual configuração lê.
3. Pontue com o `pontuar_evals.py` do agent-author:
   `python <agent-author>/skills/agent-author/scripts/pontuar_evals.py <rodada> --casos evals/casos.json`.
4. Nenhum caso pior; o relatório diz o que é estimativa.

Os dublês descrevem o projeto fictício "loja" (monorepo com `api/` em Node e `web/` em React) e
as respostas de cada comando, e saem de `tools/gerar_casos.py`. Mudou um caso: edite o gerador,
rode e confira que a entrada, os arquivos e as regras do dublê não se contradizem. As rodadas acharam dois erros nossos desse tipo: o teste do carrinho
esperava um desconto que o R1 não dava, e o farejo seguia acusando a espera fixa depois de o teste
ser corrigido.

## Scripts e fixtures

As fixtures de `tests/fixtures/` saíram de ferramentas de verdade (versões no topo de
`tests/test_scripts.py`). Ao trocar uma, gere de novo com a ferramenta e ajuste os números
esperados à mão, contando as linhas do diff.

## De onde veio cada regra

| Fonte | O que entrou | O que ficou de fora e por quê |
|---|---|---|
| `mandasTeam/agent-author` | o processo inteiro: posição no fluxo, contrato antes das instruções, envelope com `status`, maker-checker com `rodada` e limite, linha de base genérica, casos com dublês, auditoria, tradução por adaptador, olhos frescos | — |
| `mandasTeam/frontend-code` (em `frontend-autoral`), contrato de orquestração | `approved_spec`, `ownership` e o handoff com `agent`, `files` e `checks` entram sem conversão; o QA lê o handoff do agente de código | os estados `completed/partial/blocked/failed` do contrato do frontend-code: o QA usa o envelope do agent-author, que o DevOps já recebe dos verificadores |
| `mandasTeam/product-owner` e `mandasTeam/devops-agent` | PO decide critério, DevOps distribui e cuida de CI e ambiente: daí os destinos `product-owner`, `devops` e o agente de código | — |
| Mochila do QA (mochiladoqa.com, página de vendas lida em 30/11/2026) | etapas de um QA sênior: critérios verificáveis antes de testar, risco antes de volume, técnicas de dados de teste, charter exploratório, defeito com passos e evidência depois de triagem, cobertura por critério de aceite no relatório, automação ajustada "até passarem ou até a falha ser do produto", pedir autorização antes de instalar | as 21 skills em si (produto pago, não lido), Gherkin e Page Objects como formato obrigatório |
| QASkills.sh, "The Complete AI QA Skills Directory" (24/03/2026) | categorias que a ficha cobre: unidade focada em comportamento, API com esquema, autenticação e contrato (OpenAPI, Pact), desempenho com orçamento e SLO, segurança (OWASP, dependências, segredos), acessibilidade (axe, teclado, contraste, WCAG) | CLI e SDK do diretório, mobile (fora do escopo backend + frontend web), escore de qualidade do diretório |
| Kimi, "Skills de IA para Teste de Software" (atualizada em 27/11/2026; página de produto) | antipadrões de teste "sempre positivo" e eliminação de intermitência (das descrições de e2e-skills e cypress-agent-skill), carga com p50/p90/p99, auditoria de vulnerabilidade de código | as skills listadas não foram abertas; nada delas foi copiado |
| `ComposioHQ/awesome-claude-skills` | TDD antes da correção (obra/superpowers), pairwise com PICT, teste de webapp com Playwright | descrições de uma linha, sem conteúdo verificado; parte da lista veio resumida pela ferramenta de leitura |
| Ferramentas usadas nas fixtures (Vitest 3.2.4, coverage.py 7.10.6, StrykerJS 9.1.1) | formato LCOV, Cobertura XML e mutation-testing-report-schema que os scripts leem; definição do placar do Stryker (Killed + Timeout sobre válidos) | opções de linha de comando de outras versões: `references/gates.md` manda conferir com `--help` |
