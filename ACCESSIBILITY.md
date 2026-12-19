# Acessibilidade

Esta página diz como o Vitra funciona com tecnologia assistiva e como relatar uma barreira.
O projeto busca ser utilizável por todos, inclusive por quem usa leitor de tela, só o teclado, alto contraste ou ampliação de tela.

## Compromisso

- Tudo funciona pelo teclado. O projeto é usado por terminal, por comandos e por arquivos de texto. Nenhum passo exige mouse.
- A saída é CSV e texto. Ela abre em qualquer planilha e em leitores de tela.
- A documentação é Markdown, com títulos, listas e tabelas reais. Ela é lida em ordem por tecnologia assistiva.
- Imagens e selos têm texto alternativo. Nenhuma informação vem só de imagem ou de cor.
- As mensagens de erro da linha de comando dizem o que aconteceu e o que fazer, em texto.

## Ambientes

- **Sistema operacional:** Windows 11 foi testado. Linux e macOS não foram testados. O código é Python puro e deve funcionar.
- **Terminal:** qualquer terminal. O autor testou só o PowerShell.
- **Planilha:** Excel, LibreOffice Calc e Google Sheets. O CSV usa `;` como separador, UTF-8 com BOM e vírgula decimal, que é o formato do Prospecta. Ele abre direto no Excel em português. Em outra configuração regional, escolha o separador `;` ao importar.
- **Leitores de tela:** não foram testados.

## Interface web

O autor conferiu cada compromisso da interface web em navegador real. Isto vale para a tela, e não para o terminal.

| Compromisso | Resultado |
| --- | --- |
| Tudo pelo teclado | Cumprido. Tab entre os controles, setas para cima e para baixo entre os leads, setas esquerda/direita nas divisórias redimensionáveis, Esc fecha filtros/detalhe (ou o menu no celular) devolvendo o foco, e Ctrl+Enter classifica. Testado. |
| Menu | Cumprido. O botão de abrir e fechar tem `aria-expanded` e um rótulo que muda ("Abrir menu" ou "Fechar menu"). O item ativo tem `aria-current="page"`. Fechado, cada ícone mantém o nome no rótulo do link. No celular, Esc fecha o menu e devolve o foco ao botão. Testado. |
| Filtros e painel de detalhes | Cumprido. Os menus suspensos **Filtrar** e **Filtrar por data** usam `role="dialog"`, `aria-expanded` e `aria-controls`; as seções retráteis do detalhe usam `aria-expanded` e `aria-controls`; quando fechado pelo botão **X** ou `Esc`, o painel recebe `inert` e `aria-hidden="true"`. Testado. |
| Troca de tela | Cumprido. O foco vai para o título da tela nova, e o leitor de tela anuncia a tela. O botão Voltar do navegador volta à tela anterior. Testado. |
| Foco sempre visível | Cumprido. Contorno de 2 px, com contraste de 10,24:1 a 10,68:1. |
| Status e prioridade além da cor | Cumprido. A tela escreve "bom lead", "descartar", "P1", "P2", "P3", "concorda" e "diverge". O modo escolhido leva um "✓". |
| Rótulo em cada campo | Cumprido. O campo da chave é do tipo senha, com rótulo. Os botões têm texto. A tabela tem legenda e cabeçalhos de coluna. |
| Erros e avisos em texto | Cumprido. O erro usa `role="alert"`. O lead selecionado é anunciado por uma frase curta numa região de status. |
| Ampliação de 200% | Cumprido. As colunas dependem do espaço ao lado do menu. Com menos de 900 px de conteúdo, os painéis empilham. Abaixo de 760 px de janela, o menu vira uma gaveta por cima da tela. Testado em 1440, 1366, 1280, 1024 e 390 px, sem rolagem horizontal. O nome do lead ficou com 178 px ou mais. |
| Movimento reduzido | Implementado no CSS e no JavaScript (`prefers-reduced-motion: reduce`), desligando animações e transições, inclusive menu, troca de tela, dropdowns, acordeões, gaveta de detalhe e números do dashboard. Não foi testado com a preferência ligada no sistema. |
| Contraste de 7:1 | **Não cumprido.** O compromisso inicial era mais rígido do que o nível AA. A medida ficou em AA: o menor valor é 5,76:1, contra o mínimo de 4,5:1. |

### Contraste medido

Fórmula do WCAG, com a transparência dos fundos incluída.

| Par | Razão | Mínimo |
| --- | --- | --- |
| Texto principal sobre o fundo | 13,96:1 | 4,5:1 |
| Texto secundário sobre o fundo | 7,16:1 | 4,5:1 |
| Texto secundário sobre a superfície mais clara | 6,03:1 | 4,5:1 |
| Bege sobre vinho (botão e selo P1) | 8,27:1 | 4,5:1 |
| Selo "bom lead" (verde) | 7,70:1 a 8,85:1 | 4,5:1 |
| Aviso CUIDADO, texto e rótulo | 7,82:1 a 12,94:1 | 4,5:1 |
| Aviso ATENÇÃO, texto e rótulo | 6,66:1 a 11,89:1 | 4,5:1 |
| Menor valor medido: selo "descartar" sobre a linha selecionada | 5,76:1 | 4,5:1 |
| Borda do campo da chave | 3,66:1 | 3:1 |

A medição encontrou uma falha, que foi corrigida: a borda do campo da chave tinha 1,74:1.

## Limitações conhecidas

- Os selos do README são decorativos. O conteúdo deles se repete no texto.
- Com um ranking na tela, as setas para cima e para baixo selecionam leads e não rolam a página. Use Tab ou a roda do mouse para rolar.
- Na tela Nova análise, os títulos do painel de etapas vêm antes do título principal na ordem da página.
- Os números do dashboard trocam dígito por dígito. Cada número tem um rótulo com o valor inteiro, para o leitor de tela não ler dígito por dígito. Isso não foi testado com um leitor de tela.
- O nome do lead na tabela tem 21 px de altura. A linha inteira também é clicável. Os botões da tela têm 40 px. O nível AA do WCAG 2.2 pede 24 px.
- A tela pede as fontes ao Google Fonts ao abrir. Sem internet, ela usa as fontes do sistema. Isso não foi testado.
- O Vitra lê o que o CSV traz. Ele não corrige campos ausentes ou confusos na origem.
- A LLM escreve o motivo de cada lead em português. A clareza do texto varia de uma resposta para outra.

## Relatar uma barreira

Se algo no projeto ou na documentação for difícil de usar no seu ambiente, [abra uma issue](https://github.com/JoaoVittorLara/Vitra/issues/new).
Descreva o que você tentava fazer, a tecnologia assistiva que usa e onde parou.
Relatos de acessibilidade são tratados como bugs.
