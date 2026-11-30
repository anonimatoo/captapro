# Arquitetura

FastAPI serve uma SPA React e a API na mesma origem em 127.0.0.1. SQLite em WAL guarda anúncios, histórico, execuções e revisões. A importação é transacional. A identidade do anúncio é a URL canônica, sem fragmentos. CSV com autorização do operador é o primeiro adaptador. A busca, os indicadores, as reduções e os relatórios derivam do banco real.

Referências de implementação: [FastAPI](https://fastapi.tiangolo.com/), [SQLite WAL](https://sqlite.org/wal.html), [Vite](https://vite.dev/guide/), [Python sqlite3](https://docs.python.org/3/library/sqlite3.html).

O adaptador HTML processa JSON-LD em arquivos enviados. Agendamentos locais usam SQLite para guardar prazos, estados, hash do arquivo e eventos. Um trabalhador do serviço verifica os jobs pendentes. A interface acompanha o registro por polling. A avaliação supervisionada reúne revisões manuais, remove descrições idênticas e usa partições estratificadas independentes para treino, seleção e teste. O banco mantém o relatório do experimento. A visualização geográfica usa malhas estaduais locais do IBGE.

A lista de possíveis duplicados combina UF, cidade, bairro, título, finalidade, tipo e preço entre URLs diferentes. O sinal é consultivo e preserva os registros de origem.
