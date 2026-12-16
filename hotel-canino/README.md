# Titio Cachorrão — Hotel canino

Aplicação React + Python. Cadastro de cães e tutores, reservas, check-in/check-out, diária configurável (inicialmente R$ 110/noite), relatórios e identificação simulada por coleira.

Site: https://titio-cachorrao.onrender.com/

## Executar localmente

Requer Python 3.10 ou superior.

```powershell
python -m pip install -r requirements.txt
python backend/server.py
```

Abra http://localhost:4180. Sem DATABASE_URL, o sistema usa SQLite em backend/hotel.db. Com DATABASE_URL, usa PostgreSQL. O React está incluído nos arquivos locais.

## Banco persistente na nuvem

A versão publicada usa PostgreSQL da Neon. A conexão fica na variável DATABASE_URL, configurada em Render > titio-cachorrao > Environment. Usuário e senha não devem ser colocados no código, em commits ou no chat.

O backend lê essa variável em backend/server.py. Na Neon, consulte os detalhes em projeto titio-cachorrao > Postgres > Connect. Use uma conexão com SSL. Se a conexão PostgreSQL falhar, o aplicativo não muda silenciosamente para SQLite.

No Render, configure:

- Root Directory: hotel-canino
- Build Command: pip install -r requirements.txt
- Start Command: python backend/server.py
- HOST: 0.0.0.0
- DATABASE_URL: conexão PostgreSQL da Neon (valor secreto).

PORT é fornecida pelo Render. O armazenamento PostgreSQL fica separado do servidor: reiniciar o Render não remove os registros. Mantenha backups; persistência não substitui backup.

## Operação

Cadastre o cão e o tutor, reserve entrada/saída e registre check-in e check-out. Reservas conflitantes do mesmo cão são recusadas. A simulação de coleira identifica o cadastro; não realiza check-out automaticamente.

Relatórios e diárias mostra noites reservadas × diária da estadia. Mudanças de diária valem para novas reservas; cada estadia conserva seu preço. Pagamentos e descontos ainda não são registrados.

## Limites

Ainda não há login ou controle de acesso. Use dados fictícios na demonstração pública. A identificação física por hardware ainda não foi implementada. A versão local SQLite é independente dos cadastros da Neon.

Documentos adicionais: docs/AUTOMACAO.md e docs/PUBLICAR.md.

## Atualização de preços por cão e horários

Novos cadastros começam com R$ 70 por dia e R$ 70 por noite. Edite o cão para registrar valores negociados independentes. Nova estadia usa esses valores; na entrada ou na edição, pode aplicar preços de evento e informar o motivo. Cada estadia conserva seus preços.

Entrada e saída agora aceitam data e hora e podem ser editadas depois, inclusive em estadias encerradas. Os horários são informados no horário local do hotel. Quantidades de dias e noites são conferidas e preenchidas pelo operador: não existe horário de corte ou arredondamento automático para períodos parciais. Alterar datas não muda automaticamente as quantidades cobradas. Total = dias × valor do dia + noites × valor da noite.

Estadias anteriores mantêm o cálculo histórico por noite até serem editadas. Campos novos são adicionados por migração sem apagar registros. Check-in/check-out mantêm o registro da ação do operador separado das datas editáveis da estadia.

## Operação sem check-in/check-out

A estadia usa exclusivamente as datas e horas selecionadas. A situação é calculada pelo período em horário de Brasília: futuro, em andamento ou encerrado. Não há botão nem rota de check-in/check-out. As datas podem ser corrigidas pela edição da estadia. Preços vazios assumem R$ 70 por dia e R$ 70 por noite; valores negociados preenchidos são mantidos. As quantidades cobradas continuam sendo conferidas pelo operador.

## Financeiro e exportação Excel

Em Relatórios e financeiro, use Dar baixa / registrar pagamento na estadia. O valor inicial quita o saldo; reduza-o para receber parcialmente. Informe data e forma de pagamento. A tela mostra totais por cliente/cão, valor pago, saldo a receber e histórico de recebimentos. O total do hotel considera todas as estadias, inclusive futuras, e não representa caixa disponível.

Os recebimentos são lançamentos manuais: o sistema não cobra cartão, não transfere dinheiro nem confirma Pix automaticamente. O envio repetido do mesmo formulário não duplica o lançamento. Valores acima do saldo são bloqueados, assim como redução do total da estadia abaixo do valor já recebido. Não há estorno/exclusão de pagamentos nesta versão.

