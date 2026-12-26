# Vitra

<p align="center">
  <a href="https://github.com/JoaoVittorLara/Vitra/stargazers"><img alt="Estrelas no GitHub" src="https://img.shields.io/github/stars/JoaoVittorLara/Vitra?style=flat-square&color=f59e0b"></a>
  <a href="https://github.com/JoaoVittorLara/Vitra/commits/main"><img alt="Último commit" src="https://img.shields.io/github/last-commit/JoaoVittorLara/Vitra?style=flat-square&color=334155"></a>
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/license-MIT-73031C?style=flat-square"></a>
  <img alt="O modo regras roda 100% offline" src="https://img.shields.io/badge/modo%20regras-offline-059669?style=flat-square">
  <img alt="Modo IA exige chave própria" src="https://img.shields.io/badge/modo%20IA-chave%20pr%C3%B3pria-334155?style=flat-square">
</p>

<p align="center">
  <img alt="Python 3.11 ou superior" src="https://img.shields.io/badge/Python-3.11%2B-334155?style=flat-square&logo=python&logoColor=white">
  <img alt="pandas" src="https://img.shields.io/badge/pandas-334155?style=flat-square&logo=pandas&logoColor=white">
  <img alt="pydantic" src="https://img.shields.io/badge/pydantic-334155?style=flat-square&logo=pydantic&logoColor=white">
  <img alt="pytest" src="https://img.shields.io/badge/pytest-334155?style=flat-square&logo=pytest&logoColor=white">
  <img alt="Groq, modelo gpt-oss-120b" src="https://img.shields.io/badge/Groq-gpt--oss--120b-334155?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-334155?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="HTML" src="https://img.shields.io/badge/HTML-334155?style=flat-square&logo=html5&logoColor=white">
  <img alt="CSS" src="https://img.shields.io/badge/CSS-334155?style=flat-square&logo=css&logoColor=white">
  <img alt="JavaScript" src="https://img.shields.io/badge/JavaScript-334155?style=flat-square&logo=javascript&logoColor=white">
</p>

<p align="center"><sub>Última verificação: 26/12/2026, com Python 3.14.7 no Windows 11. 158 testes passam.</sub></p>

Qualificador de leads com LLM. O Vitra lê os leads que o Prospecta exporta, dá um veredito para cada um e mede o resultado contra regras escritas em código e contra um gabarito.

**Resultado em uma linha:** com o critério de um especialista em prospecção, a LLM acertou 20 de 20 leads de teste. Regras simples em código, sem esse critério, acertaram 11 de 20. As regras do especialista em código também acertaram 20 de 20.

