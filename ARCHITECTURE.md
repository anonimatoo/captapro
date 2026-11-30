# Arquitetura

FastAPI serve uma SPA React e a API na mesma origem em 127.0.0.1. SQLite em WAL guarda anúncios, histórico, execuções e revisões. A importação é transacional. A identidade do anúncio é a URL canônica, sem fragmentos. CSV com autorização do operador é o primeiro adaptador. A busca, os indicadores, as reduções e os relatórios derivam do banco real.

Referências de implementação: [FastAPI](https://fastapi.tiangolo.com/), [SQLite WAL](https://sqlite.org/wal.html), [Vite](https://vite.dev/guide/), [Python sqlite3](https://docs.python.org/3/library/sqlite3.html).