Exportar para Excel (.xlsx) gera três abas: Clientes e cães, Estadias e Recebimentos, com valores numéricos em reais e filtro por cão. O arquivo é uma fotografia dos dados no momento da exportação.

## ADMIN — armazenamento

No menu ADMIN, Extrair relatório de armazenamento consulta o banco a cada clique. PostgreSQL: tamanho do banco atual por pg_database_size, tamanho das tabelas/índices e estimativa de linhas por pg_stat_user_tables. Saldo calculado contra NEON_STORAGE_LIMIT_BYTES (padrão 1.000.000.000 bytes = 1 GB). Essa cota é configurada, não consultada na API de faturamento da Neon. O consumo oficial pode incluir outros bancos, branches e histórico. A soma das tabelas não inclui todos os catálogos internos.

Em SQLite local, mede arquivo e WAL; cota de nuvem não se aplica. A área ADMIN ainda não possui autenticação ou permissões exclusivas, assim como as outras telas desta demonstração.


## Atualização: cálculo automático e exclusão de cadastro

- Em ADMIN, configure o início do dia (padrão 06:00) e da noite (18:00). O início do dia deve ser anterior ao da noite.
- Cada faixa utilizada, mesmo parcialmente, conta uma unidade. Os intervalos incluem a entrada e excluem a saída: 06h–18h = 1 dia; 18h–06h = 1 noite; 10h–10h do dia seguinte = 2 dias e 1 noite.
- As quantidades são calculadas no formulário e novamente no servidor. Não são mais editadas manualmente.
- Na inicialização da versão atual e ao salvar os horários, todas as estadias são recalculadas. Datas antigas sem hora são interpretadas como 00:00. Preços próprios da estadia são preservados; quando ausentes em registros antigos, são usados os preços do cadastro do cão (padrão R$70 por período).
- Pagamentos nunca são apagados pelo recálculo. O saldo não fica negativo; valores pagos acima do novo total aparecem como “Pago a maior” no relatório e na planilha por cliente/cão. Esse valor não é automaticamente transferido para outra estadia.
- “Excluir cão” pede confirmação. Havendo estadias, a confirmação informa os períodos e exclui o cadastro e essas estadias em uma única transação. Se houver pagamentos registrados, a exclusão é bloqueada para preservar o histórico financeiro. Uma nova estadia inserida durante a confirmação exige atualizar e confirmar novamente.


## Backup manual no GitHub

Na área ADMIN, “Executar backup no GitHub” gera uma cópia lógica JSON compactada (`.json.gz`) de todas as tabelas da aplicação: cães, estadias, pagamentos, eventos e configurações. Não inclui senhas, tokens, DATABASE_URL, usuários ou configurações internas do PostgreSQL. A leitura é consistente em uma transação; o envio só começa depois de verificar que o repositório é privado. O sistema confere o identificador do arquivo gravado antes de informar sucesso. Cada execução cria um arquivo novo em `backups/`, sem substituir anteriores.

Configure estas variáveis no Render, em Environment:

- `BACKUP_GITHUB_REPOSITORY=rlucca2014/titio-cachorrao-backups` (crie como privado).
- `BACKUP_GITHUB_TOKEN`: novo token fine-grained limitado ao repositório de backups, com Contents: Read and write e Metadata: Read-only. Nunca coloque o token no código, GitHub ou conversa.
- `BACKUP_ADMIN_KEY`: senha forte e exclusiva para autorizar o backup no sistema. Digite essa senha na tela ADMIN a cada execução; ela não é guardada no navegador.

Sem a configuração, o botão mostra a pendência e permanece desativado. O backup pode ser manual ou semanal, conforme a seção de agendamento abaixo. Não há remoção automática de cópias antigas. O limite por arquivo é 20 MB compactados. A cota e o crescimento do GitHub devem ser acompanhados. Gzip compacta, mas não criptografa: mantenha o repositório privado e restrito. As últimas 20 execuções ficam no histórico do ADMIN; os arquivos e commits permanecem no repositório. Se houver falha de rede após o envio, confira o repositório antes de tentar novamente.

### Restauração

Baixe o `.json.gz` do repositório privado. O utilitário `backend/restore_backup.py` restaura somente em banco vazio. Faça uma restauração de teste antes de substituir o banco usado no site.

