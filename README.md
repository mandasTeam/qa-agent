<p align="center">
  <img src="assets/qa-agent.svg" width="100%" alt="qa-agent, do mandasTeam. Do critério ao veredito, com prova. Agente de QA com skill no formato SKILL.md e arquivos para Claude Code e Codex. Ele escreve os testes que faltam no backend e no frontend, roda os gates na revisão entregue e devolve ao DevOps um veredito por critério de aceite, com o comando e a saída de cada prova. Como funciona: entrada, escopo, revisão, rastreio, testes, gates, falhas, veredito. Seis saídas: ok, parcial, entrada inválida, fora de escopo, falhou e escalar. Código de produção, CI e deploy ficam com os agentes de código e o DevOps. O que sai: testes nas pastas de teste, o veredito em JSON com cada gate, os logs da rodada e os defeitos com arquivo, linha e responsável. Instalação: clone o repo, copie .claude/agents/qa.md ou .codex/agents/qa.toml para os agentes e skills/qa para as skills (Claude Code, Codex ou outro que leia SKILL.md). Licença MIT.">
</p>

## Instalação num projeto

Requer Python 3.11+ e um clone deste repositório fora do projeto. A ficha
[`skills/qa/agente.md`](skills/qa/agente.md) é a fonte única; `.claude/agents/qa.md` e
`.codex/agents/qa.toml` são gerados a partir dela.

```bash
git clone https://github.com/mandasTeam/qa-agent ../agentes/qa-agent
cd <raiz-do-projeto>
python ../agentes/qa-agent/tools/instalar.py . --plataforma claude   # ou codex, ou ambas
```

| Plataforma | Agente | Skill (com `references/` e `scripts/`) |
| --- | --- | --- |
| Claude Code | `.claude/agents/qa.md` | `.claude/skills/qa/` |
| Codex | `.codex/agents/qa.toml` | `.agents/skills/qa/` |

- A skill fica ao lado do agente, na pasta que cada ferramenta lê; o agente gerado diz onde procurar
  os scripts. Os scripts precisam só de Python 3.10+.
- Instalação de usuário, para todos os projetos: `python tools/instalar.py ~ --plataforma ambas`.
- No Codex, `.codex/agents/` só carrega em projeto confiável (`trust_level = "trusted"`).
- Acrescente `.qa/` ao `.gitignore` do projeto: é onde ficam os logs de cada rodada.

**Atualizar:** `git -C ../agentes/qa-agent pull` e o mesmo comando. Ele sobrescreve o que instalou,
apaga o que saiu do pacote e para diante de arquivo de outra origem (`--forcar` sobrescreve). A lista
fica em `.claude/.mandasteam/qa-agent.json` e `.codex/.mandasteam/qa-agent.json`.

## Rodar só este agente

O QA vale porque não escreveu o código que verifica: chame-o como subagente, nunca peça à sessão
que implementou para "fazer o papel de QA".

**Claude Code:**

```text
Use o subagente qa para verificar a branch feat/filtro contra main. Critério R1.1: com "Bebidas" escolhida, só itens de Bebidas aparecem. Ele pode escrever testes só em src/**/*.test.ts.
```

Também com `@"qa (agent)"` ou `claude --agent qa`.

**Codex:**

```text
Crie um subagente do tipo qa e peça a ele: verificar a branch feat/filtro contra main ... (o mesmo pedido)
```

### Chamada de um orquestrador

