# Política de segurança

Esta página diz o que reportar, onde reportar e o que fica fora do escopo.

## O que reportar

Reporte qualquer falha que exponha uma chave, vaze dado de lead ou execute código que não devia. Exemplos:

- Uma chave de API (`GROQ_API_KEY` ou `PAGESPEED_API_KEY`) em um arquivo, em um commit ou em uma mensagem de erro.
- Um caminho de código que envia à LLM o nome, o telefone, o e-mail ou um link de um lead. A lista dos campos enviados é `CAMPOS_PARA_LLM`, em `src/llm.py`.
- Um lead real, um gabarito ou um arquivo de cache dentro do repositório.
- Na interface web: um servidor que escuta fora de `127.0.0.1`, uma resposta que devolve a chave ao navegador, ou texto do CSV que vira HTML na tela.

## Como o projeto protege os dados

- A chave vem só do arquivo `.env`, que está no `.gitignore`. Só o `src/config.py` lê a chave.
- O `src/load.py` remove telefone, WhatsApp, e-mail, links, endereço, CEP e anotações antes de qualquer outra etapa.
- Dados reais ficam em `data/real/`, o cache em `cache/` e o gabarito em `data/gabarito_*.csv`. Os três estão fora do Git.
- Os testes não chamam a API real.
- Antes de cada commit, o conteúdo de cada arquivo é lido e examinado em busca de chaves, contatos e caminhos da máquina. O autor aprova a lista de arquivos antes do commit.

## Como a interface web protege os dados

- O servidor escuta só em `127.0.0.1`. Outra máquina da rede não consegue abrir a tela.
- A chave digitada na tela vale para um pedido. O servidor não a grava, não a registra em log e não a devolve em nenhuma resposta.
- O erro da API chega à tela como uma frase do projeto. O texto bruto do erro nunca é repetido, porque ele poderia conter dados da chave.
- O arquivo enviado tem limite de 5 MB. Um arquivo maior, de outro formato ou sem leads recebe uma mensagem de erro clara.
- Todo texto do CSV entra na tela como texto, nunca como HTML. Os testes de navegador usaram um CSV com `<img onerror>`, `<script>` e `<svg onload>` na empresa, na categoria e no bairro. Nada executou.
- As colunas de contato nunca vão para a LLM nem saem na resposta de `/classificar`. Elas são lidas separadamente apenas no ambiente local (`127.0.0.1`) para habilitar os botões de atalho da tela (WhatsApp, site e Google Maps).
- O histórico guarda cada análise em `historico/` (pasta fora do Git), sem a chave de API, podendo guardar o status comercial e os links locais de contato da sua máquina em um bloco separado (`contatos_locais`). O nome do arquivo de cada análise nasce no servidor. O nome enviado pelo usuário nunca vira caminho. A rota `GET /api/historico/{id}` só aceita um id no formato do servidor, então um pedido não lê arquivos fora da pasta. Há testes para os dois casos.
- Os ícones (`web/assets/icones.svg`) e o seletor de datas (`web/assets/vendor/flatpickr/`) ficam hospedados dentro do projeto. A tela não carrega scripts de CDN.
- As consultas técnicas opcionais aos sites nos modos Normal e Profundo (Raio-X HTML, PageSpeed Insights, DNS MX/NS e saúde de links internos) validam todas as URLs contra SSRF: recusam esquemas fora de `http`/`https`, credenciais embutidas, `localhost`, IPs privados/reservados e domínios de teste (`.example`, `.local`), além de limitar o download do HTML a 512 KB.
- A Mini-Auditoria HTML/PDF escapa 100% dos textos com `html.escape()` e nunca inclui chaves de API, contatos privados ou campos internos de qualificação.

## Se a sua chave vazar

1. Apague a chave no painel do provedor. Groq: [console.groq.com](https://console.groq.com). PageSpeed: Google Cloud.
2. Crie uma chave nova e cole no `.env`.
3. Não basta apagar o arquivo nem o commit. O Git guarda o histórico, e um bot pode copiar a chave em minutos.

## Limites conhecidos

- **O CSV é entrada não confiável.** Os campos de texto (categoria, bairro e cidade) vão à LLM. Um CSV feito de má-fé pode tentar influenciar o veredito. A validação limita a resposta ao formato do veredito, mas não impede um veredito errado. Não há teste contra esse ataque. Use só CSVs que você mesmo exportou.
- **O CSV ranqueado não neutraliza fórmulas.** O texto do CSV de entrada (empresa, categoria, bairro e cidade) vai para o CSV de saída. Uma célula que comece com `=`, `+`, `-` ou `@` pode virar fórmula quando alguém abre o arquivo no Excel. Use só CSVs que você mesmo exportou.
- **A tela pede as fontes ao Google Fonts ao abrir.** Isso expõe ao Google o endereço IP de quem abre a tela. Nenhum dado de lead vai junto.
- **O histórico guarda os dados da análise em texto simples.** Ele fica na pasta `historico/`, fora do Git, e inclui o nome das empresas, o status comercial e os contatos locais (WhatsApp, telefone, site e Google Maps) usados pelos botões da tela. Quem tem acesso à máquina consegue ler. Para apagar, apague a pasta.
- **O cache guarda vereditos em texto simples.** Ele não tem dado de contato, mas tem a categoria e a cidade de cada lead. Mantenha a pasta `cache/` fora do Git, como o `.gitignore` já faz.

## Onde reportar

Use o [formulário privado de vulnerabilidades do GitHub](https://github.com/JoaoVittorLara/Vitra/security/advisories/new). Não abra uma issue pública para problemas de segurança.

## Fora do escopo

- Falhas no Groq, no modelo ou nas bibliotecas. Reporte aos projetos deles.
- Falhas no Prospecta. Reporte ao [repositório do Prospecta](https://github.com/herbertcarnaubadesouza/google-maps-claude-kit-sales).
- Problemas que só aparecem depois que você expõe um servidor local à rede sem autenticação.
- O limite de pedidos da chave gratuita. É o comportamento esperado do Groq, descrito no [README](README.md#custo).
- Uma resposta errada da LLM sobre um lead. É um limite de precisão, não de segurança. Veja as [limitações](README.md#limitações).
