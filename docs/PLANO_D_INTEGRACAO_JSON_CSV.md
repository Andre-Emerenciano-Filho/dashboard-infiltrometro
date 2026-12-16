# Plano D — Recepção de JSON e gravação em CSV

**proj_infiltro · 16/12/2026 · Plano de implementação e validação**

[Repositório do projeto](https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro) · Destino no repositório `docs/PLANO_D_INTEGRACAO_JSON_CSV.md`

## Objetivo e escopo

Demonstrar que cada medição válida enviada por uma ESP principal simulada chega à API Flask, é gravada uma única vez no ensaio correto e pode ser consultada e exportada sem perda de precisão. O fluxo deve funcionar na rede local, sem internet e sem depender de uma aba aberta.

Uma campanha usa uma ESP principal e N infiltrômetros. Cada instrumento tem seu próprio ensaio, relógio experimental e sequência. O operador abre a campanha no painel. A ESP consulta os ensaios ativos, envia uma medição por requisição e aguarda confirmação. A dashboard mostra as medições e disponibiliza CSV bruto e simplificado, geral e individual.

O trabalho inclui código, testes, documentação e evidências locais. A integração física, firmware, enlace LoRa, teste prolongado B06 e definição das grandezas com a equipe de hardware ficam fora desta execução. Usar apenas medições simuladas.

## Regras para execução contínua

- Executar D01 a D10 na ordem, sem aprovação intermediária. A ordem é preferencial para dependências. Em caso de bloqueio, continuar os itens independentes e retornar ao ponto pendente.
- Seguir `CLAUDE.md` e as skills pertinentes. Conferir primeiro o estado local, inclusive alterações ainda sem commit. Se um requisito já estiver atendido, validar e registrar a evidência sem reescrever o módulo.
- Resolver decisões internas reversíveis pela alternativa compatível de menor impacto. Diante de mudança incompatível, manter o contrato vigente, documentar a proposta e concluir as demais entregas. Não aplicar migrações destrutivas.
- Preservar trabalho local, históricos, contratos públicos, design aprovado e separação real/azul e simulado/verde. Não fazer commit, push, publicação, reset ou alterações em equipamentos.
- Usar Linux, ambiente virtual do projeto, dependências existentes e diretórios temporários isolados para dados e falhas simuladas. Não criar banco, API paralela ou dependência externa obrigatória.
- Corrigir comportamento compartilhado na origem e testar seus consumidores. Manter validação, distribuição, ciclo de ensaio, armazenamento, exportação e apresentação em seus módulos. Evitar duplicar regras em JavaScript.
- Executar testes por impacto em cada etapa. Reservar suíte completa para D10, salvo risco estrutural ou regressão incerta. Ao reproduzir um defeito, adicionar teste de regressão, corrigir e verificar.
- Manter um único registro em `docs/validation/plano-d/RELATORIO_PLANO_D.md`, atualizado por etapa. Registrar status, evidências, comandos, resultados, correções e pendências. Marcar concluído somente após cumprir o aceite. Usar “parcial” ou “bloqueado” quando faltar evidência.

## Quadro de execução

| Etapa | Entrega | Depende de | Estado |
|---|---|---|---|
| D01 | Diagnóstico e testes de referência | — | Concluída (16/12/2026) |
| D02 | Contrato HTTP/JSON | D01 | Concluída (16/12/2026) |
| D03 | Validação e roteamento | D02 | Concluída (16/12/2026) |
| D04 | Gravação e quatro exportações | D03 | Concluída (16/12/2026) |
| D05 | Confirmação, reenvio e recuperação | D03–D04 | Concluída (16/12/2026) |
| D06 | Atualização da dashboard | D04–D05 | Concluída (16/12/2026) |
| D07 | Simulador HTTP reproduzível | D02, D05 | Concluída (16/12/2026) |
| D08 | Integração e reconciliação | D06–D07 | Concluída (16/12/2026) |
| D09 | Guia de integração e documentação | D02–D08 | Concluída (16/12/2026) |
| D10 | Verificação e relatório final | D01–D09 | Concluída (16/12/2026) |

Evidências: [relatório do Plano D](validation/plano-d/RELATORIO_PLANO_D.md).

## D01 — Identificar o que já funciona

