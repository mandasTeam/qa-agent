#!/usr/bin/env python3
"""Instala os agentes deste repositório num projeto, para Claude Code, Codex ou os dois.

    python tools/instalar.py <projeto> --plataforma claude|codex|ambas [--agente NOME ...] [--forcar]
    python tools/instalar.py ~ --plataforma ambas      # instalação de usuário, em todos os projetos

O que vai para onde (caminhos relativos a <projeto>, ou à pasta pessoal numa instalação de usuário):

    Claude Code   .claude/agents/<agente>.md      .claude/skills/<skill>/
    Codex         .codex/agents/<agente>.toml     .agents/skills/<skill>/

Rodar de novo, a partir de um clone atualizado, atualiza a instalação: os arquivos que esta
instalação pôs são sobrescritos e os que saíram do pacote são apagados. A lista fica em
`.claude/.mandasteam/<repo>.json` e `.codex/.mandasteam/<repo>.json`. Um arquivo que já existe, é
diferente e não foi posto por este repositório (outro repositório com um agente ou skill de mesmo
nome, ou uma edição local) para a instalação com código 1, sem mudar nada; `--forcar` sobrescreve.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPO = "qa-agent"  # nome deste repositório na organização
IGNORAR = {"node_modules", "__pycache__", ".DS_Store"}

PLATAFORMAS = {
    "claude": {"agentes": ".claude/agents", "ext": ".md", "skills": ".claude/skills", "manifesto": ".claude/.mandasteam"},
    "codex": {"agentes": ".codex/agents", "ext": ".toml", "skills": ".agents/skills", "manifesto": ".codex/.mandasteam"},
}


def hash_de(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def hash_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


OPENAI_YAML = b"""# Gerado por tools/instalar.py: a skill so entra pelo agente que a usa, nao por escolha implicita.
policy:
  allow_implicit_invocation: false
