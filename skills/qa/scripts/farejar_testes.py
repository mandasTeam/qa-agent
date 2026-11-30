#!/usr/bin/env python3
"""Fareja teste que passa sem provar nada ou que passa por sorte.

    python farejar_testes.py api/test web/src/Carrinho.test.tsx
    python farejar_testes.py --base origin/main --raiz /work/loja     # só os testes que o diff tocou

Regras (ERRO reprova; AVISO o QA confere e decide):
  foco            ERRO   it.only / test.only / describe.only / fit / fdescribe: o resto da suíte não roda
  pulado          ERRO   .skip / xit / xdescribe / @pytest.mark.skip / @unittest.skip / pytest.skip(
  espera-fixa     ERRO   setTimeout em Promise, waitForTimeout, cy.wait(<número>), time.sleep, asyncio.sleep
  sem-assercao    ERRO   teste sem expect/assert (Python pela AST; JS/TS pelo corpo do it/test)
  tautologia      ERRO   asserção sobre constante: expect(true).toBe(...), assert True, assertTrue(True)
  pendente        AVISO  it.todo / test.todo / @pytest.mark.xfail
  snapshot        AVISO  toMatchSnapshot / toMatchInlineSnapshot sem outra asserção no mesmo teste
  relogio         AVISO  Date.now / new Date() / Math.random / datetime.now / random. sem relógio ou
                         semente controlados no arquivo
  catch-vazio     AVISO  catch {} que engole a falha

JS/TS é heurística (regex e casamento de chaves, sem parser); Python usa a AST. Saída: JSON em
stdout. Código 0 sem ERRO · 1 com ERRO · 2 entrada que impede a leitura.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comum import ErroDeEntrada, adicionar_args_diff, eh_teste, emitir, obter_diff  # noqa: E402

EXT_JS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}

JS_LINHA = [
    ("foco", "ERRO", re.compile(r"\b(?:it|test|describe|context)\.only\s*\(|\b(?:fit|fdescribe)\s*\(")),
    ("pulado", "ERRO", re.compile(r"\b(?:it|test|describe|context)\.skip\s*\(|\b(?:xit|xtest|xdescribe)\s*\(")),
    ("pendente", "AVISO", re.compile(r"\b(?:it|test)\.todo\s*\(")),
    ("espera-fixa", "ERRO", re.compile(
        r"new\s+Promise\s*\(\s*\(?\s*\w*\s*\)?\s*=>\s*setTimeout|\bwaitForTimeout\s*\(|\bcy\.wait\s*\(\s*\d")),
    ("tautologia", "ERRO", re.compile(r"\bexpect\s*\(\s*(?:true|false|1|0|null|undefined)\s*\)\s*\.\s*to")),
    ("catch-vazio", "AVISO", re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}")),
]
JS_RELOGIO = re.compile(r"\bDate\.now\s*\(|\bnew\s+Date\s*\(\s*\)|\bMath\.random\s*\(")
JS_RELOGIO_OK = re.compile(r"useFakeTimers|setSystemTime|mockReturnValue|mockImplementation|\.clock\.|faker\.seed|seedrandom")
JS_TESTE = re.compile(r"\b(?:it|test)(?:\.(?:concurrent|each\s*\([^)]*\)))?\s*\(")
JS_ASSERCAO = re.compile(
    r"\bexpect\s*[(.]|\bassert\w*\s*[(.]|\.should\s*\(|\bcy\.contains\s*\(|\btoHaveScreenshot|\bverify\w*\s*\(")
JS_SNAPSHOT = re.compile(r"toMatch(?:Inline)?Snapshot\s*\(")

PY_PULO = re.compile(r"@(?:pytest\.mark\.skip(?:if)?|unittest\.skip\w*)\b|\bpytest\.skip\s*\(")
PY_PENDENTE = re.compile(r"@pytest\.mark\.xfail\b")
PY_ESPERA = re.compile(r"\b(?:time\.sleep|asyncio\.sleep)\s*\(\s*(?:0\.\d*[1-9]|[1-9])")
PY_RELOGIO = re.compile(r"\bdatetime\.(?:now|utcnow|today)\s*\(|\btime\.time\s*\(|\brandom\.\w+\s*\(")
PY_RELOGIO_OK = re.compile(r"freezegun|freeze_time|time_machine|monkeypatch|mock\.patch|patch\(|random\.seed|Faker\.seed")


def _achado(arquivo, linha, regra, nivel, trecho):
    return {"arquivo": arquivo, "linha": linha, "regra": regra, "nivel": nivel, "trecho": trecho.strip()[:160]}


def _corpo_js(texto: str, inicio: int) -> tuple[int, int] | None:
    """Do `(` de it/test, acha o `{` do callback e devolve (abre, fecha) pelo casamento de chaves.

    Pula strings, template strings e comentários. Callback sem chaves (arrow de uma expressão)
    devolve o trecho até o `)` que fecha a chamada.
    """
    i, n, prof_par = inicio, len(texto), 0
    abre = None
    while i < n:
        c = texto[i]
        if c in "'\"`":
            i = _pular_string(texto, i)
            continue
        if texto.startswith("//", i):
            i = texto.find("\n", i)
            i = n if i < 0 else i
            continue
        if texto.startswith("/*", i):
            i = texto.find("*/", i + 2)
            i = n if i < 0 else i + 2
            continue
        if c == "(":
            prof_par += 1
        elif c == ")":
            prof_par -= 1
            if prof_par == 0:
                return (inicio, i) if abre is None else None
        elif c == "{" and abre is None and prof_par == 1:
            abre = i
            break
        i += 1
    if abre is None:
        return None
    prof, i = 0, abre
    while i < n:
        c = texto[i]
        if c in "'\"`":
            i = _pular_string(texto, i)
            continue
        if texto.startswith("//", i):
            i = texto.find("\n", i)
            i = n if i < 0 else i
            continue
        if texto.startswith("/*", i):
            i = texto.find("*/", i + 2)
            i = n if i < 0 else i + 2
            continue
        if c == "{":
            prof += 1
        elif c == "}":
            prof -= 1
            if prof == 0:
                return abre, i
        i += 1
    return None


def _sem_strings(trecho: str) -> str:
    """Troca strings e comentários por espaço, para `expect(` dentro de texto não contar."""
    saida, i, n = [], 0, len(trecho)
    while i < n:
        if trecho[i] in "'\"`":
            fim = _pular_string(trecho, i)
            saida.append(" " * (fim - i))
            i = fim
        elif trecho.startswith("//", i):
            fim = trecho.find("\n", i)
            fim = n if fim < 0 else fim
            saida.append(" " * (fim - i))
            i = fim
        elif trecho.startswith("/*", i):
            fim = trecho.find("*/", i + 2)
            fim = n if fim < 0 else fim + 2
            saida.append(" " * (fim - i))
            i = fim
        else:
            saida.append(trecho[i])
            i += 1
    return "".join(saida)


def _pular_string(texto: str, i: int) -> int:
    aspas, i = texto[i], i + 1
    while i < len(texto):
        if texto[i] == "\\":
            i += 2
            continue
        if texto[i] == aspas:
            return i + 1
        i += 1
    return i


def farejar_js(caminho: str, texto: str) -> list[dict]:
    achados = []
    linhas = texto.splitlines()
    for n, linha in enumerate(linhas, 1):
        for regra, nivel, rx in JS_LINHA:
            if rx.search(linha):
                achados.append(_achado(caminho, n, regra, nivel, linha))
    if JS_RELOGIO.search(texto) and not JS_RELOGIO_OK.search(texto):
        for n, linha in enumerate(linhas, 1):
            if JS_RELOGIO.search(linha):
                achados.append(_achado(caminho, n, "relogio", "AVISO", linha))
    for m in JS_TESTE.finditer(texto):
        if texto[max(0, m.start() - 1)] in ".$_" or re.match(r"(?:it|test)\.(?:todo|skip)", texto[m.start():]):
            continue
        faixa = _corpo_js(texto, m.end() - 1)
        if faixa is None:
            continue
        corpo = _sem_strings(texto[faixa[0]:faixa[1] + 1])
        n = texto.count("\n", 0, m.start()) + 1
        if not JS_ASSERCAO.search(corpo):
            achados.append(_achado(caminho, n, "sem-assercao", "ERRO", linhas[n - 1]))
        elif JS_SNAPSHOT.search(corpo) and len(re.findall(r"\bexpect\s*\(", corpo)) <= 1:
            achados.append(_achado(caminho, n, "snapshot", "AVISO", linhas[n - 1]))
    return achados


class _Assercao(ast.NodeVisitor):
    def __init__(self):
        self.tem = False
        self.tautologia: list[int] = []

    def visit_Assert(self, no):
        self.tem = True
        if isinstance(no.test, ast.Constant) and no.test.value:
            self.tautologia.append(no.lineno)

    def visit_Call(self, no):
        nome = no.func.attr if isinstance(no.func, ast.Attribute) else getattr(no.func, "id", "")
        if re.match(r"(?:assert|expect|verify|raises|fail)", nome or "", re.I):
            self.tem = True
            if nome == "assertTrue" and no.args and isinstance(no.args[0], ast.Constant) and no.args[0].value is True:
                self.tautologia.append(no.lineno)
        self.generic_visit(no)

    def visit_With(self, no):
        for item in no.items:
            ctx = item.context_expr
            if isinstance(ctx, ast.Call):
                nome = ctx.func.attr if isinstance(ctx.func, ast.Attribute) else getattr(ctx.func, "id", "")
                if re.match(r"(?:raises|assert|warns)", nome or "", re.I):
                    self.tem = True
        self.generic_visit(no)


def farejar_py(caminho: str, texto: str) -> list[dict]:
    achados = []
    linhas = texto.splitlines()
    for n, linha in enumerate(linhas, 1):
        if PY_PULO.search(linha):
            achados.append(_achado(caminho, n, "pulado", "ERRO", linha))
        if PY_PENDENTE.search(linha):
            achados.append(_achado(caminho, n, "pendente", "AVISO", linha))
        if PY_ESPERA.search(linha):
            achados.append(_achado(caminho, n, "espera-fixa", "ERRO", linha))
    if PY_RELOGIO.search(texto) and not PY_RELOGIO_OK.search(texto):
        for n, linha in enumerate(linhas, 1):
            if PY_RELOGIO.search(linha):
                achados.append(_achado(caminho, n, "relogio", "AVISO", linha))
    try:
        arvore = ast.parse(texto)
    except SyntaxError as e:
        return achados + [_achado(caminho, e.lineno or 1, "sintaxe", "ERRO", str(e))]
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name.startswith("test"):
            v = _Assercao()
            for filho in no.body:
                v.visit(filho)
            if not v.tem:
                achados.append(_achado(caminho, no.lineno, "sem-assercao", "ERRO", linhas[no.lineno - 1]))
            for n in v.tautologia:
                achados.append(_achado(caminho, n, "tautologia", "ERRO", linhas[n - 1]))
    return achados


def farejar(caminho: Path, nome: str) -> list[dict]:
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    if caminho.suffix in EXT_JS:
        return farejar_js(nome, texto)
    if caminho.suffix == ".py":
        return farejar_py(nome, texto)
    return []


def listar(alvos: list[str], raiz: Path) -> list[tuple[Path, str]]:
    saida = []
    for alvo in alvos:
        p = Path(alvo) if Path(alvo).is_absolute() else raiz / alvo
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                rel = f.relative_to(raiz).as_posix() if f.is_relative_to(raiz) else f.as_posix()
                if f.is_file() and f.suffix in EXT_JS | {".py"} and "node_modules" not in f.parts and eh_teste(rel):
                    saida.append((f, rel))
        elif p.is_file():
            saida.append((p, p.relative_to(raiz).as_posix() if p.is_relative_to(raiz) else p.as_posix()))
        else:
            raise ErroDeEntrada(f"não encontrado: {alvo}")
    return saida


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("alvos", nargs="*", help="arquivos ou pastas de teste")
    adicionar_args_diff(p)
    args = p.parse_args(argv)
    raiz = Path(args.raiz)
    try:
        alvos = list(args.alvos)
        if args.diff or args.base:
            alvos += [c for c, linhas in obter_diff(args).items() if linhas and eh_teste(c)]
        if not alvos:
            raise ErroDeEntrada("nenhum arquivo de teste: passe caminhos, --diff ou --base")
        arquivos = listar(alvos, raiz)
    except (ErroDeEntrada, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    achados = [a for f, nome in arquivos for a in farejar(f, nome)]
    erros = sum(1 for a in achados if a["nivel"] == "ERRO")
    return emitir({"arquivos": len(arquivos), "erros": erros, "achados": achados}, erros == 0)


if __name__ == "__main__":
    sys.exit(main())