1. Registrar branch, HEAD, status, mudanças locais, ambiente e versões. Conferir o relatório pós-Plano C e verificar quais correções estão presentes na árvore de trabalho.
2. Ler os trechos relevantes de README, contratos de dados e integração, ADRs, testes e módulos. Rastrear uma medição desde a rota até o arquivo e os downloads.
3. Caracterizar a API com uma medição válida, um reenvio idêntico, um conflito e um JSON inválido. Conferir códigos, resposta e número de linhas persistidas.
4. Classificar cada requisito como atendido, falho ou ausente. Separar falhas anteriores de regressões introduzidas no Plano D.

**Aceite** — Matriz de requisitos e evidências iniciais registrada, com os componentes que precisam de alteração identificados.

## D02 — Consolidar o contrato de comunicação

Consultar `GET /api/gateways/<gateway_id>` na inicialização e na reconexão. Associar o ID do infiltrômetro ao ensaio ativo retornado pelo servidor. A origem é declarada na abertura do ensaio. O simulador deve declarar explicitamente `simulado`. Nunca usar uma campanha de equipamento para injetar dados de teste.

Enviar uma medição por `POST /api/medicoes`, com `Content-Type: application/json`. O exemplo é ilustrativo. Para testar, substituir o UUID pelo ID de um ensaio ativo criado no ambiente isolado.

```json
{
  "gateway_id": "ESP-01",
  "infiltrometro_id": "INF-03",
  "ensaio_id": "550e8400-e29b-41d4-a716-446655440000",
  "sequencia": 125,
  "tempo_ms": 125000,
  "pressao_ar_kpa": 101.325,
  "pressao_coluna_agua_kpa": 0.985
}
```

| Campo | Tipo esperado no emissor | Regra |
|---|---|---|
| gateway_id | texto | ESP responsável pela campanha |
| infiltrometro_id | texto | Instrumento de origem |
| ensaio_id | UUID em texto | ID devolvido pelo servidor |
| sequencia | inteiro | Inicia em 1 por ensaio e identifica a leitura |
| tempo_ms | inteiro | Tempo experimental decorrido, em ms |
| pressao_ar_kpa | número finito | Pressão do ar conforme o contrato atual |
| pressao_coluna_agua_kpa | número finito | Pressão da coluna de água conforme o contrato atual |

Documentar obrigatoriedade, limites, campos adicionais e exceções legadas conforme a API encontrada. Distinguir o perfil recomendado para novos emissores das permissões de clientes antigos. Unidades, referências físicas, origem do relógio e frequência permanecem pendentes de alinhamento B07.

**Aceite** — Um teste reproduz o exemplo com IDs válidos, verifica a resposta e comprova que a descoberta aponta ao ensaio correto.

## D03 — Validar e distribuir a medição

- Reutilizar os componentes de recepção, domínio e roteamento existentes. Validar sintaxe, objeto JSON, campos obrigatórios, limites, tipos e valores finitos. Testar ausências, nulos, booleanos em campos numéricos, números como texto, NaN e infinitos.
- Conferir a relação gateway, campanha, ensaio e infiltrômetro no servidor. Validar o estado ativo no momento da escrita, inclusive se houver encerramento concorrente.
- Identificar uma medição pela combinação de ensaio e sequência. Permitir a mesma sequência em ensaios distintos. Tratar reenvio idêntico e conflito conforme D05.
- Aceitar leituras fora de ordem durante o ensaio ativo conforme contrato. Indicar lacunas e removê-las quando a leitura atrasada chegar. Nunca fabricar amostras.
- Isolar a falha por medição e retornar erro JSON útil. Registrar contexto mínimo sem gravar o corpo completo em log.

**Aceite** — Entradas recusadas não gravam linhas nem alteram o ensaio errado. Uma leitura válida após erro continua sendo aceita. Ensaios diferentes permanecem independentes.

## D04 — Gravar e exportar CSV

Manter o CSV bruto individual como fonte persistente. Acrescentar o horário de recebimento do servidor em `recebido_em` e preservar `tempo_ms` do instrumento. Obter campanha, gateway e origem dos metadados existentes conforme o contrato de exportação.