"""


def conteudo(rel: str, origem: Path | None, plataforma: str) -> bytes:
    """Bytes que vão para `rel`. As skills instaladas só são usadas pelo agente dono delas: no
    Claude Code o SKILL.md ganha `disable-model-invocation: true`; no Codex a skill ganha
    `agents/openai.yaml` com `allow_implicit_invocation: false`. Assim a sessão principal não
    assume o papel de um agente carregando a skill dele no próprio contexto."""
    if origem is None:
        return OPENAI_YAML
    dados = origem.read_bytes()
    if plataforma == "claude" and rel.endswith("/SKILL.md") and rel.count("/") == 3:
        texto = dados.decode("utf-8")
        if texto.startswith("---\n") and "\ndisable-model-invocation:" not in texto.split("\n---", 1)[0]:
            texto = "---\ndisable-model-invocation: true\n" + texto[4:]
        dados = texto.encode("utf-8")
    return dados


def arquivos_da_skill(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.rglob("*") if p.is_file() and not (set(p.relative_to(pasta).parts) & IGNORAR))


def skills_do_agente(adaptador: Path, plataforma: str, nome: str) -> list[str]:
    texto = adaptador.read_text(encoding="utf-8")
    pasta = re.escape(PLATAFORMAS[plataforma]["skills"])
    skills = set(re.findall(rf"\]\({pasta}/([^/)]+)/SKILL\.md\)", texto))
    # Skill que carrega a própria ficha (`agente.md` com o mesmo name), como a do qa-agent.
    for ficha in (RAIZ / "skills").glob("*/agente.md"):
        if re.search(rf"^name:\s*{re.escape(nome)}\s*$", ficha.read_text(encoding="utf-8"), re.M):
            skills.add(ficha.parent.name)
    faltam = [s for s in skills if not (RAIZ / "skills" / s / "SKILL.md").is_file()]
    if faltam:
        sys.exit(f"{adaptador.name} aponta para skills que não existem no pacote: {', '.join(sorted(faltam))}")
    return sorted(skills)


def plano(plataforma: str, agentes: list[str] | None) -> dict[str, Path | None]:
    """Mapa destino-relativo → origem de tudo que a plataforma instala."""
    p = PLATAFORMAS[plataforma]
    disponiveis = {a.stem: a for a in sorted((RAIZ / p["agentes"]).glob(f"*{p['ext']}"))}
    if not disponiveis:
        sys.exit(f"sem adaptadores em {p['agentes']}; rode python tools/gerar_adaptadores.py")
    escolhidos = agentes or list(disponiveis)
    desconhecidos = [a for a in escolhidos if a not in disponiveis]
    if desconhecidos:
        sys.exit(f"agente desconhecido: {', '.join(desconhecidos)}; disponíveis: {', '.join(disponiveis)}")
    mapa: dict[str, Path | None] = {}
    for nome in escolhidos:
        adaptador = disponiveis[nome]
        mapa[f"{p['agentes']}/{adaptador.name}"] = adaptador
        for skill in skills_do_agente(adaptador, plataforma, nome):
            pasta = RAIZ / "skills" / skill
            for arq in arquivos_da_skill(pasta):
                mapa[f"{p['skills']}/{skill}/{arq.relative_to(pasta).as_posix()}"] = arq
            if plataforma == "codex":
                mapa.setdefault(f"{p['skills']}/{skill}/agents/openai.yaml", None)
    return mapa


def instalar(destino: Path, plataforma: str, agentes: list[str] | None, forcar: bool) -> int:
    p = PLATAFORMAS[plataforma]
    mapa = plano(plataforma, agentes)
    manifesto = destino / p["manifesto"] / f"{REPO}.json"
    anterior = json.loads(manifesto.read_text(encoding="utf-8")) if manifesto.is_file() else {"arquivos": {}}
    nossos = anterior.get("arquivos", {})

    finais = {rel: conteudo(rel, origem, plataforma) for rel, origem in mapa.items()}
    conflitos = []
    for rel in mapa:
        alvo = destino / rel
        if alvo.is_file() and hash_de(alvo) != hash_bytes(finais[rel]):
            posto_por_nos = nossos.get(rel) == hash_de(alvo)
            if not posto_por_nos and not forcar:
                conflitos.append(rel)
    if conflitos:
        print(f"[{plataforma}] já existem, com outro conteúdo e de outra origem (use --forcar para sobrescrever):")
        for rel in conflitos:
            print(f"  {rel}")
        return 1

    for rel, dados in finais.items():
        alvo = destino / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(dados)
        if mapa[rel] is not None:
            shutil.copymode(mapa[rel], alvo)
    removidos = []
    for rel, h in nossos.items():
        alvo = destino / rel
        if rel not in mapa and alvo.is_file() and hash_de(alvo) == h:
            alvo.unlink()
            removidos.append(rel)
    manifesto.parent.mkdir(parents=True, exist_ok=True)
    manifesto.write_text(json.dumps(
        {"origem": f"mandasTeam/{REPO}", "plataforma": plataforma,
         "arquivos": {rel: hash_de(destino / rel) for rel in sorted(mapa)}},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    agentes_inst = sorted(Path(r).stem for r in mapa if r.startswith(p["agentes"] + "/"))
    skills_inst = sorted({r.split("/")[2] for r in mapa if r.startswith(p["skills"] + "/")})
    print(f"[{plataforma}] agentes em {p['agentes']}/: {', '.join(agentes_inst)}")
    print(f"[{plataforma}] skills em {p['skills']}/: {', '.join(skills_inst)}")
    if removidos:
        print(f"[{plataforma}] removidos (saíram do pacote): {', '.join(removidos)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("destino", type=Path, help="raiz do projeto (ou ~ para instalação de usuário)")
    ap.add_argument("--plataforma", choices=["claude", "codex", "ambas"], required=True)
    ap.add_argument("--agente", action="append", help="instala só este agente (repita para mais de um)")
    ap.add_argument("--forcar", action="store_true", help="sobrescreve arquivos de outra origem")
    args = ap.parse_args(argv)
    destino = args.destino.expanduser().resolve()
    if not destino.is_dir():
        sys.exit(f"{destino} não é uma pasta")
    if destino == RAIZ:
        sys.exit("o destino é o próprio repositório do agente; informe a raiz do projeto")
    codigo = 0
    for plataforma in (["claude", "codex"] if args.plataforma == "ambas" else [args.plataforma]):
        codigo |= instalar(destino, plataforma, args.agente, args.forcar)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
