"""Testes dos scripts da skill qa. Sem rede; usam git local quando ele existe.

As fixtures em tests/fixtures/ saíram de ferramentas de verdade:
  vitest-v8.lcov   Vitest 3.2.4 + @vitest/coverage-v8 3.2.4
  coveragepy.xml   coverage.py 7.10.6 (`coverage xml`, com <source> trocado por /ci/workspace/loja)
  stryker.json     StrykerJS 9.1.1 com @stryker-mutator/vitest-runner 9.1.1 (reporter json)
  diff_u0.txt      `git diff -U0` entre os dois commits que geraram os relatórios
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FX = RAIZ / "tests" / "fixtures"
sys.path.insert(0, str(RAIZ / "skills" / "qa" / "scripts"))

import _comum  # noqa: E402
import cobertura_diff  # noqa: E402
import farejar_testes  # noqa: E402
import mutacao_diff  # noqa: E402


def rodar(modulo, args: list[str]) -> tuple[int, dict | str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        codigo = modulo.main(args)
    texto = out.getvalue()
    return codigo, (json.loads(texto) if texto.strip() else err.getvalue())


class TestComum(unittest.TestCase):
    def test_diff_real_pega_so_linhas_adicionadas_do_arquivo_novo(self):
        d = _comum.ler_diff((FX / "diff_u0.txt").read_text(encoding="utf-8"))
        self.assertEqual(d["src/desconto.js"], {8, 9, 10, 11})
        self.assertEqual(d["app/desconto.py"], set(range(6, 12)))
        self.assertEqual(d["test/desconto.test.js"], set(range(1, 7)))
        self.assertEqual(d["README.md"], {2})

    def test_diff_com_contexto_remocao_e_arquivo_apagado(self):
        texto = (
            "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n"
            "@@ -1,4 +1,4 @@\n contexto\n-velha\n+nova\n contexto\n contexto\n"
            "@@ -10 +10 @@\n-x\n+y\n"
            "diff --git a/apagado.py b/apagado.py\n--- a/apagado.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-a\n-b\n"
        )
        d = _comum.ler_diff(texto)
        self.assertEqual(d["a.py"], {2, 10})
        self.assertNotIn("apagado.py", d)

    def test_glob_com_duas_estrelas(self):
        self.assertTrue(_comum.casa("api/test/x.ts", ["api/test/**"]))
        self.assertTrue(_comum.casa("web/src/a/b/C.test.tsx", ["web/src/**/*.test.tsx"]))
        self.assertTrue(_comum.casa("web/src/C.test.tsx", ["web/src/**/*.test.tsx"]))
        self.assertFalse(_comum.casa("web/src/C.tsx", ["web/src/**/*.test.tsx"]))

    def test_classificacao(self):
        self.assertTrue(_comum.eh_producao("api/src/desconto.ts"))
        for nao in ("api/test/desconto.test.ts", "web/src/Carrinho.spec.tsx", "tests/test_x.py",
                    "README.md", "types/global.d.ts", "vite.config.ts", "db/migrations/001.py"):
            self.assertFalse(_comum.eh_producao(nao), nao)
        self.assertFalse(_comum.eh_producao("api/src/gerado.ts", ["api/src/gerado.ts"]))


class TestCoberturaDiff(unittest.TestCase):
    def test_fixtures_reais_lcov_e_cobertura(self):
        codigo, r = rodar(cobertura_diff, [
            "--relatorio", str(FX / "vitest-v8.lcov"), "--relatorio", str(FX / "coveragepy.xml"),
            "--diff", str(FX / "diff_u0.txt"), "--raiz", str(FX)])
        self.assertEqual(codigo, 1)
        self.assertEqual(r["linhas"], {"cobertas": 4, "total": 7, "pct": 57.1})
        self.assertEqual(r["branches"], {"cobertos": 1, "total": 2, "pct": 50.0})
        por = {a["path"]: a for a in r["arquivos"]}
        self.assertEqual(por["src/desconto.js"]["linhas_descobertas"], [10, 11])
        self.assertEqual(por["app/desconto.py"]["linhas_descobertas"], [11])
        self.assertEqual(por["app/desconto.py"]["branches_descobertos"], [9])
        self.assertIn("test/desconto.test.js", r["ignorados"])

    def test_arquivo_mudado_fora_do_relatorio_reprova(self):
        codigo, r = rodar(cobertura_diff, [
            "--relatorio", str(FX / "vitest-v8.lcov"), "--diff", str(FX / "diff_u0.txt"),
            "--raiz", str(FX), "--linhas", "0", "--branches", "0"])
        self.assertEqual(codigo, 1)
        self.assertEqual(r["nao_instrumentados"], ["app/desconto.py"])

    def test_ignorar_explicito_tira_da_conta(self):
        codigo, r = rodar(cobertura_diff, [
            "--relatorio", str(FX / "vitest-v8.lcov"), "--diff", str(FX / "diff_u0.txt"),
            "--raiz", str(FX), "--ignorar", "app/**", "--linhas", "30", "--branches", "0"])
        self.assertEqual(codigo, 0)
        self.assertEqual(r["linhas"]["total"], 3)
        self.assertIn("app/desconto.py", r["ignorados"])

    def test_monorepo_casa_pelo_pacote_do_relatorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            for pacote in ("api", "web"):
                (raiz / pacote / "coverage").mkdir(parents=True)
                (raiz / pacote / "coverage" / "lcov.info").write_text(
                    "TN:\nSF:src/desconto.ts\nDA:1,1\nDA:2,%d\nBRDA:2,0,0,%s\nBRDA:2,0,1,1\nend_of_record\n"
                    % ((1, "1") if pacote == "api" else (0, "-")), encoding="utf-8")
            diff = raiz / "d.diff"
            diff.write_text("+++ b/api/src/desconto.ts\n@@ -0,0 +1,2 @@\n+a\n+b\n"
                            "+++ b/web/src/desconto.ts\n@@ -0,0 +1,2 @@\n+a\n+b\n", encoding="utf-8")
            codigo, r = rodar(cobertura_diff, [
                "--relatorio", str(raiz / "api/coverage/lcov.info"),
                "--relatorio", str(raiz / "web/coverage/lcov.info"),
                "--diff", str(diff), "--raiz", str(raiz)])
        self.assertEqual(codigo, 1)
        self.assertEqual(r["linhas"], {"cobertas": 3, "total": 4, "pct": 75.0})
        self.assertEqual(r["branches"], {"cobertos": 3, "total": 4, "pct": 75.0})
        self.assertEqual([a["path"] for a in r["arquivos"]], ["web/src/desconto.ts"])

    def test_relatorio_ausente_sai_com_2(self):
        codigo, msg = rodar(cobertura_diff, ["--relatorio", "/nao/existe.lcov", "--diff", str(FX / "diff_u0.txt")])
        self.assertEqual(codigo, 2)
        self.assertIn("não encontrado", msg)

    def test_formato_desconhecido_sai_com_2(self):
        codigo, _ = rodar(cobertura_diff, ["--relatorio", str(FX / "stryker.json"), "--diff", str(FX / "diff_u0.txt")])
        self.assertEqual(codigo, 2)


class TestMutacaoDiff(unittest.TestCase):
    def test_fixture_real_do_stryker(self):
        codigo, r = rodar(mutacao_diff, [
            "--relatorio", str(FX / "stryker.json"), "--diff", str(FX / "diff_u0.txt"),
            "--raiz", str(FX), "--ignorar", "**/*.py"])
        self.assertEqual(codigo, 1)
        self.assertEqual((r["detectados"], r["validos"], r["score"]), (0, 7, 0.0))
        self.assertEqual(r["por_status"], {"NoCoverage": 7})
        self.assertTrue(all(s["arquivo"] == "src/desconto.js" for s in r["sobreviventes"]))
        self.assertIn("valor >= 0", [s["substituicao"] for s in r["sobreviventes"]])

    def test_arquivo_sem_relatorio_de_mutacao_reprova(self):
        codigo, r = rodar(mutacao_diff, [
            "--relatorio", str(FX / "stryker.json"), "--diff", str(FX / "diff_u0.txt"), "--raiz", str(FX)])
        self.assertEqual(codigo, 1)
        self.assertEqual(r["fora_do_relatorio"], ["app/desconto.py"])

    def test_placar_conta_timeout_e_exclui_erro_de_compilacao(self):
        rel = {"schemaVersion": "1.0", "files": {"src/a.ts": {"language": "typescript", "source": "", "mutants": [
            {"id": "1", "mutatorName": "EqualityOperator", "status": "Killed", "location": {"start": {"line": 3, "column": 1}, "end": {"line": 3, "column": 9}}},
            {"id": "2", "mutatorName": "BlockStatement", "status": "Timeout", "location": {"start": {"line": 2, "column": 1}, "end": {"line": 5, "column": 1}}},
            {"id": "3", "mutatorName": "StringLiteral", "status": "Survived", "replacement": "\"\"", "location": {"start": {"line": 4, "column": 1}, "end": {"line": 4, "column": 5}}},
            {"id": "4", "mutatorName": "ArithmeticOperator", "status": "CompileError", "location": {"start": {"line": 3, "column": 1}, "end": {"line": 3, "column": 2}}},
            {"id": "5", "mutatorName": "EqualityOperator", "status": "Survived", "location": {"start": {"line": 40, "column": 1}, "end": {"line": 40, "column": 2}}},
        ]}}}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mutation.json"
            p.write_text(json.dumps(rel), encoding="utf-8")
            d = Path(tmp) / "d.diff"
            d.write_text("+++ b/src/a.ts\n@@ -2,0 +3,2 @@\n+x\n+y\n", encoding="utf-8")
            codigo, r = rodar(mutacao_diff, ["--relatorio", str(p), "--diff", str(d), "--raiz", tmp, "--minimo", "60"])
        self.assertEqual(codigo, 0)
        self.assertEqual((r["detectados"], r["validos"], r["score"]), (2, 3, 66.7))
        self.assertEqual([s["linha"] for s in r["sobreviventes"]], [4])

    def test_json_sem_files_sai_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "m.json"
            p.write_text("{}", encoding="utf-8")
            codigo, _ = rodar(mutacao_diff, ["--relatorio", str(p), "--diff", str(FX / "diff_u0.txt")])
        self.assertEqual(codigo, 2)


class TestFarejar(unittest.TestCase):
    def achados(self, nome):
        codigo, r = rodar(farejar_testes, [str(FX / "farejo" / nome), "--raiz", str(FX)])
        return codigo, {(a["linha"], a["regra"], a["nivel"]) for a in r["achados"]}

    def test_js_ruim(self):
        codigo, a = self.achados("ruim.test.tsx")
        self.assertEqual(codigo, 1)
        esperado = {(5, "foco", "ERRO"), (9, "pulado", "ERRO"), (15, "espera-fixa", "ERRO"),
                    (19, "sem-assercao", "ERRO"), (25, "tautologia", "ERRO"), (28, "snapshot", "AVISO"),
                    (34, "relogio", "AVISO"), (39, "catch-vazio", "AVISO"), (43, "pendente", "AVISO")}
        self.assertTrue(esperado <= a, esperado - a)

    def test_js_bom_nao_acusa(self):
        codigo, a = self.achados("bom.test.ts")
        self.assertEqual((codigo, a), (0, set()))

    def test_python_pela_ast(self):
        codigo, a = self.achados("test_ruim.py")
        self.assertEqual(codigo, 1)
        esperado = {(8, "sem-assercao", "ERRO"), (11, "pulado", "ERRO"), (16, "tautologia", "ERRO"),
                    (19, "espera-fixa", "ERRO"), (24, "relogio", "AVISO"), (33, "tautologia", "ERRO")}
        self.assertTrue(esperado <= a, esperado - a)
        self.assertNotIn(27, {linha for linha, _, _ in a}, "pytest.raises conta como asserção")

    def test_sem_alvo_sai_com_2(self):
        codigo, _ = rodar(farejar_testes, ["--raiz", str(FX)])
        self.assertEqual(codigo, 2)


@unittest.skipUnless(shutil.which("git"), "sem git")
class TestComGit(unittest.TestCase):
    def test_base_roda_o_git_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)

            def git(*a):
                subprocess.run(["git", "-C", tmp, *a], check=True, capture_output=True)

            git("init", "-q")
            git("config", "user.email", "qa@example.invalid")
            git("config", "user.name", "qa")
            (r / "src").mkdir()
            (r / "src" / "a.js").write_text("export const a = 1;\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-qm", "base")
            git("branch", "base")
            (r / "src" / "a.js").write_text("export const a = 1;\nexport const b = () => 2;\n", encoding="utf-8")
            (r / "src" / "a.test.js").write_text("it('b', () => { b(); });\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-qm", "head")
            (r / "lcov.info").write_text("SF:src/a.js\nDA:1,1\nDA:2,1\nend_of_record\n", encoding="utf-8")
            codigo, cob = rodar(cobertura_diff, ["--relatorio", str(r / "lcov.info"), "--base", "base", "--raiz", tmp])
            self.assertEqual((codigo, cob["linhas"]["total"]), (0, 1))
            codigo, far = rodar(farejar_testes, ["--base", "base", "--raiz", tmp])
            self.assertEqual(codigo, 1)
            self.assertEqual(far["achados"][0]["regra"], "sem-assercao")

    def test_ref_inexistente_sai_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True)
            codigo, msg = rodar(cobertura_diff, ["--relatorio", str(FX / "vitest-v8.lcov"), "--base", "nada", "--raiz", tmp])
        self.assertEqual(codigo, 2)
        self.assertIn("git diff falhou", msg)


if __name__ == "__main__":
    unittest.main()
