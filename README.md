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

> Num projeto com o fluxo do time ligado (`--fluxo-do-time`), a guarda só deixa criar subagente pelo
> caminho product-owner → devops → executores. Para rodar este agente sozinho ali, use
> `claude --agent qa` (a sessão inteira vira o agente) ou um projeto sem a guarda; o pedido
> "crie um subagente do tipo qa" só passa quando vem de quem pode chamá-lo.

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

O handoff do exemplo usa `agent` e `status: completed`, como a ficha do QA espera. No time, quem
chama o QA é o devops, que converte o envelope do frontend-code (`ok`/`parcial`, sem `agent`) para
esse formato antes de repassar.

## Fluxo do time, cada agente no seu contexto

O fluxo começa no **product-owner**, que fecha o escopo (o MVP) e manda o pacote ao **devops**. O
devops é o único que atribui tarefas aos executores (**frontend-autoral**, **frontend-code**,
**qa**) e devolve ao PO o relatório, que o PO aceita ou devolve. Cada agente roda no próprio
contexto: quem verifica não escreveu o código e quem aceita não fez a entrega.

```text
pessoa ─▶ product-owner ──pacote──▶ devops ──tarefa──▶ frontend-autoral
              ▲                       │    ──tarefa──▶ frontend-code
              └──────relatório────────┘    ──handoff─▶ qa (verifica o que o frontend-code fez)
```

### Instalar o time num projeto

```bash
for repo in product-owner devops-agent frontend-autoral frontend-code qa-agent; do
  git clone https://github.com/mandasTeam/$repo ../agentes/$repo
done
for repo in product-owner frontend-autoral frontend-code qa-agent; do
  python ../agentes/$repo/tools/instalar.py . --plataforma ambas
done
python ../agentes/devops-agent/tools/instalar.py . --plataforma ambas --fluxo-do-time
```

### Como o caminho é garantido

`--fluxo-do-time` instala uma guarda (`guarda_delegacao.py`, do devops-agent) como hook
`PreToolUse` na criação de subagentes. Ela lê quem chama e quem seria criado e nega, antes de o
subagente existir, qualquer par fora de `fluxo.json`. Em erro, ela nega (falha fechada).

| Quem chama | Pode criar |
| --- | --- |
| sessão principal sem agente | só `product-owner` |
| `product-owner` | só `devops` |
| `devops` | só `frontend-autoral`, `frontend-code`, `qa` |
| qualquer outro | ninguém |

- **Claude Code:** o instalador põe em `.claude/settings.json` o hook na ferramenta `Agent`,
  `"agent": "product-owner"` (toda sessão do projeto começa como o PO) e
  `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2` (PO → devops → executor; o executor não cria ninguém).
  Conferido no Claude Code 2.1.339: product-owner → qa, devops → product-owner e qa → devops foram
  negados pela guarda; product-owner → devops e devops → qa passaram.
- **Codex:** o instalador põe o hook na ferramenta `spawn_agent` em `.codex/hooks.json` e
  `[agents] max_depth = 3` em `.codex/config.toml` (sessão principal → PO → devops → executor). O
  Codex só roda hook de projeto depois que você o aprova: aprove o `guarda_delegacao.py` na
  primeira abertura. Formato conferido no código-fonte do Codex, **não executado** (o CLI do Codex
  não pôde ser instalado na sessão de validação).
- As skills instaladas só entram pelo agente dono delas: no Claude Code o `SKILL.md` instalado
  ganha `disable-model-invocation: true`, e no Codex a skill ganha `agents/openai.yaml` com
  `allow_implicit_invocation: false`. A sessão principal não carrega a skill do QA e "vira" o QA.

A guarda controla quem delega para quem; ela não impede uma sessão de editar arquivos por conta
própria. Por isso a sessão principal é o próprio PO, cuja ficha manda código, CI e deploy ao devops.

### Usar

**Claude Code:** abra o projeto (`claude`) e fale com o PO, que já é a sessão:

```text
Quero que o cardápio filtre os itens por categoria. Monte o MVP, mande ao devops e faça o aceite.
```

**Codex:** abra o projeto (`codex`) e peça à sessão para criar o PO:

```text
Crie um subagente do tipo product-owner e passe a ele: quero que o cardápio filtre os itens por categoria. Monte o MVP, mande ao devops e faça o aceite.
```

### Contratos entre os agentes

- PO → devops: o "Pacote de escopo" da ficha do PO, no campo `pacote` da entrada do devops.
- devops → frontend-code: a atribuição da ficha do frontend-code (`task_id` = T#, `approved_spec`
  com os critérios literais do pacote, `ownership`).
- devops → qa: a entrada da ficha do qa; o devops converte o handoff do frontend-code (acrescenta
  `"agent": "frontend-code"`, mapeia `ok` → `completed` e `parcial` → `partial`).
- devops → PO: o "Relatório" da ficha do PO em `resultado.mensagem`, com `destino: "product-owner"`.
- Toda chamada entre agentes leva o aviso "Chamada de orquestrador: responda só com o objeto JSON
  da seção Saída da sua ficha".
