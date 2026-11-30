#!/usr/bin/env python3
"""Cobertura de linhas e branches só no código de produção que o diff mudou.

    python cobertura_diff.py --relatorio api/coverage/lcov.info --relatorio web/coverage/lcov.info \
        --base origin/main --raiz /work/loja
    python cobertura_diff.py --relatorio coverage.xml --diff mudancas.diff --linhas 100 --branches 100

Lê LCOV (Vitest, Jest, c8, nyc, lcov do gcov) e Cobertura XML (coverage.py, coverlet, JaCoCo
convertido). Arquivo de produção mudado que não aparece em nenhum relatório entra em
`nao_instrumentados` e reprova: código fora da medição é lacuna, não 100%.

Saída: JSON em stdout. Código 0 passou · 1 não passou · 2 entrada que impede a medida.
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comum import (  # noqa: E402
    ErroDeEntrada, achar, adicionar_args_diff, eh_producao, emitir, obter_diff, pct,
    prefixos_do_relatorio, relativo,
)

# arquivo -> {"linhas": {n: hits}, "branches": {n: [cobertos, total]}}
Medida = dict[str, dict[str, dict[int, object]]]
_COND = re.compile(r"\((\d+)/(\d+)\)")


def ler_lcov(texto: str, raiz: Path) -> Medida:
    med: Medida = {}
    atual = None
    for linha in texto.splitlines():
        if linha.startswith("SF:"):
            atual = med.setdefault(relativo(linha[3:].strip(), raiz), {"linhas": {}, "branches": {}})
        elif atual is None:
            continue
        elif linha.startswith("DA:"):
            partes = linha[3:].split(",")
            n, hits = int(partes[0]), int(float(partes[1]))
            atual["linhas"][n] = max(hits, int(atual["linhas"].get(n, 0)))
        elif linha.startswith("BRDA:"):
            n, _bloco, _ramo, tomado = linha[5:].split(",", 3)
            cob, tot = atual["branches"].get(int(n), [0, 0])
            atual["branches"][int(n)] = [cob + (1 if tomado.strip() not in ("-", "0") else 0), tot + 1]
        elif linha.startswith("end_of_record"):
            atual = None
    return med


def ler_cobertura(texto: str, raiz: Path) -> Medida:
    try:
        arvore = ET.fromstring(texto)
    except ET.ParseError as e:
        raise ErroDeEntrada(f"Cobertura XML inválido: {e}") from e
    fontes = [s.text.strip() for s in arvore.iter("source") if s.text and s.text.strip()]
    med: Medida = {}
    for classe in arvore.iter("class"):
        nome = classe.get("filename", "")
        caminho = nome
        for fonte in fontes:
            cand = Path(fonte) / nome
            if cand.is_absolute():
                try:
                    caminho = cand.resolve().relative_to(raiz.resolve()).as_posix()
                    break
                except ValueError:
                    continue
        arq = med.setdefault(relativo(caminho, raiz), {"linhas": {}, "branches": {}})
        for ln in classe.iter("line"):
            n, hits = int(ln.get("number")), int(float(ln.get("hits", "0")))
            arq["linhas"][n] = max(hits, int(arq["linhas"].get(n, 0)))
            if ln.get("branch") == "true":
                m = _COND.search(ln.get("condition-coverage", ""))
                if m:
                    arq["branches"][n] = [int(m.group(1)), int(m.group(2))]
    return med


def ler_relatorio(caminho: Path, raiz: Path) -> Medida:
    if not caminho.is_file():
        raise ErroDeEntrada(f"relatório de cobertura não encontrado: {caminho}")
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    inicio = texto.lstrip()[:200]
    if inicio.startswith("<"):
        return ler_cobertura(texto, raiz)
    if "SF:" in texto:
        return ler_lcov(texto, raiz)
    raise ErroDeEntrada(f"formato não reconhecido (esperado LCOV ou Cobertura XML): {caminho}")


def medir(diff: dict[str, set[int]], relatorios: list[tuple[Medida, list[str]]],
          ignorar: list[str], lim_linhas: float, lim_branches: float) -> dict:
    arquivos, nao_instr, ignorados = [], [], []
    lc = lt = bc = bt = 0
    for caminho in sorted(diff):
        mudadas = diff[caminho]
        if not mudadas:
            continue
        if not eh_producao(caminho, ignorar):
            ignorados.append(caminho)
            continue
        par = achar(caminho, relatorios)
        achado = par[0][par[1]] if par else None
        if achado is None:
            nao_instr.append(caminho)
            continue
        execut = sorted(n for n in mudadas if n in achado["linhas"])
        descob = [n for n in execut if int(achado["linhas"][n]) == 0]
        br = {n: achado["branches"][n] for n in mudadas if n in achado["branches"]}
        br_desc = sorted(n for n, (c, t) in br.items() if c < t)
        lc += len(execut) - len(descob)
        lt += len(execut)
        bc += sum(c for c, _ in br.values())
        bt += sum(t for _, t in br.values())
        if descob or br_desc:
            arquivos.append({"path": caminho, "linhas_descobertas": descob, "branches_descobertos": br_desc})
    linhas = {"cobertas": lc, "total": lt, "pct": pct(lc, lt)}
    branches = {"cobertos": bc, "total": bt, "pct": pct(bc, bt)}
    passou = linhas["pct"] >= lim_linhas and branches["pct"] >= lim_branches and not nao_instr
    return {
        "passou": passou,
        "limites": {"linhas": lim_linhas, "branches": lim_branches},
        "linhas": linhas,
        "branches": branches,
        "arquivos": arquivos,
        "nao_instrumentados": nao_instr,
        "ignorados": ignorados,
        "sem_codigo_medido": lt == 0 and not nao_instr,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--relatorio", action="append", required=True,
                   help="LCOV ou Cobertura XML; repita para cada pacote do monorepo")
    adicionar_args_diff(p)
    p.add_argument("--linhas", type=float, default=100.0, help="mínimo de linhas no diff, em %% (padrão 100)")
    p.add_argument("--branches", type=float, default=100.0, help="mínimo de branches no diff, em %% (padrão 100)")
    p.add_argument("--ignorar", action="append", default=[],
                   help="glob de arquivo de produção a não medir (repita); cada uso vai para o relatório do QA")
    args = p.parse_args(argv)
    raiz = Path(args.raiz)
    try:
        diff = obter_diff(args)
        relatorios = []
        for r in args.relatorio:
            caminho = Path(r) if Path(r).is_absolute() or Path(r).exists() else raiz / r
            relatorios.append((ler_relatorio(caminho, raiz), prefixos_do_relatorio(caminho, raiz)))
    except (ErroDeEntrada, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    resultado = medir(diff, relatorios, args.ignorar, args.linhas, args.branches)
    return emitir(resultado, resultado["passou"])


if __name__ == "__main__":
    sys.exit(main())
