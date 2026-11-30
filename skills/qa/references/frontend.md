# Checklist de frontend

Leia no passo 4 quando o diff toca componente, rota, estado, formulário ou estilo. O aspecto
visual aprovado é do Design; aqui se confere comportamento, acessibilidade e fidelidade ao que
foi aprovado, nunca uma direção estética nova.

## Componente

- Busque como o usuário: `getByRole` com `name`, `getByLabelText`, `getByText`. `data-testid` só
  quando não há papel nem texto.
- Interação com `user-event` (digitar, clicar, tab), não com chamada direta de handler.
- Espera por condição: `findBy*`, `waitFor`, `expect.poll`, `toBeVisible` do Playwright.
  `setTimeout`, `waitForTimeout` e `sleep` com tempo fixo tornam o teste intermitente.
- Estados que o critério ou o design aprovado listam: carregando, vazio, erro, sucesso,
  desabilitado, e o que acontece com rede lenta e resposta de erro da API.
- Formulário: validação no envio e no campo, mensagem ligada ao campo (`aria-describedby`), foco
  no primeiro erro, envio duplo bloqueado.
- Dados de pior caso: nome longo, lista com 0, 1 e muitos itens, valor monetário grande, texto
  traduzido mais longo que o original.

## Acessibilidade

- Regras automáticas com axe (`vitest-axe` ou `jest-axe` no componente, `@axe-core/playwright` na
  página): zero violação nas regras WCAG A e AA que o projeto adota. Automático cobre só parte do
  WCAG; o resto é conferido no teste:
- Teclado: todo controle alcançável por Tab na ordem visual, ativável por Enter ou Espaço, foco
  visível, sem armadilha de foco; modal devolve o foco a quem o abriu.
- Nome acessível em botão de ícone, imagem informativa com `alt`, campo com rótulo.
- Anúncio: mudança de estado relevante numa região `role="status"` ou `aria-live` (o R3.1 do
  exemplo de cupom).
- Contraste e zoom: texto a 200% sem perda de conteúdo; contraste pela ferramenta do projeto.
- `prefers-reduced-motion` respeitado quando há animação.

## Navegador e fluxo

- e2e com Playwright ou Cypress no fluxo crítico do critério, com seletores por papel.
- Responsividade: as larguras que o design aprovado define, no mínimo uma de celular.
- Navegadores que o projeto declara (`playwright.config`, `browserslist`).
- Regressão visual só quando o projeto já tem a base de imagens (`toHaveScreenshot`, Chromatic,
  Percy); diferença vai com a imagem do diff, e a decisão de aceitar a nova base é do Design.

## Desempenho do frontend

- Quando a política pede: Lighthouse CI (`lhci`) ou o orçamento que o projeto já tem (tamanho de
  bundle, LCP, CLS, INP). Mede-se no build de produção, não no servidor de desenvolvimento.
