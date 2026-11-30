# Auditoria de fontes

| Fonte | Estado | Método e evidência |
| --- | --- | --- |
| Arquivos CSV fornecidos pelo operador | OPERACIONAL_PARCIAL | Importação manual e monitoramento local validados com amostras controladas. Operador registra autorização para coleta, armazenamento e eventual uso comercial. |
| Páginas HTML fornecidas pelo operador | OPERACIONAL_PARCIAL | Adaptador local de RealEstateListing em JSON-LD validado com página controlada. Campos obrigatórios incluem URL, nome, localidade, UF, tipo de imóvel e oferta em BRL. |
| IBGE Localidades e Malhas | OPERACIONAL | As APIs oficiais responderam e os artefatos locais contêm 27 UFs, 5.571 municípios e 27 malhas estaduais simplificadas. Fonte exclusiva de referência geográfica. [Localidades](https://servicodados.ibge.gov.br/api/docs/localidades?versao=1) · [Malhas](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3) |
| OLX, Viva Real, ZAP Imóveis, Imovelweb, Chaves na Mão, QuintoAndar, Mercado Livre | PENDENTE_DE_AUDITORIA | Conectores externos desativados. A autorização para coleta automatizada, armazenamento e reutilização comercial permanece por confirmar. Campos, limites, autenticação e disponibilidade de integração ficam pendentes por fonte. |
| Classificados regionais, portais independentes, feeds e cadastros voluntários | PENDENTE_DE_AUDITORIA | Aguardam identificação e comprovação das permissões. Podem usar o fluxo local quando houver arquivo autorizado compatível. |

Dados geográficos obtidos da [lista oficial de municípios](https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado) e da [malha simplificada por UF](https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF). Quantidade de páginas imobiliárias externas acessadas e de imóveis reais persistidos em validação: zero.
