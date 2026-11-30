# Não funcionais

Leia no passo 6 para cada item de `politica.nao_funcionais`. Cada um entra como gate com
ferramenta, limite e resultado; sem limite escrito na política ou no projeto, o gate mede e
reporta em `medido`, mas não reprova, e a falta do limite vai para `pendencias` (decisão do PO).

| Gate | Ferramenta (a que o projeto já usa vem antes) | Limite típico a confirmar |
|---|---|---|
| `acessibilidade` | axe no componente e na página; teclado e foco nos testes (`frontend.md`) | zero violação A e AA nas regras ativas |
| `desempenho` (API) | k6, Locust, Artillery ou JMeter contra ambiente de teste | p95 e taxa de erro da política, com a carga escrita (usuários, duração) |
| `desempenho` (tela) | Lighthouse CI ou orçamento de bundle | LCP, CLS, INP e tamanho do bundle da política |
| `seguranca` | scanner de dependência (`npm audit`, `pip-audit`, `osv-scanner`), de segredo (gitleaks) e SAST (Semgrep, CodeQL) | nenhuma alta ou crítica alcançável; nenhum segredo |
| `visual` | base de screenshot do projeto | diferença zero fora das áreas que o critério muda |

Regras:

- Carga só em ambiente de teste, nunca no endereço de produção, e com a duração da política.
- Scanner que precisa de rede ou de conta vai pelo que o DevOps já configurou; sem ele,
  `nao_rodou` com o comando proposto.
- Achado de segurança entra em `defeitos` com o identificador (CVE, GHSA, regra do scanner), o
  caminho e a severidade; não copie segredo encontrado para a saída, só o arquivo e a linha.