| Download | Rota esperada |
|---|---|
| Individual simplificado | `GET /api/ensaios/<id>/csv` |
| Individual bruto | `GET /api/ensaios/<id>/csv?formato=bruto` |
| Geral simplificado | `GET /api/campanhas/<id>/csv` |
| Geral bruto | `GET /api/campanhas/<id>/csv?formato=bruto` |

- Verificar o cabeçalho e o conteúdo de cada resposta. Um HTTP 200 isolado não comprova o formato.
- Preservar a precisão numérica definida no contrato, campos vazios, codificação, delimitador e compatibilidade dos arquivos antigos. Não preencher o campo legado `nivel_mm` em novas coletas.
- Não calcular infiltração, converter unidades, calibrar, arredondar, interpolar, filtrar ou suavizar valores científicos. Conferir separadamente equivalência numérica JSON → CSV e preservação textual do bruto individual → consolidado.
- Gerar o geral sob demanda com um corte consistente dos individuais, sem dupla escrita. Respeitar ordenação documentada e distinguir ensaios repetidos do mesmo instrumento. Não tratar relógios locais como um relógio global.
- Se houver arquivo defeituoso, evitar consolidado silenciosamente incompleto. Preservar evidências e acesso aos individuais íntegros.

**Aceite** — Cada chave de leitura aparece uma vez no bruto geral e no individual correspondente, com os mesmos valores no mesmo corte. As duas projeções simplificadas conferem com os respectivos brutos.

## D05 — Confirmar, reenviar e recuperar

Conferir a matriz abaixo com o contrato vigente. Preservar o corpo das respostas compatíveis. Registrar divergências e corrigir falhas internas sem quebrar clientes existentes.

| HTTP ou evento | Resultado | Ação esperada do emissor |
|---|---|---|
| 201 | Gravação confirmada | Remover da fila |
| 200 | Duplicata idêntica reconhecida | Remover da fila |
| 400, 413, 415 | Dados inválidos, corpo excessivo ou tipo incompatível | Isolar e diagnosticar a mensagem |
| 404, 409 | Ensaio ausente, encerrado, vínculo incorreto ou conflito | Consultar o estado, preservar a leitura e investigar |
| 500, 503 ou ausência de resposta | Gravação sem confirmação | Manter pendente e reenviar a mesma mensagem com espera crescente |

- Só confirmar sucesso após a persistência prevista no armazenamento. Em resposta perdida após gravação, o reenvio deve reconhecer a duplicata sem nova linha.
- Preservar sequência, valores e ensaio no reenvio. Nunca redirecionar leituras antigas ao novo ensaio. Testar duas requisições idênticas simultâneas.
- Testar falha de escrita, linha final incompleta, reinício do Flask e concorrência entre encerramento e gravação em arquivos temporários. Conferir recuperação, histórico e logs.
- No simulador, limitar tentativas por cenário e contabilizar pendências ao término. Documentar que uma fila apenas em RAM não sobrevive à falta de energia na ESP.

**Aceite** — Nenhuma confirmação falsa, sobrescrita de conflito, mistura entre campanhas ou duplicação após reenvio. Falhas permanentes ficam rastreáveis.

## D06 — Verificar a dashboard

- Conferir no navegador os estados de comunicação, últimas leituras, contagens, gráficos e tabelas das visões geral e individual. Preservar atualização incremental e descarte de respostas atrasadas ao mudar de contexto.
- Fechar o navegador durante a coleta, continuar enviando por HTTP e reabrir a campanha. Conferir o histórico e os downloads após o encerramento.
- Validar a separação entre origem simulada e equipamento. Não usar leituras antigas como prova de presença física. Conferir funcionamento sem recursos externos e preservar a aparência aprovada.

**Aceite** — A coleta continua com o navegador fechado. Ao retornar, os dados exibidos e baixados pertencem à campanha e ao equipamento selecionados.

## D07 — Exercitar o mesmo caminho HTTP da ESP

Adaptar o simulador existente para usar o transporte HTTP contra um servidor Flask local isolado, com uma ESP e N instrumentos. Reservar o cliente interno para testes de unidade e componentes. Não gravar diretamente nos CSVs pelo simulador.

