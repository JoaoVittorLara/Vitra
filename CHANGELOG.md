# Registro de mudanças

Todas as mudanças relevantes do Vitra são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

- Nova tela **Dicas** no menu lateral (entre **Analisados** e **Configuração**) com orientações práticas de uso e preenchimento de planilhas.
- Botão **Cancelar Classificação** na tela **Nova análise** para remover um arquivo selecionado ou interromper uma classificação em andamento preservando o cache.
- Diagnóstico comercial estruturado na análise com IA: tipo de oferta (site novo ou melhoria), pontos de atenção, canal sugerido, gancho de abordagem com botão **Copiar abordagem** e alerta quando a IA e as regras divergem na prioridade.
- Aviso inicial de requisitos (chave de API própria para IA e entrada estrita em CSV do Prospecta) e orientação de chave própria na interface.
- Modo híbrido (regras descartam rápido e IA aprofunda só os bons leads) e suporte opcional a outros provedores (ChatGPT, DeepSeek e Claude) planejados para a `1.1.0`.
- Publicação da versão estável `1.0.0`.
- Demo online com dados de exemplo.
- Suporte a Docker.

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