Entrada e saída são as da [ficha](skills/qa/agente.md#entrada). A ficha já manda responder só com o
JSON; o aviso de orquestrador abaixo não atrapalha e mantém o padrão do time.

```bash
cat > entrada-qa.json <<'JSON'
{
  "task_id": "CARD-12",
  "rodada": 1,
  "max_rodadas": 3,
  "approved_spec": {"source": "issue #12", "requirements": [{"id": "R1", "text": "Filtrar por categoria", "acceptance": ["R1.1 — com 'Bebidas' escolhida, só itens de Bebidas aparecem"]}]},
  "project": {"root": "/caminho/absoluto/do/projeto", "base_ref": "main", "head_ref": "feat/filtro"},
  "ownership": {"test_paths": ["src/**/*.test.ts"], "excluded_paths": ["src/**"]},
  "handoffs": [{"agent": "frontend-code", "status": "completed", "files": [{"path": "src/catalog-filter.ts", "change": "modified", "requirement_ids": ["R1"]}], "checks": []}]
}
JSON

claude -p --agent qa --output-format json \
  "Chamada de orquestrador: responda só com o objeto JSON da seção Saída da sua ficha. Entrada: $(cat entrada-qa.json)" \
  | jq -r .result > veredito.json

codex exec --output-last-message veredito.json \
  "Crie um subagente do tipo qa e repasse a entrada abaixo. Devolva só o JSON que ele responder. Entrada: $(cat entrada-qa.json)"
```

A saída traz `status`, `resultado.veredito` (`aprovado | reprovado | null`), `criterios`, `gates`,
`defeitos` (com `responsavel`) e `testes_escritos`. `reprovado` volta ao agente de código com
`rodada + 1` e o `historico`; `aprovado` vai como evidência ao aceite do PO.

O handoff do exemplo usa `agent` e `status: completed`, como a ficha do QA espera. A ficha atual do
frontend-code devolve `status: ok | parcial` e não tem `agent`: até essa diferença ser decidida, o
orquestrador acrescenta `agent` e converte o estado ao repassar (veja o fluxo abaixo).

## Fluxo do time, cada agente no seu contexto

O ganho do time vem da independência: quem verifica não escreveu o código e quem aceita não fez a
entrega. Por isso cada papel roda como um agente separado, com o próprio contexto, e só o
orquestrador vê o conjunto. Instale cada agente a partir do próprio repositório no mesmo projeto:

```bash
for repo in devops-agent frontend-autoral frontend-code qa-agent; do
  git clone https://github.com/mandasTeam/$repo ../agentes/$repo
done
python ../agentes/devops-agent/tools/instalar.py . --plataforma ambas
python ../agentes/frontend-autoral/tools/instalar.py . --plataforma ambas --agente frontend-autoral
python ../agentes/frontend-code/tools/instalar.py . --plataforma ambas
python ../agentes/qa-agent/tools/instalar.py . --plataforma ambas
```

O `frontend-code` existe em dois repositórios com fichas diferentes; o comando acima instala o do
repositório próprio e só o `frontend-autoral` do outro. Se os dois tentarem pôr o mesmo arquivo, o
instalador para sem sobrescrever. O `product-owner` ainda não tem instalador: copie a ficha e as
skills `po-*` à mão nas mesmas pastas (`.claude/agents/`, `.claude/skills/`, `.codex/agents/`,
`.agents/skills/`) até o repositório dele ganhar os adaptadores.

O orquestrador é a sessão principal do Claude Code ou do Codex (ou um script com `claude -p` /
`codex exec`). Ele não faz o trabalho dos agentes: monta a entrada de cada um, chama, valida o JSON
de saída e decide o próximo passo pelo `status` e pelo `destino`.

| Etapa | Agente | Recebe | Devolve | Próximo passo |
| --- | --- | --- | --- | --- |
| 1 | `product-owner` | pedido do solicitante | especificação com requisitos e critérios de aceite | aprovada → 2 |
| 2 | `devops` | especificação, repositório, referência | ambiente, branch, CI e gates prontos; pendências | `ok` → 3 |
| 3a | `frontend-autoral` | tarefa visual, conteúdo real | `DESIGN.md`, interface, screenshots, portão | `destino: frontend-code` → 3b |
| 3b | `frontend-code` | `approved_spec`, `ownership`, `design_contract` | diff por arquivo, `checks`, `requirements` | `ok`/`parcial` → 4 |
| 4 | `qa` | `approved_spec`, `project`, `ownership.test_paths`, handoffs da etapa 3 | veredito por critério e gate | `reprovado` → volta a 3b com `rodada + 1`; `aprovado` → 5 |
| 5 | `product-owner` | especificação + relatório do QA | aceite ou recusa por critério | fim, ou nova rodada |

As linhas do `product-owner` não foram conferidas com a ficha dele nesta revisão (o repositório não
estava acessível); confira o contrato em [product-owner](https://github.com/mandasTeam/product-owner).

Regras do orquestrador:

- Uma chamada nova por etapa, sem reaproveitar a conversa de outro agente. No Claude Code, cada
  subagente já roda em contexto próprio; com `claude -p`/`codex exec`, cada comando é um processo.
- Diga sempre que a chamada é de orquestrador e peça só o JSON da seção Saída: sem isso, as fichas
  respondem em prosa, porque o mesmo agente atende pessoas em chat.
- Passe adiante só os campos do contrato. O QA não recebe a conversa do frontend-code, só o handoff.
- O QA não lembra de rodadas anteriores: o orquestrador manda `rodada`, `max_rodadas` e `historico`.
- `escalar` e `destino: humano` param o fluxo até uma pessoa decidir.

Lacunas conhecidas entre os contratos (abertas para decisão, não resolvidas aqui): as fichas do QA e
do frontend-code tratam o DevOps como orquestrador, mas a ficha do DevOps não descreve distribuir
tarefas; o QA espera o handoff do frontend-code com `agent` e estados `completed/partial`, e a ficha
atual do frontend-code devolve o envelope com `status: ok | parcial` e sem `agent`. Até a decisão, o
orquestrador acrescenta `"agent": "frontend-code"` ao handoff que repassa ao QA e trata `ok` como
`completed` e `parcial` como `partial`.
