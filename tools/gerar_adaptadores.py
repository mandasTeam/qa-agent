#!/usr/bin/env python3
"""Gera os arquivos de agente do Claude Code e do Codex a partir da ficha.

    python tools/gerar_adaptadores.py              # escreve .claude/agents/qa.md e .codex/agents/qa.toml
    python tools/gerar_adaptadores.py --verificar  # sai com 1 se algum dos dois divergir da ficha (CI)

A ficha `skills/qa/agente.md` é a fonte única. Os dois arquivos derivam dela e não se editam à mão.
Campos que os formatos não têm (`padrao`, `modelo`, `max_iteracoes`) vão para o corpo, em texto.

Formatos conferidos:
- Claude Code: frontmatter `name`, `description`, `tools` (lista separada por vírgula), corpo como
  prompt de sistema, conforme a documentação de subagentes do Claude Code.
- Codex: `name`, `description` e `developer_instructions` num papel em `.codex/agents/<nome>.toml`
  (projeto confiável) ou `~/.codex/agents/`, conferidos em 08/12/2026 no código-fonte de openai/codex
  (commit 0471024): `name` e `developer_instructions` são obrigatórios, `description` orienta o
  `spawn_agent`. Skills de repositório no Codex ficam em `.agents/skills/<nome>/`.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FICHA = RAIZ / "skills" / "qa" / "agente.md"
CLAUDE = RAIZ / ".claude" / "agents" / "qa.md"
CODEX = RAIZ / ".codex" / "agents" / "qa.toml"
FERRAMENTAS_CLAUDE = "Read, Grep, Glob, Bash, Write, Edit"

AVISO = "<!-- Gerado por tools/gerar_adaptadores.py a partir de skills/qa/agente.md. Não edite. -->"

PASTAS = {
    "claude": "`.claude/skills/qa/` (projeto) ou `~/.claude/skills/qa/` (usuário)",
    "codex": "`.agents/skills/qa/` (projeto) ou `~/.agents/skills/qa/` (usuário)",
}

LOCALIZAR = """## Onde estão os scripts e as referências

Os caminhos `references/` e `scripts/` desta ficha são relativos à pasta da skill `qa`, a que tem
`SKILL.md` e `agente.md` (instalada a partir de mandasTeam/qa-agent por `tools/instalar.py`).
Nesta instalação ela fica em {pastas}. Sem a pasta, siga a ficha sem os scripts: meça cobertura e
mutação pelo relatório da ferramenta, linha a linha do diff, e diga em `evidencias` que mediu sem o
script.
"""


def ler_ficha() -> tuple[dict[str, str], str]:
    texto = FICHA.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", texto, re.S)
    if not m:
        sys.exit("ficha sem frontmatter")
    meta = {}
    for linha in m.group(1).splitlines():
        chave, _, valor = linha.partition(":")
        meta[chave.strip()] = valor.strip().strip('"')
    return meta, m.group(2).lstrip("\n")


def corpo(meta: dict[str, str], texto: str, plataforma: str) -> str:
    titulo, _, resto = texto.partition("\n")
    limites = (f"Padrão de orquestração: `{meta['padrao']}` (o agente é o verificador). "
               f"`max_iteracoes`: {meta['max_iteracoes']} voltas por chamada. "
               f"Modelo indicado: {meta['modelo']}, porque o trabalho é julgamento sobre critério e código.")
    return f"{titulo}\n\n{limites}\n{resto.rstrip()}\n\n{LOCALIZAR.format(pastas=PASTAS[plataforma])}"


def gerar() -> dict[Path, str]:
    meta, texto = ler_ficha()
    c, c_codex = corpo(meta, texto, "claude"), corpo(meta, texto, "codex")
    if "'''" in c_codex:
        sys.exit("a ficha tem ''' e quebraria a string literal do TOML")
    desc = meta["description"].replace('"', '\\"')
    claude = (f"---\nname: {meta['name']}\ndescription: \"{desc}\"\ntools: {FERRAMENTAS_CLAUDE}\n---\n\n"
              f"{AVISO}\n\n{c}")
    codex = (f"# Gerado por tools/gerar_adaptadores.py a partir de skills/qa/agente.md. Não edite.\n"
             f"name = \"{meta['name']}\"\ndescription = \"{desc}\"\n"
             f"developer_instructions = '''\n{c_codex}'''\n")
    return {CLAUDE: claude, CODEX: codex}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--verificar", action="store_true", help="só confere; sai com 1 se divergir")
    args = p.parse_args(argv)
    divergentes = []
    for caminho, conteudo in gerar().items():
        if args.verificar:
            if not caminho.is_file() or caminho.read_text(encoding="utf-8") != conteudo:
                divergentes.append(caminho.relative_to(RAIZ).as_posix())
        else:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(conteudo, encoding="utf-8")
            print(f"escrito {caminho.relative_to(RAIZ).as_posix()}")
    if divergentes:
        print("divergem da ficha; rode python tools/gerar_adaptadores.py: " + ", ".join(divergentes))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
