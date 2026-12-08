"""Os adaptadores batem com as fichas e a instalação num projeto deixa cada agente achar suas skills."""
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GERAR = ROOT / "tools" / "gerar_adaptadores.py"
INSTALAR = ROOT / "tools" / "instalar.py"


def rodar(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


class AdaptadoresTest(unittest.TestCase):
    def test_adaptadores_batem_com_as_fichas(self):
        r = rodar(GERAR, "--verificar")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_toml_do_codex_tem_os_campos_obrigatorios(self):
        for toml in (ROOT / ".codex" / "agents").glob("*.toml"):
            dados = tomllib.loads(toml.read_text(encoding="utf-8"))
            self.assertTrue({"name", "description", "developer_instructions"} <= set(dados), toml.name)
            self.assertEqual(dados["name"], toml.stem)

    def test_frontmatter_do_claude_tem_nome_e_descricao(self):
        for md in (ROOT / ".claude" / "agents").glob("*.md"):
            cabeca = md.read_text(encoding="utf-8").split("---")[1]
            self.assertRegex(cabeca, rf"(?m)^name: {re.escape(md.stem)}$")
            self.assertRegex(cabeca, r'(?m)^description: ".+"$')


class InstalacaoNoProjetoTest(unittest.TestCase):
    def test_instala_atualiza_e_acha_as_skills(self):
        with tempfile.TemporaryDirectory() as pasta:
            projeto = Path(pasta)
            r = rodar(INSTALAR, projeto, "--plataforma", "ambas")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for agentes, ext, skills in ((".claude/agents", "md", ".claude/skills"),
                                         (".codex/agents", "toml", ".agents/skills")):
                instalados = list((projeto / agentes).glob(f"*.{ext}"))
                self.assertTrue(instalados, agentes)
                for adaptador in instalados:
                    alvos = re.findall(rf"\]\(({re.escape(skills)}/[^)]+/SKILL\.md)\)", adaptador.read_text(encoding="utf-8"))
                    for alvo in alvos:
                        self.assertTrue((projeto / alvo).is_file(), f"{adaptador.name} → {alvo}")
            # Rodar de novo atualiza sem conflito.
            r = rodar(INSTALAR, projeto, "--plataforma", "ambas")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nao_sobrescreve_arquivo_de_outra_origem(self):
        with tempfile.TemporaryDirectory() as pasta:
            projeto = Path(pasta)
            nome = sorted((ROOT / ".claude" / "agents").glob("*.md"))[0].name
            alheio = projeto / ".claude" / "agents" / nome
            alheio.parent.mkdir(parents=True)
            alheio.write_text("---\nname: outro\ndescription: x\n---\n", encoding="utf-8")
            r = rodar(INSTALAR, projeto, "--plataforma", "claude")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("name: outro", alheio.read_text(encoding="utf-8"))
            r = rodar(INSTALAR, projeto, "--plataforma", "claude", "--forcar")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)



class SkillsSoDoAgenteTest(unittest.TestCase):
    def test_skills_instaladas_nao_sao_invocadas_pela_sessao_principal(self):
        with tempfile.TemporaryDirectory() as pasta:
            projeto = Path(pasta)
            r = rodar(INSTALAR, projeto, "--plataforma", "ambas")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            claude = list((projeto / ".claude" / "skills").glob("*/SKILL.md"))
            self.assertTrue(claude)
            for skill in claude:
                cabeca = skill.read_text(encoding="utf-8").split("\n---", 1)[0]
                self.assertIn("\ndisable-model-invocation: true", cabeca, skill)
            codex = list((projeto / ".agents" / "skills").glob("*/SKILL.md"))
            self.assertTrue(codex)
            for skill in codex:
                politica = skill.parent / "agents" / "openai.yaml"
                self.assertIn("allow_implicit_invocation: false", politica.read_text(encoding="utf-8"), skill)
                self.assertEqual(skill.read_bytes(), (ROOT / "skills" / skill.parent.name / "SKILL.md").read_bytes())


if __name__ == "__main__":
    unittest.main()
