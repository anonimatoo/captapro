# CS CAPTA INTELLIGENCE PRO

Central privada de inteligência imobiliária local. O painel usa dados do próprio SQLite e inicia vazio. A interface usa a referência visual do projeto, com imagem costeira ilustrativa.

## Instalação no Windows 11

Pré-requisitos: Git, Python 3.12 de 64 bits e Node.js 22.12 ou posterior.

```powershell
git clone --branch codex/cs-capta-intelligence-pro https://github.com/anonimatoo/captapro.git
cd captapro
powershell -NoProfile -ExecutionPolicy Bypass -File .\INSTALL.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\START.ps1
```

Abra [127.0.0.1:8765](http://127.0.0.1:8765) e crie a senha administrativa. Mantenha a janela do servidor aberta. Para encerrar em outra janela, execute `powershell -NoProfile -ExecutionPolicy Bypass -File .\STOP.ps1`.

## Uso

- **Captação.** Importe CSV UTF-8 ou uma página HTML salva e autorizada com objetos JSON-LD `RealEstateListing`, oferta em BRL e endereço estruturado. Registre a fonte e a referência da autorização. O aplicativo analisa o arquivo local e não visita as URLs.
- **CSV.** Cabeçalho `url;titulo;uf;cidade;bairro;tipo;finalidade;preco;descricao`. Use uma URL HTTP(S) como identificador, a UF em duas letras e o preço em reais sem símbolo. Decimais podem usar ponto ou vírgula quando o delimitador é ponto e vírgula. Uma URL repetida atualiza o anúncio e registra mudanças de preço.
- **Agendamentos.** Coloque o CSV em `data/inbox`, cadastre seu nome e configure o intervalo. O serviço reprocessa arquivos alterados, registra os eventos e permite pausar, retomar ou cancelar. O painel de eventos é atualizado a cada cinco segundos.
- **Anúncios.** Pesquise por título, cidade ou bairro. Abra uma ficha para revisar a classificação, ver histórico de preço e marcar favoritos ou etapas da carteira. A verificação de proprietário exige referências distintas de identidade e titularidade. A pontuação de regras é um indicador interno.
- **Mapa.** Selecione uma UF no mapa para filtrar a base. Malhas estaduais e lista nacional de municípios são distribuídas com o app, com origem documentada no relatório de fontes.
- **Treinamento.** Depois de revisar amostras suficientes, rode uma avaliação local com TF-IDF e regressão logística. O resultado guarda as métricas, e a classificação de produção permanece baseada em regras e revisão. A amostra precisa ser representativa para interpretar a qualidade.
- **Relatórios.** Aplique os filtros e baixe CSV, Excel, PDF ou JSON.
- **Dados.** `BACKUP.ps1` cria a cópia SQLite e o manifesto. Após encerrar o servidor, restaure com `powershell -NoProfile -ExecutionPolicy Bypass -File .\RESTORE.ps1 -File <arquivo>`. Preserve os dois arquivos juntos. `UPDATE.ps1` gera backup e atualiza a partir do Git.

## Desenvolvimento

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
(cd web && npm ci && npm run build)
.venv/bin/python -m pytest -q
.venv/bin/python -m app.run
```

Com o servidor desligado, rode o teste de navegador com `npx playwright install chromium` e `CAPTA_TEST_PYTHON="$(cd .. && pwd)/.venv/bin/python" npm run test:e2e` em `web`. Use um caminho absoluto para o executável de Python porque o teste inicia o servidor na raiz do repositório.

## Estado da entrega

A operação externa depende de autorizações e conectores específicos. Esta versão cobre ingestão local, arquivos monitorados e avaliação supervisionada. O mapa mostra distribuição por UF. Consulte os limites e os resultados em [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [SOURCE_AUDIT.md](SOURCE_AUDIT.md), [SECURITY.md](SECURITY.md), [DATA_PROTECTION.md](DATA_PROTECTION.md) e [TEST_REPORT.md](TEST_REPORT.md).
