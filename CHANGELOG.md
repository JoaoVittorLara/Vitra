# Registro de mudanças

Todas as mudanças relevantes do Vitra são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [1.0.0] - 2026-12-26

Lançamento estável com o Modo Profundo ativo, inspeção de DNS, 3 variações de abordagem, Mini-Auditoria exportável e cronômetro de análise.

### Adicionado
- **Modo Profundo ativo (Top 60 · Dossiê):** herda toda a análise das camadas anteriores, aplica triagem automática dos Top 60 leads quando o arquivo tem mais de 60 empresas e executa o diagnóstico comercial aprofundado em lotes otimizados de 3 leads.
- **Inspeção de DNS (NS e MX)** para identificar provedor de hospedagem/DNS e presença de e-mail corporativo, além de verificação de saúde de links internos (páginas 404) e detecção de blog WordPress desatualizado.
- **Tese de venda, Top 3 melhorias prioritárias e 3 variações de abordagem (A/B):** abas **Curta**, **Consultiva** e **Áudio 30s** no painel de detalhe, integradas aos botões **Copiar**, **Abrir WhatsApp** e à exportação em CSV.
- **Mini-Auditoria exportável de 1 página (HTML/PDF):** relatório consultivo pronto para salvar em PDF pelo navegador, com nota no Google Maps, benchmarking local, métricas e prévia mobile do PageSpeed Insights, Raio-X técnico e Top 3 melhorias (completo no Modo Profundo e parcial no Modo Normal).
- **Cronômetro ao vivo e tempo total da análise:** contador em tempo real durante a classificação (pausável) e cartão **Tempo total** com média por lead no Ranking, no resumo de conclusão e nos detalhes da análise.

### Alterado
- Painel **Avançado** transformado em card expansível unificado com animação suave a 60 fps e controles para ativar ou desativar a inspeção de DNS e a checagem de links internos/WordPress.
- Estimativas na Etapa 2 reescritas em linguagem direta: **Uso da API** (chamadas à IA, tokens e percentual do limite diário) e **Tempo estimado** realista e independente para cada modo (com tempo médio por lead e indicação `15 min+` em listas longas).
- Dashboard e lista **Analisados** atualizados com indicador, filtro e contagem dedicados para análises do Modo Profundo.

### Corrigido
- Rolagem da tela que ficava presa ao alternar seletores no painel **Avançado**, evitando corte da barra superior e faixa escura no rodapé.
- Contagem de leads enviados à IA no cartão de indicadores do Ranking, descontando os leads economizados pelo pré-filtro e pela triagem.

## [0.9.9] - 2026-12-25

Enriquecimento técnico em camadas (offline e web), integração com PageSpeed Insights e motor de economia de tokens.

### Adicionado
- **Camada 1 offline em todos os modos:** benchmarking automático por bairro/cidade e categoria (com comparação da nota do lead à média local), detector de redes/franquias por domínio, telefone ou marca repetida na lista, validação de celular brasileiro e sinalização de e-mail gratuito em empresas com site próprio (sem expor contatos).
- **Raio-X HTML leve no modo Normal:** inspeção em 1 requisição com proteção anti-SSRF para detectar CMS/plataforma, Meta Pixel, GTM, Google Ads, GA4, chatbots, SEO local no título/H1, copyright desatualizado, SSL, aviso de LGPD, prova social e nível de conversão.
- **Integração com Google PageSpeed Insights no modo Normal:** seleção de dispositivo (Celular ou Computador), categorias (Desempenho, SEO, Acessibilidade e Boas práticas), campo opcional de chave e cache técnico local com validade de 10 dias.
- **Seletor de Persona do vendedor** em **Nova análise** (*Sites e Landing Pages*, *Automação de WhatsApp*, *Tráfego Pago e SEO Local* e *Sistemas e Agendamento*) para direcionar o diagnóstico e a abordagem sugerida.
- **Motor de economia de tokens:** pré-filtro automático pelas 5 regras (ligado por padrão), opção para pular leads com site já maduro (short-circuit de lead saturado, ligado por padrão), ficha compacta sem dados de contato, classificação em lotes no prompt `v5`, espera progressiva (backoff) contra erro 429 e estimador de cota com limite de 300 leads no modo Normal.
- **Painel Raio-X Técnico & PageSpeed** e selos de benchmarking, rede/franquia e economia de tokens no detalhe do lead, além do contador de leads economizados ao vivo durante a classificação.

### Alterado
- Painel **Avançado** na Etapa 2 de **Nova análise** atualizado com os controles ativos de pré-filtro, short-circuit de leads saturados, Raio-X HTML e PageSpeed Insights (removendo a sinalização *Em breve* do PageSpeed).
- Modo **Normal** passa a usar o prompt `v5` em lotes como padrão na interface, mantendo `v4`, `v3` e `v2` selecionáveis no painel **Avançado**.

## [0.9.8] - 2026-12-22

Redesign completo da interface, assistente guiado em etapas, sistema de modos e painel de prospecção.