```sh
python backend/restore_backup.py copia.json.gz --sqlite teste-restaurado.db
# PostgreSQL: defina DATABASE_URL apontando para um banco vazio de destino.
python backend/restore_backup.py copia.json.gz --postgres
```

A restauração preserva IDs e pagamentos e atualiza as sequências do PostgreSQL. Bancos com cadastros existentes são recusados. O backup é específico para o esquema desta versão da aplicação; não é um dump completo de infraestrutura da Neon. Ao iniciar o servidor, os períodos serão recalculados conforme os horários restaurados, pela regra atual.


## Agendamento semanal e aviso por e-mail

Em ADMIN > Backup do banco de dados, informe a senha de backup e edite dia da semana, horário de Brasília, destinatário e situação (ativado/desativado). O padrão inicial é sexta-feira às 19:00, com aviso para rlucca2014@gmail.com. Os dados da agenda e o histórico ficam no PostgreSQL da Neon; reiniciar o site não os apaga. Salvar uma configuração inalterada não adia uma execução pendente. Mudar dia/horário ou reativar calcula a próxima ocorrência futura.

O acionador é `.github/workflows/hotel-backup.yml` na RAIZ do repositório Projetos_AI. A cópia de referência está em `hotel-canino/deploy/hotel-backup.yml`. Em repositórios públicos, o GitHub pode desativar workflows agendados após 60 dias sem atividade no repositório; nesse caso reative em Actions. A última verificação aparece no ADMIN para detectar a interrupção. O GitHub Actions verifica a agenda a cada 15 minutos; o banco autoriza somente uma execução por ocorrência semanal. Assim, sexta às 19:00 em America/Sao_Paulo corresponde atualmente a 22:00 UTC. O horário é previsto: o GitHub pode atrasar tarefas, e o Render gratuito pode precisar acordar. Se uma verificação chegar atrasada, faz um backup pendente e programa a próxima semana, sem disparar um lote de cópias das semanas anteriores.

O workflow não precisa de senha do ADMIN nem de token do banco em secrets. Ele obtém identidade OIDC de curta duração e o servidor verifica assinatura RS256, emissor, audience, repositório, branch main, caminho exato do workflow e evento schedule/workflow_dispatch. Pull requests e outros workflows não são autorizados. A credencial de upload do GitHub permanece somente no Render e restrita ao repositório privado de backups.

Em Actions > Hotel - backup semanal > Run workflow, deixe “execute_now” desmarcado para testar a verificação. Marque-o para executar um backup imediato sem mudar a agenda. Os logs públicos do workflow não contêm dados do banco, credenciais ou o arquivo. O resultado detalhado fica no ADMIN e no repositório privado.

### Configurar e-mail no Render

O envio usa a API HTTPS do Resend (o Render Free bloqueia SMTP). Configure:

- `RESEND_API_KEY`: chave de envio do Resend, inserida diretamente no Render.
- `BACKUP_EMAIL_FROM`: remetente autorizado; padrão `Titio Cachorrão <onboarding@resend.dev>`.

Com o remetente de testes do Resend, o destinatário deve ser o e-mail da sua própria conta Resend; crie a conta com rlucca2014@gmail.com para esse uso. Para avisar outros destinatários, configure um domínio verificado e seu remetente. Nunca publique a chave no GitHub ou no chat.

O aviso contém data, tamanho, contagem de registros, checksum e link privado. O banco não é anexado. “Aceito pelo serviço de e-mail” significa que a API aceitou a solicitação, não comprova chegada à caixa de entrada. Confira spam e o painel do provedor. Sem configuração ou em caso de falha do aviso, o backup continua preservado, a pendência aparece no histórico e “Reenviar aviso” tenta apenas a notificação. Falhas de backup aparecem separadamente e não geram e-mail de sucesso. Uma execução interrompida pode permanecer “Em andamento”: confira o arquivo e o provedor antes de repetir manualmente. O sistema não recria automaticamente backups que falharam depois de reivindicar a ocorrência, para evitar cópias duplicadas em caso de resposta de rede perdida.

### Testes

```sh
python tests/test_periods_delete.py
python tests/test_backup.py
python tests/test_schedule.py
```

Os testes usam bancos SQLite temporários e serviços externos simulados. Testam limites de períodos, histórico e pagamentos, exclusão, restauração, concorrência da agenda, pausas, falhas de aviso e validação de tokens OIDC assinados. A verificação real do GitHub Actions deve complementar os testes locais.

