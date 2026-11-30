# Implementação incremental

1. Base local e migrações, autenticação, importação transacional, classificação de regras e histórico.
2. Painel, filtros, revisão, exportações e scripts operacionais.
3. Coleta externa, descoberta e agendamento dependem de auditoria e de fontes identificadas. O treinamento supervisionado exige uma amostra rotulada suficiente.

## Estado

A primeira entrega implementa login, importações CSV e HTML, agendamentos CSV, mapa por UF, seletor nacional, histórico de preços, revisão de propriedade, carteira por etapas, relatórios, backup e avaliação supervisionada local. A avaliação não promove automaticamente o modelo experimental para produção.

Faltam descoberta web, conectores externos autorizados, geocodificação por imóvel, classificação calibrada, detecção avançada de duplicidade entre URLs diferentes por endereço ou mídia, detecção de anúncios removidos, acompanhamento SSE/WebSocket, CRM de corretores compradores, notificações e relatórios operacionais avançados. A identidade técnica para deduplicação nesta versão é a URL canônica da fonte. Resultados de amostras controladas demonstram o fluxo local, sem medir precisão comercial em produção.
