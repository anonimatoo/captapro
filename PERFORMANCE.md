# Desempenho

Em 30/11/2026, a importação transacional de 5.000 registros sintéticos em um SQLite temporário levou 0,159 s. A consulta com busca normalizada, UF, contagem e primeira página de 20 itens levou 0,034 s. Medição única em Linux, três CPUs visíveis ao processo. O ensaio não representa desempenho no computador do operador nem garante latência em bases maiores.

A ingestão aceita arquivos de até 2 MB. O agendador executa um job por ciclo. A avaliação do classificador limita a amostra a 4.000 registros, usa até 12.000 termos e restringe bibliotecas numéricas a uma thread durante o ajuste. A consulta de listagens é paginada. A exportação atual materializa o resultado em memória. Limites de retenção e ensaios de carga e longa duração permanecem pendentes.
