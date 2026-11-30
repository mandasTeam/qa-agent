# Gates: como rodar e como medir

Leia no passo 6. O comando certo é o do projeto (scripts do `package.json`, `Makefile`,
`pyproject.toml`, workflow de CI): ele é o que a CI roda. Os exemplos abaixo são ponto de
partida quando o projeto não tem o script; nome de opção muda entre versões, então confira com
`--help` na versão instalada antes de usar.

## Ordem

1. Instalar como a CI instala (`npm ci`, `pip install -r ...`, `uv sync`). Falha de instalação é
   ambiente: até 2 tentativas, depois `falhou` para o DevOps.
2. Lint e tipos: barato e pega erro antes da suíte.
3. Testes completos, backend e frontend, com cobertura ligada.
4. Repetição dos testes novos, alterados ou que falharam (gate `flaky`).
5. Cobertura no diff e piso global.
6. Mutação no código mudado.
7. Farejo dos testes do diff.
8. Não funcionais da política.

Grave cada saída em `<logs_dir>/<gate>.log` e cite o caminho em `log`.

## Cobertura

Gere LCOV ou Cobertura XML e passe para o script:

| Stack | Exemplo de geração | Relatório |
|---|---|---|
| Vitest | `vitest run --coverage` com `coverage.reporter` incluindo `lcov` | `coverage/lcov.info` |
| Jest | `jest --coverage --coverageReporters=lcov` | `coverage/lcov.info` |
| pytest | `pytest --cov=<pacote> --cov-branch --cov-report=xml` (pytest-cov) | `coverage.xml` |
| coverage.py | `coverage run --branch -m pytest` e `coverage xml` | `coverage.xml` |
| .NET | `dotnet test --collect:"XPlat Code Coverage"` (coverlet) | `coverage.cobertura.xml` |
| Go, JaCoCo | formato próprio: converta para Cobertura com a ferramenta que o projeto adotar | — |

```bash
python <skill>/scripts/cobertura_diff.py --relatorio api/coverage/lcov.info \
  --relatorio web/coverage/lcov.info --base <base_ref> --head <head_ref> --raiz <root> \
  --linhas <cobertura_diff_linhas> --branches <cobertura_diff_branches>
```

- Num monorepo, um `--relatorio` por pacote: o script casa `api/src/x.ts` com o `src/x.ts` do
  relatório que mora em `api/`.
- `nao_instrumentados` não vazio reprova: arquivo de produção mudado que nenhum relatório mede.
  Ou o relatório está incompleto (corrija o comando), ou o arquivo é de outra linguagem (gere o
  relatório dela). `--ignorar` só para código gerado ou declaração, com o motivo em `pendencias`.
- Branch no provider `v8` do Vitest e do c8 não é igual à do Istanbul: o número muda de
  ferramenta para ferramenta. Compare sempre com a mesma.
- `piso_global`: o total do relatório não pode ficar abaixo de `politica.piso_global` ou, sem
  ele, do `thresholds` da config do projeto. Sem nenhum dos dois, o gate mede e reporta, e a
  falta do piso vai para `pendencias`.

## Mutação

Cobertura diz que a linha rodou; mutação diz se algum teste percebe quando ela muda. É o gate
que pega o `>=` no lugar de `>`.

| Stack | Ferramenta | Restringir ao diff |
|---|---|---|
| JS/TS | StrykerJS (`stryker run`), runner do projeto (vitest, jest) | `--mutate` com os arquivos mudados; modo incremental quando o projeto usa |
| .NET | Stryker.NET (`dotnet stryker`) | opção de `since` da versão instalada |
| Python | mutmut ou cosmic-ray | configuração de caminhos a mutar da versão instalada |
| Java/Kotlin | PIT (`pitest-maven`, plugin Gradle) | `targetClasses` ou o goal de SCM da versão instalada |

```bash
python <skill>/scripts/mutacao_diff.py --relatorio reports/mutation/mutation.json \
  --base <base_ref> --raiz <root> --minimo <mutacao_diff_min>
```

- O script lê o JSON do reporter `json` do Stryker (mutation-testing-report-schema). Para outra
  ferramenta, copie o placar dela para `medido` e liste os sobreviventes das linhas do diff.
- Arquivo de outra linguagem no diff aparece em `fora_do_relatorio`: passe `--ignorar` para ele
  e meça com a ferramenta da linguagem dele.
- Sobrevivente: escreva o teste que o mata. Mutante equivalente (a mudança não altera
  comportamento observável, como trocar a mensagem de um log) vai para `pendencias` com o motivo.
- Ferramenta de mutação ausente no projeto: rode temporária (`npx`, `pipx run`) se a rede de
  pacotes permite; senão `nao_rodou` e o comando proposto ao DevOps.

## Intermitência

- Repita só os testes que interessam (novos, alterados, que falharam): um laço de 3 execuções do
  mesmo comando, comparando os resultados. Retry automático (`--retry` do Vitest,
  `jest.retryTimes`, pytest-rerunfailures) esconde a intermitência e não vale como solução.
- Ordem: rode também com ordem aleatória quando o runner tem a opção (`sequence.shuffle` no
  Vitest; pytest-randomly, quando instalado, já embaralha), para achar dependência entre testes.

## Farejo

```bash
python <skill>/scripts/farejar_testes.py --base <base_ref> --raiz <root>
```

ERRO reprova o gate `farejo`. AVISO você lê e decide: `relogio` sem controle num teste de regra
com data é defeito do teste; `snapshot` sozinho num critério de valor não prova o valor.
