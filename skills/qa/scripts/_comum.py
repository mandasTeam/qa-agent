"""Peças comuns dos scripts do agente qa: diff do git, classificação de arquivo e glob com **.

Sem dependência fora da biblioteca padrão (Python 3.10+).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

EXT_CODIGO = {
    ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte",
    ".go", ".java", ".kt", ".kts", ".scala", ".cs", ".fs", ".rb", ".php", ".rs", ".swift",
    ".c", ".cc", ".cpp", ".h", ".hpp", ".dart", ".ex", ".exs",
}

# Arquivo de teste pelo nome ou pela pasta. Fica de fora da cobertura e da mutação e entra no faro.
PADROES_TESTE = [
    "**/test/**", "**/tests/**", "**/__tests__/**", "**/__mocks__/**", "**/e2e/**", "**/cypress/**",
    "**/*.test.*", "**/*.spec.*", "**/*_test.*", "**/test_*.py", "**/conftest.py",
    "**/*Test.java", "**/*Tests.java", "**/*Test.kt", "**/*Tests.cs",
]

# Não é código de produção que se cobre: declaração de tipo, config e gerado.
PADROES_FORA = [
    "**/*.d.ts", "**/*.config.*", "**/.*rc.*", "**/migrations/**", "**/generated/**",
    "**/__generated__/**", "**/node_modules/**", "**/dist/**", "**/build/**", "**/coverage/**",
]

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def glob_para_regex(padrao: str) -> re.Pattern[str]:
    """Glob de caminho com `**` (qualquer número de pastas), `*` e `?` (sem cruzar `/`)."""
    i, saida = 0, []
    while i < len(padrao):
        c = padrao[i]
        if padrao.startswith("**/", i):
            saida.append("(?:.*/)?")
            i += 3
        elif padrao.startswith("**", i):
            saida.append(".*")
            i += 2
        elif c == "*":
            saida.append("[^/]*")
            i += 1
        elif c == "?":
            saida.append("[^/]")
            i += 1
        else:
            saida.append(re.escape(c))
            i += 1
    return re.compile("^" + "".join(saida) + "$")


def casa(caminho: str, padroes: list[str]) -> bool:
    return any(glob_para_regex(p).match(caminho) for p in padroes)


def eh_teste(caminho: str) -> bool:
    return casa(caminho, PADROES_TESTE)


def eh_producao(caminho: str, ignorar: list[str] | None = None) -> bool:
    """Código de produção: extensão de código, não é teste, não é config/gerado, não foi ignorado."""
    if PurePosixPath(caminho).suffix not in EXT_CODIGO:
        return False
    if eh_teste(caminho) or casa(caminho, PADROES_FORA):
        return False
    return not casa(caminho, ignorar or [])


def ler_diff(texto: str) -> dict[str, set[int]]:
    """Linhas adicionadas ou modificadas, no arquivo novo, de um `git diff` unificado.

    Funciona com qualquer `-U`, mas `-U0` é o que se pede: com contexto, só as linhas com `+`
    contam. Arquivo apagado (`+++ /dev/null`) não entra.
    """
    linhas: dict[str, set[int]] = {}
    atual: str | None = None
    novo = 0
    for bruta in texto.splitlines():
        if bruta.startswith("+++ "):
            alvo = bruta[4:].strip()
            if alvo == "/dev/null":
                atual = None
            else:
                atual = alvo[2:] if alvo.startswith("b/") else alvo
                linhas.setdefault(atual, set())
            continue
        if bruta.startswith("--- ") or bruta.startswith("diff --git"):
            continue
        m = _HUNK.match(bruta)
        if m:
            novo = int(m.group(1))
            continue
        if atual is None or not novo:
            continue
        if bruta.startswith("+"):
            linhas[atual].add(novo)
            novo += 1
        elif bruta.startswith("-") or bruta.startswith("\\"):
            continue
        else:
            novo += 1
    return linhas


def diff_do_git(raiz: Path, base: str, head: str) -> str:
    """`git diff -U0 base...head`: o que head mudou desde o ancestral comum com base."""
    cmd = ["git", "-C", str(raiz), "diff", "-U0", "--no-color", "--no-ext-diff", f"{base}...{head}"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise ErroDeEntrada(f"git diff falhou ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def obter_diff(args) -> dict[str, set[int]]:
    if args.diff:
        texto = sys.stdin.read() if args.diff == "-" else Path(args.diff).read_text(encoding="utf-8")
    elif args.base:
        texto = diff_do_git(Path(args.raiz), args.base, args.head)
    else:
        raise ErroDeEntrada("passe --diff <arquivo|-> ou --base <ref>")
    return ler_diff(texto)


def adicionar_args_diff(p) -> None:
    p.add_argument("--diff", help="arquivo com a saída de `git diff -U0` (ou - para stdin)")
    p.add_argument("--base", help="ref de comparação; o script roda `git diff -U0 base...head`")
    p.add_argument("--head", default="HEAD", help="ref final (padrão HEAD)")
    p.add_argument("--raiz", default=".", help="raiz do repositório (padrão: pasta atual)")


class ErroDeEntrada(Exception):
    """Entrada que impede a medida: sai com código 2 e a mensagem em stderr."""


def relativo(caminho: str, raiz: Path) -> str:
    """Caminho do relatório como posix relativo à raiz, quando dá; senão, como veio."""
    p = Path(caminho)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(raiz.resolve()).as_posix()
        except ValueError:
            return p.as_posix()
    return PurePosixPath(caminho.replace("\\", "/")).as_posix().removeprefix("./")


def achar(alvo: str, relatorios: list[tuple[dict, list[str]]]):
    """Acha o `alvo` do diff entre os relatórios: `(relatorio, chave)` ou `None`.

    Duas passadas, para o monorepo não casar `web/src/a.ts` com o `src/a.ts` do relatório da api:
    1. em todos os relatórios, caminho igual ou igual depois do prefixo da pasta do relatório;
    2. só então, sufixo, e só se ele for único entre todos os relatórios.
    """
    for med, prefixos in relatorios:
        if alvo in med:
            return med, alvo
        for pre in prefixos:
            if pre and alvo.startswith(pre + "/") and alvo[len(pre) + 1:] in med:
                return med, alvo[len(pre) + 1:]
    fim = [(med, c) for med, _ in relatorios for c in med
           if alvo.endswith("/" + c) or c.endswith("/" + alvo)]
    return fim[0] if len(fim) == 1 else None


def prefixos_do_relatorio(relatorio: Path, raiz: Path) -> list[str]:
    """Pastas que contêm o relatório, da mais funda à raiz: `api/coverage/lcov.info` → api/coverage, api."""
    try:
        rel = relatorio.resolve().relative_to(raiz.resolve())
    except ValueError:
        return []
    partes = list(rel.parent.parts)
    return ["/".join(partes[:i]) for i in range(len(partes), 0, -1)]


def emitir(dados: dict, passou: bool) -> int:
    print(json.dumps(dados, ensure_ascii=False, indent=2))
    return 0 if passou else 1


def pct(parte: int, total: int) -> float:
    return 100.0 if total == 0 else round(100.0 * parte / total, 1)
