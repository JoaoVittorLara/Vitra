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

## Interface web (planejada)

A interface web ainda não existe. Ela é a Fase 9 do projeto. Estes são os compromissos para ela. O autor confere cada item quando a interface existir e atualiza esta página com o resultado.

- Navegação completa pelo teclado: Tab entre os controles, as setas para cima e para baixo entre os leads, Esc para fechar o detalhe.
- Foco sempre visível.
- Contraste: o texto pequeno usa só as cores com contraste de 7:1 ou mais sobre o fundo. A cor de texto atenuada, com 3,66:1, não é usada em texto pequeno.
- Status e prioridade em texto ou número, além da cor: "sim", "não", "P1", "P2" e "P3".
- Respeito à preferência de movimento reduzido do sistema.
- Rótulo visível em cada campo. O campo da chave é do tipo senha, com rótulo.
- Ampliação de 200% sem perder conteúdo.

## Limitações conhecidas

- Os selos do README são decorativos. O conteúdo deles se repete no texto.
- O Vitra lê o que o CSV traz. Ele não corrige campos ausentes ou confusos na origem.
- A LLM escreve o motivo de cada lead em português. A clareza do texto varia de uma resposta para outra.

## Relatar uma barreira

Se algo no projeto ou na documentação for difícil de usar no seu ambiente, [abra uma issue](https://github.com/JoaoVittorLara/Vitra/issues/new).
Descreva o que você tentava fazer, a tecnologia assistiva que usa e onde parou.
Relatos de acessibilidade são tratados como bugs.
