# Relatório de testes

Executado em 30/11/2026 em Linux, Python 3.12, Node.js 24 e Chromium.

| Verificação | Resultado |
| --- | --- |
| 17 casos pytest | 17 aprovados, zero falhas na execução final |
| 1 fluxo Playwright | Aprovado. Primeiro acesso, importação, busca, ficha, favoritos, revisão, mapa e largura móvel |
| Ruff e pip check | Aprovados |
| TypeScript e build Vite | Aprovados |
| npm audit e pip-audit | Zero vulnerabilidades conhecidas apontadas nas versões finais verificadas |
| Instalação no Windows 11 do operador | Pendente |
| Portal imobiliário externo autorizado | Pendente. Nenhum conector ou permissão verificável disponível para validação |

O Pytest cobre autenticação, transações, deduplicação por URL e candidatos entre URLs, filtros, evolução de preços, revisão manual, exportações, cópia/restauração, regras, jobs locais, HTML estruturado e avaliação supervisionada. O teste usa apenas dados controlados. O pipeline GitHub inclui Linux e Windows para testes de Python e o build frontend.

A primeira execução apontou um erro de referência SQL no filtro de redução, corrigido e retestado. O primeiro teste no Chromium bloqueou em um seletor de teste da ficha, corrigido na execução final. As primeiras auditorias encontraram dependências vulneráveis e passaram após a atualização de Vite e FastAPI.

Capturas da base vazia [desktop](docs/painel-desktop.png) e [móvel](docs/painel-mobile.png).
