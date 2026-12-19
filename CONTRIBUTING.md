# Como contribuir

Esta página diz como corrigir um erro ou propor uma mudança no Vitra.

- **Reporte erros com uma issue.** Inclua o comando exato, a mensagem de erro completa e o seu sistema.
- **Mantenha cada pull request pequeno.** Uma mudança por pull request.
- **Rode os testes antes de abrir o pull request.** Execute `python -m pytest tests -q`. Todos devem passar.
- **Escreva um teste para cada comportamento novo.** Os testes não chamam a API real. Use um cliente simulado e uma pasta temporária para o cache.
- **Mantenha a lógica em `src/`.** A linha de comando e a interface só chamam funções de `src/`.
- **Mantenha a tela simples.** A pasta `web/` usa HTML, CSS e JavaScript puros, sem framework e sem etapa de build (única exceção: o seletor de datas Flatpickr hospedado localmente em `web/assets/vendor/flatpickr/`). Todo texto que vem do CSV entra na tela com `textContent`, nunca como HTML.
- **Use Python 3.11 ou superior.** Só adicione uma dependência nova com um bom motivo, e atualize o `requirements.txt`.
- **Registre o motivo de uma mudança no critério.** Mudar o prompt final (v3) ou as regras muda as métricas. Ajuste o prompt só com o conjunto de ajuste. O conjunto de teste serve só para medir.
- **Envie mudanças do Prospecta ao repositório dele.** Este projeto só lê o CSV que o Prospecta exporta.

## O que nunca vai para o Git

- O arquivo `.env`, uma chave de API ou um token.
- Leads reais, telefones, e-mails e a pasta `data/real/`.
- A pasta `cache/`.
- Os arquivos de gabarito (`data/gabarito_*.csv`). O gabarito não está no repositório. Escreva o seu, com o formato descrito no [README](README.md#limitações).

O `.gitignore` cobre esses itens. Mesmo assim, antes de cada commit, execute `git status` e leia o `git diff --cached`. Um arquivo enviado ao GitHub fica no histórico mesmo depois de apagado.