Permitir configurar gateway, instrumentos, frequência, quantidade por instrumento, semente e cenários de duplicação, atraso, desordem, dados inválidos, queda e reconexão. Reaproveitar opções equivalentes existentes. Manter um registro temporário independente das leituras geradas e das tentativas para reconciliação.

**Aceite** — Documentar um comando reproduzível de execução normal e outro com falhas. A mesma semente reproduz os valores e falhas planejadas, mesmo que horários de recebimento e UUIDs mudem.

## D08 — Executar testes integrados e medir

Matriz curta sugerida para padronizar a execução. Não representa a frequência real dos sensores nem substitui B06.

| Instrumentos | Leituras válidas por instrumento | Total único esperado em execução normal |
|---:|---:|---:|
| 1 | 30 | 30 |
| 5 | 30 | 150 |
| 10 | 30 | 300 |
| 20 | 30 | 600 |

1. Executar cada cenário com envio intercalado. Registrar frequência configurada, duração e concorrência. Incluir envio concorrente com 20 instrumentos.
2. Em rodadas separadas, testar os erros da D03 e D05, perda de resposta após gravação, reinício e troca de campanha. Simular falhas apenas no ambiente isolado.
3. Contar leituras únicas geradas, tentativas HTTP, respostas por código, tentativas sem resposta, recusas previstas e pendências. Não somar reenvios ao total de leituras únicas.
4. Comparar o conjunto de chaves e os valores gerados com o disco e os quatro downloads. Separar cenários de recusa intencional. Investigar qualquer diferença, inclusive linhas extras.
5. Medir latência de confirmação em ms, mediana e percentil 95, taxa efetiva de gravações únicas por segundo e pico de memória do servidor. Informar método, amostra e limitações. Se não for possível medir, registrar a lacuna.

**Aceite** — Nos cenários normais, todos os valores válidos foram persistidos uma única vez e não há pendências. Nos cenários de falha, toda divergência está identificada e o comportamento esperado foi conferido. Não declarar capacidade máxima com base nas rodadas curtas.

## D09 — Entregar o guia à equipe de hardware

Criar `docs/integracao/GUIA_INTEGRACAO_ESP32.md` em português. Incluir rede criada pela ESP, descoberta do IP e porta do notebook, abertura da campanha, consulta dos IDs ativos, envio JSON, respostas, reenvio, fila, reinício e encerramento. Explicar as diferenças entre os enlaces LoRa e Wi-Fi e separar decisões vigentes de hipóteses físicas.

Incluir exemplos de curl executáveis no ambiente simulado, com IDs obtidos dinamicamente, casos de sucesso, duplicata e conflito, mapeamento JSON → CSV, dicionário de dados e instruções para conferir o resultado. Verificar os exemplos em uma instalação local de teste.

Atualizar README, `docs/data_contract.md`, `docs/integracao/integration_contract.md` e CHANGELOG nas seções afetadas. Revisar ADRs e UML quando o comportamento ou arquitetura mudar, mantendo fontes, SVG e PNG sincronizados. Registrar limitações de forma adequada à futura documentação científica.

**Aceite** — Um desenvolvedor consegue reproduzir o ciclo de integração pelo guia, sem consultar o código interno e sem acesso ao hardware.

## D10 — Validar e fechar

- Rodar a suíte completa no ambiente do projeto, incluindo testes de navegador, e Ruff. Conferir que a execução offline mantém comunicação local e não exige serviços externos. Revisar diferenças e arquivos novos.
- Corrigir regressões sob o escopo, repetir verificações afetadas e garantir que o resultado final corresponda à versão entregue. Não desativar testes para obter aprovação.
- Finalizar `docs/validation/plano-d/RELATORIO_PLANO_D.md` com ambiente, data, commit-base, mudanças locais, reaproveitamento, falhas e causas, comandos, resultados, medições, evidências da reconciliação, testes pulados, riscos e próximos passos.
- Distinguir validação simulada, prontidão para bancada e prontidão para campo. Registrar separadamente B06, B07 e F01. Não atribuir validação experimental aos dados simulados.

**Critério de conclusão** — D01 a D10 com evidência de aceite, suíte e Ruff aprovados, guia verificado e integridade demonstrada. Se algum critério ficar pendente, registrar resultado parcial com motivo e impacto. Entregar o restante na mesma execução.