> [!IMPORTANT]
> **Antes de usar o Vitra:**
> - **Chave de API própria (modo IA):** o Vitra exige que cada usuário informe a própria chave de API para fazer a avaliação com IA. Nenhuma chave vem incluída no projeto. Para testar sem chave e sem internet, use o modo **Regras** (100% offline e sem limite).
> - **Somente arquivos CSV do Prospecta:** o programa aceita **estritamente arquivos CSV** exportados pelo [Prospecta](https://github.com/herbertcarnaubadesouza/google-maps-claude-kit-sales) (21 colunas, separador `;`, UTF-8). Outros formatos (como `.xlsx` ou planilhas com outras colunas) são recusados.
> - **Uso local:** o Vitra roda apenas na sua máquina (`127.0.0.1`), sem login e sem banco de dados.

| Objetivo | Comece aqui |
| --- | --- |
| Rodar em poucos minutos, sem chave | [Como executar](#como-executar) |
| Usar uma tela, sem o terminal | [Interface web](#interface-web) |
| Ver o resultado da avaliação | [Resultados](#resultados) |
| Entender o critério de qualificação | [As regras do especialista](#as-regras-do-especialista) |
| Saber o que vai para a LLM | [O que vai para a LLM e o que não vai](#o-que-vai-para-a-llm-e-o-que-não-vai) |
| Conhecer os limites | [Limitações](#limitações) e [Custo](#custo) |
| Usar com responsabilidade | [Uso responsável](#uso-responsável) |
| Tirar uma dúvida | [Perguntas frequentes](#perguntas-frequentes) |

---

## O problema

O Prospecta exporta dados objetivos de cada empresa: categoria, bairro, nota, avaliações, site e canais de contato. Ele não diz se a empresa é um bom lead para uma proposta de site de cerca de R$ 1.500. Essa avaliação era feita à mão, lead por lead.

O projeto responde a duas perguntas:

1. Uma LLM consegue fazer essa avaliação?
2. Ela faz melhor que regras simples?

## A abordagem

```
CSV do Prospecta
      │
  Limpeza ........ lê o CSV, remove os contatos e cria um identificador por lead
      │
      ├── Regras ........ aplica o critério em código, offline e sem custo
      ├── IA (LLM) ...... envia os dados sem contato à IA, valida e guarda no cache
      │
  Avaliação ...... compara os vereditos com o gabarito manual
      │
  Ranking ........ gera o CSV ranqueado (ou exibe na interface web)
```

- **Veredito:** a resposta para um lead. Tem `bom_lead` (sim ou não), `prioridade` (1 a 3) e `motivo`.
- **Gabarito:** os vereditos de referência. O autor escreveu 30, com base em mais de 150 empresas que já contatou.
- **Conjunto de ajuste (10 leads):** serve para melhorar o prompt.
- **Conjunto de teste (20 leads):** serve só para medir.
- **Baseline:** o classificador de regras, sem LLM.
- **Modelo:** `openai/gpt-oss-120b`, no Groq, com temperatura 0 e resposta em JSON com esquema estrito.
- **Validação:** o `pydantic` recusa qualquer resposta fora do formato do veredito.
- **Cache:** cada resposta fica em um arquivo. A chave junta o lead, o provedor, o modelo e o texto do prompt. A segunda execução não chama a API.

## Resultados

Conjunto de teste, 20 leads:

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline simples ("sem site próprio = bom lead") | 55% | 82% | 56% | 11 de 20 |
| Regras do especialista em código | 100% | 100% | 100% | 20 de 20 |
| Classificador LLM (prompt v3) | 100% | 100% | 100% | 20 de 20 |

As matrizes de confusão estão em [results/metricas_teste_v3.md](results/metricas_teste_v3.md).

**Como ler este resultado:**

- **O conhecimento do especialista é o que faz diferença.** O baseline simples erra 9 de 20, quase sempre por descartar quem já tem site.
- **A LLM aplicou o critério sem erro em 20 leads que não viu no ajuste.** Ela recebeu as regras em texto, no prompt.
- **A LLM não superou as regras em código: empatou.** Para um critério que cabe em 5 regras, o código resolve, custa zero e não depende de API. A LLM passa a valer quando o dado é texto livre, como as avaliações dos clientes. Este projeto não testou esse caso.

## As regras do especialista

Aplicadas nesta ordem. A primeira que serve decide.

1. Nota abaixo de 4,0, ou sem nota: não vale entrar em contato.
2. Tem rede social: vale a pena. Os dados não dizem se a rede social é boa ou não.
3. Tem site próprio e outros canais: vale a pena se conseguir fazer melhor. Os dados não dizem se o site é bom ou não.
4. Só WhatsApp: vale entrar em contato, com chance baixa.
5. Só telefone fixo: não vale.

## Versões do prompt

| Versão | Critério | Acertos no ajuste (10 leads) |
| --- | --- | --- |
| `v1` | Escrito antes de ouvir o especialista: "sem site próprio e bem avaliado = bom lead". | 6 de 10 |
| `v2` | As 5 regras do especialista. | 10 de 10 |
| `v3` (avaliação final) | As mesmas 5 regras. Muda só a escrita do motivo. | 10 de 10 |
| `v4` | Mantém as 5 regras e amplia o diagnóstico com tipo de oferta, pontos de atenção e gancho de abordagem. | Avaliação histórica mantida na `v3` |
| `v5` (padrão do Modo Normal) | Classificação em lotes otimizados com ficha compacta, Raio-X HTML, PageSpeed e persona do vendedor. | Avaliação histórica mantida na `v3` |
| `v6` (padrão do Modo Profundo) | Lotes de 3 leads com sinais de DNS/links, tese de venda, Top 3 melhorias e 3 variações de abordagem (Curta, Consultiva e Áudio 30s). | Avaliação histórica mantida na `v3` |

- **Do v1 para o v2:** o v1 tratava "já tem site e boa presença digital" como baixa chance. O especialista julga de outro jeito: o que decide é a chance de o negócio responder e querer visibilidade.
- **Do v2 para o v3:** o v2 escrevia motivos como "Regra 2 aplicada: ... portanto bom_lead true". O v3 pede uma frase natural, para um vendedor ler antes de ligar.
- **Do v3 para o v4:** mantém as 5 regras sem alterar o experimento do gabarito, mas usa sinais derivados sem contato (quantidade de canais, faixa de avaliações e perfil de presença) para gerar um diagnóstico mais útil antes do contato: tipo de oferta (`site novo` ou `melhoria de site`), pontos de atenção e um gancho de abordagem pronto para copiar.

O prompt foi ajustado só com o conjunto de ajuste. O conjunto de teste rodou duas vezes, com o v2 e com o v3, e deu o mesmo resultado. O v3 não corrige erro do teste, porque o v2 não teve erro.

## Erros

**Prompt v1, no conjunto de ajuste (4 erros):**

| Lead | Gabarito | LLM | Causa provável |
| --- | --- | --- | --- |
| Patas Felizes Pet Center | sim | não | O prompt tratava boa presença digital como baixa chance. |
| Clínica Odontológica Sorriso Pleno | sim | não | A mesma causa. |
| Escritório Jurídico Alvorada | não | sim | Sem nota e sem canais, e a LLM leu a falta de dados como oportunidade. |
| Madeireira Pau Brasil | não | sim | Nota 3,8, e a LLM chamou o negócio de "ativo". |

**Baseline simples, no conjunto de teste (9 erros):** 7 por descartar leads com site próprio e 2 por aceitar leads com nota abaixo de 4,0.

**Prompt v3, no conjunto de teste:** nenhum erro no veredito. Um desvio no campo que não é medido: a LLM deu prioridade 2 a um lead que só tem WhatsApp, e o prompt pede 3.

## O que vai para a LLM e o que não vai

| Vai para a LLM | Não vai |
| --- | --- |
| categoria, bairro, cidade, UF | nome da empresa |
| nota e número de avaliações | telefone, WhatsApp e e-mail |
| tipo de telefone (fixo ou celular) | endereços do site e das redes sociais |
| se tem site, WhatsApp, e-mail, Instagram, Facebook e LinkedIn (sim ou não) | endereço, CEP e link do Google Maps |
| se o "site" é só um perfil de rede social | status e anotações do Prospecta |
| sinais derivados sem contato (quantidade de canais, faixa de avaliações e perfil de presença) | qualquer dado que identifique a empresa |

O Vitra remove as colunas de contato antes de qualquer outra etapa. Testes automatizados conferem que nenhum e-mail, telefone ou link sai dessa limpeza.

## Como se compara

| | Vitra com LLM | Vitra só com regras | Avaliar à mão | Perguntar a um chat de IA |
| --- | --- | --- | --- | --- |
| Precisa de chave e de internet | Sim, chave do Groq | Não | Não | Sim, conta no serviço |
| O que sai do seu computador | 17 campos, sem contato | Nada | Nada | O que você colar |
| Mesma entrada, mesma resposta | Sim (temperatura 0 e cache) | Sim | Depende da pessoa e do dia | Não garantido |
| Explica o motivo de cada lead | Sim, em frase natural | Sim, em frase fixa | Só se você escrever | Sim, sem formato fixo |
| Aplica o seu critério | Se estiver no prompt | Se estiver no código | Sim | Só se você descrever a cada conversa |
| Limite de volume | 1.000 leads novos por dia (chave gratuita) | Sem limite | O seu tempo | O limite do plano |
| Medido contra um gabarito | Sim, 20 de 20 | Sim, 20 de 20 | É o próprio gabarito | Não |

Com um critério de 5 regras, o modo `regras` faz o mesmo trabalho de graça. O modo LLM vale mais quando o critério depende de texto livre.

## Limitações

- **O gabarito segue as mesmas 5 regras.** O autor escreveu os 30 vereditos. Depois, 10 deles foram revisados para seguir as regras que ele mesmo ditou. Por isso as regras em código acertam 100% por construção. A comparação mede se a LLM aplica o critério tão bem quanto o código, e não se ela julga melhor que uma pessoa.
- **São 30 leads fictícios (não são empresas reais).** As 30 empresas de `data/leads_ficticios.csv` foram criadas apenas para testar as ferramentas do Vitra (nomes, endereços, domínios `.example` e telefones são inventados). Com tão poucos leads, um acerto ou erro muda a acurácia em 5 pontos.
- **Faltam dados que o especialista usa.** O Prospecta não exporta comentários do Google Maps, qualidade do atendimento nem se a rede social teve post recente. A LLM também não recebe o nome da empresa (redes repetidas no mesmo CSV são sinalizadas localmente, sem enviar o nome).
- **A prioridade não é medida.** As métricas olham só o campo `bom_lead`.
- **O gabarito não está no repositório.** Para reproduzir as métricas, escreva `data/gabarito_ajuste.csv` e `data/gabarito_teste.csv` com as colunas `lead_id`, `bom_lead` (`sim` ou `não`), `prioridade` e `motivo`.
- **Um provedor só.** O projeto usa o Groq como provedor padrão de IA.
- **Testado só no Windows 11.** O código é Python puro e deve rodar em Linux e macOS, mas ninguém conferiu.
- **A tela pede as fontes ao Google Fonts ao abrir.** Isso atrasa a primeira renderização em cerca de 1 segundo. O comportamento sem internet não foi testado.
- **O CSV é entrada não confiável.** Os campos de texto (categoria, bairro e cidade) vão à LLM. Um CSV feito de má-fé pode tentar influenciar o veredito. A validação limita a resposta ao formato do veredito, mas não impede um veredito errado. Não há teste contra esse caso. Veja [SECURITY.md](SECURITY.md).

## Custo

- **R$ 0,00.** O projeto usa o plano gratuito do Groq.
- **Limites da chave gratuita, medidos em 13/11/2026:** 1.000 pedidos por dia e 8.000 tokens por minuto.
- **Tempo:** 20 leads levaram cerca de 2 minutos, com as esperas do limite por minuto. Em uso real pela tela, 92 leads novos levaram de 12 a 14 minutos (17 já estavam no cache).
- **Cada lead novo gasta um pedido.** Um lead já classificado vem do cache e não gasta nada.
- **Um CSV com mais de 1.000 leads novos não termina em um dia no modo LLM.** O modo `regras` não tem limite.

## Uso responsável

O Vitra não coleta dados. Ele lê o CSV que o Prospecta exporta. A coleta no Google Maps é do Prospecta: siga os termos do Google e os avisos que ele mostra.

- **Dados reais ficam fora do Git.** Use `data/real/`. Nunca ponha lead real, telefone, e-mail, cache ou gabarito no repositório público.
- **LGPD.** Nome, telefone e e-mail de uma empresa individual podem ser dados pessoais. Use para contato comercial legítimo e atenda ao pedido de quem quiser sair da lista. Isto não é aconselhamento jurídico.
- **A LLM só recebe dados sem contato.** O CSV ranqueado também não traz contato. Ele fica ao lado do CSV de entrada.
- **O ranking é uma ferramenta auxiliar para apoiar o contato com clientes.** A análise é feita por IAs que podem cometer erros (ou por regras fixas sobre dados incompletos) e não substitui a revisão de quem vende antes de ligar.
- **Respeite os limites da chave.** A chave gratuita aceita 1.000 pedidos por dia e 8.000 tokens por minuto. A interface mostra esse aviso.

## Perguntas frequentes

**O Vitra é gratuito?**
Sim. A licença é MIT. O modo LLM usa o plano gratuito do Groq, com limites. O modo `regras` não tem custo nem limite.

**Preciso de uma chave de API?**
Só para o modo LLM. Sem chave, use `--classificador regras`.

**Para que serve a LLM, se as regras empatam?**
Ela aplica o critério escrito em texto e explica cada veredito em uma frase natural. Ela ajuda mais quando o critério depende de texto livre, como a descrição do negócio. Este projeto não testou esse caso.

**Posso usar outro modelo ou outro provedor?**
Outro modelo do Groq: mude `LLM_MODELO` no `.env`. Outro provedor: altere só `src/config.py` e `src/llm.py`. Depois do ajuste, rode a avaliação de novo: o cache não reaproveita respostas de outro modelo.

**Funciona com o CSV de outra ferramenta?**
Só com o formato do Prospecta: 21 colunas, separador `;` e UTF-8. Com outro formato, o erro lista as colunas que faltam.

**Os 100% provam que a LLM é boa?**
Não. O gabarito segue as mesmas regras que o prompt. Leia [Limitações](#limitações).

**Posso usar dados do Google Maps?**
Os termos do Google restringem a coleta automática, e telefones e e-mails podem ser dados pessoais. Leia [Uso responsável](#uso-responsável).

## Como executar

Requisitos: Python 3.11 ou superior e Git.

```bash
git clone https://github.com/JoaoVittorLara/Vitra.git
cd Vitra
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux e macOS
pip install -r requirements.txt
```

Se o caminho da pasta tiver `[` ou `]`, o `Activate.ps1` do Windows falha. Nesse caso, chame o Python do ambiente pelo caminho, como `.venv\Scripts\python.exe -m pytest tests`.

**Sem chave e sem custo**, com as regras do especialista em código:

```bash
python -m src.cli data/leads_ficticios.csv --classificador regras
```

**Com a LLM:**

1. Crie uma chave gratuita em [console.groq.com](https://console.groq.com).
2. Copie `.env.example` para `.env` e cole a chave em `GROQ_API_KEY`.
3. Execute:

```bash
python -m src.cli data/leads_ficticios.csv
```

Os dois comandos gravam `data/leads_ficticios_ranqueado.csv`. Há um exemplo pronto no repositório: [data/leads_ficticios_ranqueado.csv](data/leads_ficticios_ranqueado.csv).

**Testes:**

```bash
python -m pytest tests
```

Os 158 testes não chamam a API: eles usam um cliente simulado.

**Métricas** (exigem os dois arquivos de gabarito):

```bash
python -m src.evaluate ajuste
python -m src.evaluate teste --final
```

## Interface web

Para quem prefere uma tela ao terminal. Ela roda só na sua máquina.

**Para abrir:** dê dois cliques em `iniciar.bat` (Windows) ou rode `python api.py`. A tela abre em `http://127.0.0.1:8000`. Para parar, feche a janela do terminal.

**A barra superior** concentra cinco telas:

- **Dashboard**, a primeira tela. Ela soma todas as análises: arquivos analisados, empresas analisadas, nota média, bons leads, as prioridades, o modo de cada análise, as 5 últimas análises e um aviso de comparação quando o mesmo arquivo foi analisado mais de uma vez. Uma empresa que aparece em vários arquivos conta uma vez.
- **Nova análise.** Um assistente guiado em quatro etapas:
  1. **Enviar CSV.** Arraste o arquivo, escolha um arquivo ou use "Usar dados de exemplo".
  2. **Modo e chave.** Mostra o resumo do arquivo (com avisos de linhas sem nome ou duplicadas), os três modos de análise ativos (**Rápido** offline/grátis, **Normal** com IA + Raio-X HTML/PageSpeed e **Profundo** Top 60 com DNS, links internos, 3 abordagens e Mini-Auditoria), a persona do vendedor, o status da chave Groq, o uso estimado da API e o painel **Avançado** (versão do prompt, temperatura, pré-filtro, short-circuit, PageSpeed, DNS, links e cache).
  3. **Classificar.** Mostra o progresso ao vivo por lead, cronômetro decorrido, velocidade, tempo restante, leads economizados, os últimos leads classificados, resultado parcial por prioridade e botões **Pausar/Retomar** e **Cancelar** preservando o cache.
  4. **Revisar e baixar.** Exibe o resumo da conclusão (incluindo tempo total e média por lead), prévia do Top 3 e atalhos para abrir o ranking completo ou baixar o CSV ranqueado.
- **Analisados.** Lista as análises gravadas, da mais nova para a mais antiga, com busca por arquivo, filtro por modo (**Rápido**, **Normal** e **Profundo**), filtro de datas por calendário (1 dia, intervalo livre, mês inteiro, ano inteiro e atalhos rápidos) e comparação entre versões do mesmo arquivo. Ao selecionar uma análise, abre a tela dedicada de ranking com cartões clicáveis (incluindo **Tempo total** e média por lead), busca por lead ou bairro, chips rápidos, menu **Filtrar** combinável e painel lateral de prospecção (Raio-X técnico e PageSpeed, tese de venda, Top 3 melhorias, abas de 3 abordagens **Curta / Consultiva / Áudio 30s**, **Mini-Auditoria (PDF / HTML)**, **Abrir WhatsApp**, **Copiar**, **Marcar como contatado**, **Descartar**, **Regenerar** abordagem com IA e **Reanalisar no modo Normal**).
- **Dicas.** Orientações rápidas de preenchimento da planilha, escolha entre Rápido e Normal, uso do cache e atalhos da tela.
- **Configuração.** Escolha entre os modos de análise. No modo Normal, cole a chave do Groq, a menos que o `.env` já tenha uma. A tela mostra o modelo, a versão do prompt e os campos que vão à LLM. Nada desta tela é salvo.

**Histórico:** cada classificação feita pela tela vira um arquivo JSON na pasta `historico/`. A pasta fica fora do Git, porque guarda o nome das empresas, o status comercial e os links locais de contato da sua máquina. Para apagar o histórico, apague a pasta.

**Como usar o teclado:** Tab entre os controles, as setas para cima e para baixo entre os leads, `W` para abrir o WhatsApp, `C` para copiar a abordagem, `Esc` para fechar filtros, modais ou o painel de detalhes e `Ctrl+Enter` para classificar.

**O que a tela garante:**

- O servidor só aceita conexões da própria máquina (`127.0.0.1`).
- A chave digitada vale para um pedido. O servidor não a grava nem a devolve.
- As colunas de contato do CSV não vão para a LLM.
- O texto do CSV aparece como texto. Ele nunca vira HTML.
- O modo LLM mostra o limite da chave gratuita: 1.000 pedidos por dia e 8.000 tokens por minuto.

**O que a tela não faz:** calcular acurácia (um CSV qualquer não tem gabarito; as métricas continuam na linha de comando), abrir perfis de redes sociais, ler comentários do Google Maps, consultar a Meta Ads Library, avaliar atendimento ou entrar em contato automático com leads.

<details>
<summary><strong>Estrutura do repositório</strong></summary>

```
Vitra/
├── api.py                              API da interface web
├── iniciar.bat                         abre a interface com dois cliques
├── web/                                a tela: index.html, style.css, app.js, ícones e seletor de datas local (Flatpickr)
├── data/
│   ├── leads_ficticios.csv             30 leads inventados, no formato do Prospecta
│   └── leads_ficticios_ranqueado.csv   exemplo de saída
├── prompts/
│   ├── classificar_v1.txt              histórico dos prompts (v1 a v3 da avaliação)
│   ├── classificar_v2.txt
│   ├── classificar_v3.txt
│   ├── classificar_v4.txt              diagnóstico estruturado unitário
│   ├── classificar_v5_lote.txt         lote otimizado do Modo Normal
│   └── classificar_v6_profundo.txt     lote aprofundado do Modo Profundo (tese, Top 3 e 3 abordagens)
├── src/
│   ├── load.py                         lê e limpa o CSV
│   ├── baseline.py                     regras simples e regras do especialista
│   ├── llm.py                          chama a LLM, valida e usa o cache
│   ├── evaluate.py                     calcula as métricas
│   ├── config.py                       único arquivo que lê o modelo e a chave
│   ├── cli.py                          linha de comando e pipeline dos modos
│   ├── historico.py                    grava e soma as análises da tela
│   ├── auditoria.py                    gera a Mini-Auditoria exportável de 1 página (HTML/PDF)
│   └── enriquecimento/                 Camada 1 offline, Raio-X HTML, PageSpeed, DNS/links e cache técnico
├── tests/                              158 testes
├── results/                            métricas e vereditos de cada execução
├── CHANGELOG.md                        histórico de versões (SemVer)
├── .env.example                        modelo do arquivo de chaves
├── requirements.txt                    versões das bibliotecas
├── SECURITY.md                         o que reportar e como proteger a chave
├── ACCESSIBILITY.md                    como o projeto trata a acessibilidade
├── CONTRIBUTING.md                     como contribuir
├── CREDITS.md                          quem fez o quê e as licenças
└── LICENSE                             MIT
```

</details>

## Fonte dos dados

- O formato do CSV é o do **Prospecta**, o painel em português do repositório [google-maps-claude-kit-sales](https://github.com/herbertcarnaubadesouza/google-maps-claude-kit-sales), sob licença MIT. O Vitra lê o arquivo que o Prospecta exporta. Nenhum código do Prospecta foi copiado.
- Os 30 leads deste repositório são **fictícios**. As empresas não existem. Os e-mails usam o domínio `.example`, e os telefones seguem um padrão inventado.
- A lista completa de créditos e licenças está em [CREDITS.md](CREDITS.md).

## Suporte

Achou um erro? [Abra uma issue](https://github.com/JoaoVittorLara/Vitra/issues/new) com o comando que rodou e a mensagem de erro completa.

- Contribuições: [CONTRIBUTING.md](CONTRIBUTING.md).
- Falhas de segurança: [SECURITY.md](SECURITY.md). Não abra issue pública para isso.
- Barreiras de acessibilidade: [ACCESSIBILITY.md](ACCESSIBILITY.md).

## Como este projeto foi feito

O código foi escrito com o Claude Code, fase por fase. O autor definiu o critério de qualificação, escreveu o gabarito, revisou o relatório de cada fase e tomou as decisões. A linha `Co-Authored-By` dos commits registra esse uso.

## Licença

Feito por [JoaoVittorLara](https://github.com/JoaoVittorLara). Licença [MIT](LICENSE). Componentes de terceiros: [CREDITS.md](CREDITS.md).
