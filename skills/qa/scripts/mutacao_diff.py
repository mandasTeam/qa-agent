#!/usr/bin/env python3
"""Placar de mutação só nos mutantes que caem nas linhas que o diff mudou.

    python mutacao_diff.py --relatorio reports/mutation/mutation.json --base origin/main --minimo 80
    python mutacao_diff.py --relatorio api/reports/mutation/mutation.json \
        --relatorio web/reports/mutation/mutation.json --diff mudancas.diff

Lê o JSON do mutation-testing-report-schema, o formato do reporter `json` do Stryker
(StrykerJS, Stryker.NET). Outra ferramenta de mutação: registre o placar dela, literal, em vez de
passar por aqui.

Placar = detectados / válidos × 100, com detectados = Killed + Timeout e não detectados = Survived +
NoCoverage. CompileError, RuntimeError, Ignored e Pending ficam fora dos válidos.

Saída: JSON em stdout. Código 0 passou · 1 não passou · 2 entrada que impede a medida.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comum import (  # noqa: E402
    ErroDeEntrada, achar, adicionar_args_diff, eh_producao, emitir, obter_diff, pct,
    prefixos_do_relatorio, relativo,
)

DETECTADOS = {"Killed", "Timeout"}
NAO_DETECTADOS = {"Survived", "NoCoverage"}


def ler_relatorio(caminho: Path, raiz: Path) -> dict[str, list[dict]]:
    if not caminho.is_file():
        raise ErroDeEntrada(f"relatório de mutação não encontrado: {caminho}")
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErroDeEntrada(f"relatório de mutação não é JSON: {caminho}: {e}") from e
    if not isinstance(dados, dict) or not isinstance(dados.get("files"), dict):
        raise ErroDeEntrada(f"sem o objeto 'files' do mutation-testing-report-schema: {caminho}")
    # As chaves de 'files' são relativas a projectRoot. Com projectRoot dentro da raiz, o prefixo
    # entre os dois entra na chave; fora dela (relatório gerado em outra máquina), fica a chave
    # como veio e o casamento por prefixo ou sufixo resolve.
    prefixo = ""
    if dados.get("projectRoot"):
        rel = relativo(dados["projectRoot"], raiz)
        if not Path(rel).is_absolute() and rel not in (".", ""):
            prefixo = rel + "/"
    arquivos: dict[str, list[dict]] = {}
    for nome, info in dados["files"].items():
        chave = relativo(nome, raiz)
        if not Path(chave).is_absolute():
            chave = prefixo + chave
        arquivos[chave] = list(info.get("mutants", []))
    return arquivos


def toca(mutante: dict, linhas: set[int]) -> bool:
    loc = mutante.get("location", {})
    ini = loc.get("start", {}).get("line")
    fim = loc.get("end", {}).get("line", ini)
    if ini is None:
        return False
    return any(ini <= n <= fim for n in linhas)


def medir(diff: dict[str, set[int]], relatorios: list[tuple[dict, list[str]]],
          ignorar: list[str], minimo: float) -> dict:
    por_status: dict[str, int] = {}
    sobreviventes, sem_mutantes, fora_do_relatorio = [], [], []
    det = nao = 0
    for caminho in sorted(diff):
        linhas = diff[caminho]
        if not linhas or not eh_producao(caminho, ignorar):
            continue
        par = achar(caminho, relatorios)
        mutantes = par[0][par[1]] if par else None
        if mutantes is None:
            fora_do_relatorio.append(caminho)
            continue
        no_diff = [m for m in mutantes if toca(m, linhas)]
        if not no_diff:
            sem_mutantes.append(caminho)
        for m in no_diff:
            st = m.get("status", "?")
            por_status[st] = por_status.get(st, 0) + 1
            if st in DETECTADOS:
                det += 1
            elif st in NAO_DETECTADOS:
                nao += 1
                loc = m.get("location", {}).get("start", {})
                sobreviventes.append({
                    "arquivo": caminho, "linha": loc.get("line"), "coluna": loc.get("column"),
                    "mutador": m.get("mutatorName"), "substituicao": m.get("replacement"), "status": st,
                })
    validos = det + nao
    score = pct(det, validos)
    passou = score >= minimo and not fora_do_relatorio
    return {
        "passou": passou,
        "score": score,
        "limite": minimo,
        "detectados": det,
        "validos": validos,
        "por_status": por_status,
        "sobreviventes": sobreviventes,
        "fora_do_relatorio": fora_do_relatorio,
        "arquivos_sem_mutantes": sem_mutantes,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--relatorio", action="append", required=True,
                   help="mutation.json do Stryker; repita para cada pacote do monorepo")
    adicionar_args_diff(p)
    p.add_argument("--minimo", type=float, default=80.0, help="placar mínimo no diff, em %% (padrão 80)")
    p.add_argument("--ignorar", action="append", default=[], help="glob de arquivo a não medir (repita)")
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
    resultado = medir(diff, relatorios, args.ignorar, args.minimo)
    return emitir(resultado, resultado["passou"])


if __name__ == "__main__":
    sys.exit(main())