### Adicionado
- Sistema de modos de análise (**Rápido** offline/grátis para 1.000+ leads, **Normal** com IA e **Profundo** sinalizado como *Em breve*).
- Assistente guiado de 4 etapas em **Nova análise** (**Enviar CSV**, **Modo e chave** com painel **Avançado** para versão do prompt, temperatura e cache, **Classificando** ao vivo com **Pausar/Retomar**, **Últimos classificados** e **Resultado parcial**, e **Análise concluída** com prévia do Top 3).
- Inspeção prévia do CSV na Etapa 2 exibindo avisos de linhas sem nome ou duplicadas e resumo de campos enviados à IA.
- Tela dedicada de ranking em **Analisados** com 4 cartões de indicadores clicáveis, busca por empresa ou bairro, chips rápidos, ordenação por avaliações e painel lateral de prospecção (**Abrir WhatsApp**, **Copiar**, **Marcar como contatado**, **Descartar**, **Regenerar** abordagem com IA e **Reanalisar no modo Normal**).
- Busca por arquivo, filtros por modo e banner **Comparar** (para ver quais leads mudaram de prioridade quando o mesmo arquivo foi analisado mais de uma vez) no **Dashboard** e em **Analisados**.
- Atalhos de teclado adicionais no ranking: `W` para abrir o WhatsApp e `C` para copiar a abordagem sugerida.

### Alterado
- Nova navegação superior compacta (60 px) com a logo oficial do Vitra, substituindo o menu lateral vertical e liberando mais espaço útil para as tabelas e painéis.
- Visual renovado em todas as telas com cartões arredondados, barras de progresso e indicadores semânticos de status comercial.

## [0.9.5] - 2026-12-19

Melhorias de experiência, filtros, diagnóstico da IA e fluidez da interface.

### Adicionado
- Diagnóstico comercial estruturado na análise com IA: tipo de oferta (site novo ou melhoria), pontos de atenção, canal sugerido, gancho de abordagem com botão **Copiar abordagem** e alerta quando a IA e as regras divergem na prioridade.
- Aviso inicial de requisitos (chave de API própria para IA e entrada estrita em CSV do Prospecta) e orientação de chave própria na interface.
- Nova tela **Dicas** no menu lateral (entre **Analisados** e **Configuração**) com orientações práticas de uso e preenchimento de planilhas.
- Botão **Cancelar Classificação** na tela **Nova análise** para remover um arquivo selecionado ou interromper uma classificação em andamento preservando o cache.
- Novo painel de filtros combináveis na tela **Nova análise** (menu suspenso **Filtrar** com contador de filtros ativos, agrupando prioridades e divergências, site, nota, status do lead e canais de contato, além de ações para limpar e aplicar).
- Painel de detalhes retrátil na tela **Nova análise** com seções expansíveis (Motivo, Pontos de atenção, Abordagem sugerida, LLM e regras e Dados enviados à LLM) e botão **X** no canto superior esquerdo para recolher e reabrir o painel clicando na empresa.
- Botão **X** no aviso de uso auxiliar da IA para economizar espaço durante a sessão.
- Filtro de datas com calendário em intervalo na tela **Analisados** (seleção de 1 dia, intervalo livre, mês inteiro, ano inteiro e atalhos rápidos como Hoje, Últimos 7 dias, Últimos 30 dias, Este mês, Mês passado e Este ano).
- Ícone oficial do Vitra na aba do navegador.

### Alterado
- Padronização de altura e bordas das badges e reforço do alinhamento numérico à direita e textual à esquerda nas tabelas.
- Otimização de desempenho e fluidez a 60 fps em listas grandes (tabela virtualizada, animações sem desfoque pesado e redimensionamento suave das colunas).

## [0.9.0] - 2026-12-04

Primeira versão funcional completa do Vitra.

### Adicionado
- Classificação automática de leads a partir do CSV exportado pelo Prospecta, nos modos **IA (Groq)** e **Regras** (offline e sem limite).
- Remoção automática de dados de contato (telefone, WhatsApp, e-mail, links e endereço) antes da análise.
- Cache local das respostas da IA para evitar chamadas repetidas.
- Avaliação automática contra gabarito manual (acurácia, precisão, recall e matriz de confusão).
- Interface web local com menu lateral e quatro telas: **Dashboard**, **Nova análise**, **Analisados** (histórico local) e **Configuração**.
- Colunas redimensionáveis na tela **Nova análise** (arraste nas divisórias, duplo clique para restaurar, atalhos de teclado e memória automática) com adaptação do conteúdo interno e barras de rolagem no tema escuro do Vitra.
- Abertura simplificada com dois cliques no Windows (`iniciar.bat`) e linha de comando com suporte a `--version`.
- Avisos de limites da chave gratuita com estimativa de tempo, aviso de ferramenta auxiliar (análises por IA podem cometer erros) e identificação explícita das 30 empresas fictícias de teste.

### Corrigido
- Reconhecimento de links `whatsapp.com` no campo de site como canal de mensagem, e não como site próprio.
- Concordância de texto para leads com apenas 1 canal de contato.
- Abertura automática em outra porta livre (ou reaproveitamento da janela já aberta) quando a porta padrão estiver em uso.
- Atualização automática dos arquivos da tela no navegador para evitar falhas por cache antigo.
