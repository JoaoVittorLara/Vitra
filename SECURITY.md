# Política de segurança

Esta página diz o que reportar, onde reportar e o que fica fora do escopo.

## O que reportar

Reporte qualquer falha que exponha uma chave, vaze dado de lead ou execute código que não devia. Exemplos:

- Uma chave de API (`GROQ_API_KEY` ou `PAGESPEED_API_KEY`) em um arquivo, em um commit ou em uma mensagem de erro.
- Um caminho de código que envia à LLM o nome, o telefone, o e-mail ou um link de um lead. A lista dos campos enviados é `CAMPOS_PARA_LLM`, em `src/llm.py`.
- Um lead real, um gabarito ou um arquivo de cache dentro do repositório.
- Na interface web, quando ela existir: um servidor que escuta fora de `127.0.0.1`, ou uma tela que devolve a chave inteira ao navegador.

## Como o projeto protege os dados

- A chave vem só do arquivo `.env`, que está no `.gitignore`. Só o `src/config.py` lê a chave.
- O `src/load.py` remove telefone, WhatsApp, e-mail, links, endereço, CEP e anotações antes de qualquer outra etapa.
- Dados reais ficam em `data/real/`, o cache em `cache/` e o gabarito em `data/gabarito_*.csv`. Os três estão fora do Git.
- Os testes não chamam a API real.
- Antes de cada commit, o conteúdo de cada arquivo é lido e examinado em busca de chaves, contatos e caminhos da máquina. O autor aprova a lista de arquivos antes do commit.

## Se a sua chave vazar

1. Apague a chave no painel do provedor. Groq: [console.groq.com](https://console.groq.com). PageSpeed: Google Cloud.
2. Crie uma chave nova e cole no `.env`.
3. Não basta apagar o arquivo nem o commit. O Git guarda o histórico, e um bot pode copiar a chave em minutos.

## Limites conhecidos

- **O CSV é entrada não confiável.** Os campos de texto (categoria, bairro e cidade) vão à LLM. Um CSV feito de má-fé pode tentar influenciar o veredito. A validação limita a resposta ao formato do veredito, mas não impede um veredito errado. Não há teste contra esse ataque. Use só CSVs que você mesmo exportou.
- **O cache guarda vereditos em texto simples.** Ele não tem dado de contato, mas tem a categoria e a cidade de cada lead. Mantenha a pasta `cache/` fora do Git, como o `.gitignore` já faz.

## Onde reportar

Use o [formulário privado de vulnerabilidades do GitHub](https://github.com/JoaoVittorLara/Vitra/security/advisories/new). Não abra uma issue pública para problemas de segurança.

## Fora do escopo

- Falhas no Groq, no modelo ou nas bibliotecas. Reporte aos projetos deles.
- Falhas no Prospecta. Reporte ao [repositório do Prospecta](https://github.com/herbertcarnaubadesouza/google-maps-claude-kit-sales).
- Problemas que só aparecem depois que você expõe um servidor local à rede sem autenticação.
- O limite de pedidos da chave gratuita. É o comportamento esperado do Groq, descrito no [README](README.md#custo).
- Uma resposta errada da LLM sobre um lead. É um limite de precisão, não de segurança. Veja as [limitações](README.md#limitações).