Referências: [GitHub OIDC](https://docs.github.com/en/actions/reference/security/oidc), [agendamentos do GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), [limitação SMTP do Render](https://render.com/articles/can-i-send-email-over-smtp-from-render), [API do Resend](https://resend.com/docs/api-reference/emails/send-email).


## Relatório individual para o tutor (PDF)

Em Relatórios e financeiro > Relatório para o tutor, selecione o proprietário. Escolha um cão para o demonstrativo individual ou mantenha todos para consolidar os cães desse tutor. A seleção de estadia permite limitar o arquivo a uma única hospedagem; a opção padrão inclui todas as estadias da seleção.

Baixar relatório em PDF gera um documento com a marca do hotel, nome do tutor e do cão, entrada (check-in), saída (check-out), quantidades e valores de dia/noite, pagamentos recebidos e saldo. Os horários são os registrados na estadia, sem reintroduzir botões de check-in/check-out. Registros antigos sem horário são identificados como “hora não informada”. Estadias não confirmadas são identificadas como planejadas. Valores pagos a maior são mostrados separadamente, sem compensação automática entre estadias.

Observações internas do cão, notas internas de pagamentos e motivos internos de preços especiais não são incluídos. O PDF pode ser impresso ou enviado manualmente ao tutor por WhatsApp ou e-mail. Nenhuma mensagem é enviada automaticamente ao baixar. O endpoint `/api/reports/tutor.pdf` exige `dog_id` ou `owner`; `stay_id` é opcional e é validado contra o cão/tutor selecionado. A geração não altera dados e a resposta usa `Cache-Control: no-store`.

Teste: `python tests/test_tutor_report.py`. Usa banco temporário, verifica cálculos, datas, seleção por cão/tutor/estadia, pagamentos parciais, filtros inválidos e exclusão de informações internas.


O mesmo relatório para o tutor também pode ser baixado em Excel (.xlsx), pelo botão ao lado do PDF. Os filtros são os mesmos. A planilha contém Resumo, Estadias e Pagamentos, com valores numéricos em reais, datas formatadas, totais conciliados e observações internas excluídas. Nomes são exportados como texto literal para impedir interpretação como fórmula. Endpoint: `/api/reports/tutor.xlsx`.


## Confirmação e financeiro (14/12/2026)

### Creche e valores separados no financeiro (16/12/2026)

O menu **Creche** tem página própria, separada da Operação do hotel. Em **Nova diária de creche**, escolha um cão já cadastrado, a data, o valor da diária e o transporte opcional (buscar, levar ou leva e traz). Uma diária representa uma única data, sem noite; o registro usa 08h às 18h. O valor começa com o preço diurno do cão e pode ser negociado por registro. Campo vazio assume R$ 70,00. O transporte tem valor total próprio, somado uma única vez. Para vários dias, cadastre uma diária por data. A confirmação de presença inclui o registro no contas a receber; planejadas e não realizadas seguem as mesmas regras do hotel.

O financeiro compartilha os filtros de toda a página e permite selecionar **Hotel e creche**, somente **Hotel** ou somente **Creche**. Por cliente/cão e por registro, as colunas **Diárias**, **Transporte** e **Total** discriminam as cobranças. O total e o saldo incluem os dois serviços, assim como a baixa única e os pagamentos parciais. PDF e Excel identificam os registros de creche e o transporte. O valor pago é controlado sobre o total do registro, sem destinar automaticamente um pagamento parcial a uma categoria de cobrança.

Registros existentes continuam como Hotel. O campo `service_type` aceita `hotel` (padrão) e `daycare`; a creche exige entrada e saída no mesmo dia e calcula uma diária e zero noites, independentemente dos limites diurnos/noturnos do hotel. Não é permitido transformar um registro existente de hotel em creche ou vice-versa. O sistema bloqueia períodos sobrepostos do mesmo cão, incluindo hotel e creche. Backups e restaurações incluem o tipo de serviço. Teste: `python tests/test_daycare.py`.

### Transporte e atualização dos cadastros (16/12/2026)

Ao criar ou editar uma estadia, selecione **Sem transporte**, **Buscar no tutor**, **Levar ao tutor** ou **Leva e traz** e informe o valor total do serviço. O preço do transporte é cobrado uma vez por estadia e somado à hospedagem. Não há preço de transporte predefinido. Os relatórios PDF/Excel discriminam o serviço, seu valor e a hospedagem; o financeiro e as baixas usam o total combinado. Remover o serviço zera sua cobrança e recalcula saldo ou crédito, preservando pagamentos anteriores. Estadias antigas começam sem transporte e sem cobrança adicional.

A lista de cães e tutores é atualizada sem cache ao abrir o formulário da estadia e ao retornar à aba do navegador. Respostas antigas não sobrescrevem uma consulta mais recente. As estadias consultam o nome atual no cadastro do cão; mudar o tutor atualiza também as listagens e relatórios vinculados, sem copiar o nome antigo para a estadia.

Campos da API de estadias: `transport_service` (`none`, `pickup`, `dropoff`, `round_trip`) e `transport_amount` (valor total em reais). Edições que omitem esses campos preservam o serviço existente; escolher `none` zera o valor. Backups incluem automaticamente os novos campos. Teste de integração: `python tests/test_transport_owner.py`.

As estadias existentes na primeira atualização são migradas uma única vez para **Confirmadas**, preservando preços e pagamentos. Novas estadias começam **Planejadas** e aparecem apenas na previsão. Na Operação, revise o período e clique em **Confirmar estadia** para incluir a cobrança nas contas a receber. **Não realizada** cancela a previsão. É possível reabrir o planejamento quando não há pagamentos; estadias pagas permanecem confirmadas. Editar datas e preços conserva a confirmação e os recebimentos, recalculando saldo ou crédito.

No financeiro há um único conjunto de filtros para toda a página: período, referência de entrada/saída, planejadas/confirmadas, tutor, cão, estadia e situação do pagamento. Os mesmos critérios valem para totais, agrupamentos, histórico, relatório PDF/Excel para o tutor e Excel financeiro. O padrão é o ano atual, confirmadas e **Em aberto / parciais**. Para consultar quitadas, selecione **Pagas** ou **Todas as situações**. Trocar o período preserva tutor e cão, limpando somente a estadia. As quantias das estadias são integrais, sem rateio entre meses.

Marque as caixas das estadias de um mesmo tutor e clique em **Dar baixa selecionadas**. A tela soma os saldos das estadias selecionadas e solicita um único valor total recebido, data e forma de pagamento. Cada linha representa o período completo daquela estadia. Se o recebimento for parcial, o valor é aplicado primeiro às estadias mais antigas e o saldo restante permanece em aberto. O registro é atômico: se algum valor exceder o saldo ou a confirmação mudou, nenhuma linha é salva. Reenvios idênticos não duplicam pagamentos. Ao concluir, a tela volta para abertas/parciais; quitadas desaparecem e parciais permanecem pelo saldo. O histórico completo fica disponível em Todas as situações. A baixa registra dinheiro já recebido, sem cobrar ou transferir valores.

O **fluxo planejado** projeta o saldo para a data de saída. O **realizado** soma pagamentos pela data efetiva de recebimento. Ambos usam somente as estadias selecionadas pelos filtros; um pagamento fora do intervalo não entra no realizado daquele período. Confirmar uma estadia cria contas a receber, não uma entrada de caixa. Reservas não confirmadas são vistas escolhendo Planejadas, sem misturar ao saldo confirmado. O Excel financeiro inclui a aba Fluxo de caixa com as linhas previstas e realizadas da seleção.

Na Operação, os cartões Hospedados agora, Entradas hoje e Saídas hoje filtram a lista e combinam com a busca. Estadias canceladas não entram nesses cartões. Cães cadastrados é informativo. Esses cartões aparecem somente na Operação.

API: POST `/api/stays/confirmation` com `id` e `action` (confirm/cancel/reopen); POST `/api/payments/batch` com `request_key`, `allocations` (stay_id/amount), paid_on, method e note. O endpoint individual também exige confirmação. Exportações aceitam date_from/date_to/date_field, owner, dog_id, stay_id, payment_filter (all/due/paid) e flow (confirmed/planned). Backups incluem confirmações e a tabela payment_batches; restaurações de backups antigos assumem estadias confirmadas.

Testes: `python tests/test_confirmation_payments.py`, `python tests/test_periods_delete.py`, `python tests/test_tutor_report.py`, `python tests/test_backup.py` e `node tests/test_screen_filters.cjs`. Usam dados fictícios e bancos temporários.
