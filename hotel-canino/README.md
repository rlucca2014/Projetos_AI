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

Sem a configuração, o botão mostra a pendência e permanece desativado. O backup é manual; não existe agendamento nem remoção automática de cópias antigas. O limite por arquivo é 20 MB compactados. A cota e o crescimento do GitHub devem ser acompanhados. Gzip compacta, mas não criptografa: mantenha o repositório privado e restrito. O resultado da última execução fica visível até sair da tela; o histórico permanente são os arquivos e commits do repositório. Se houver falha de rede após o envio, confira o repositório antes de tentar novamente.

### Restauração

Baixe o `.json.gz` do repositório privado. O utilitário `backend/restore_backup.py` restaura somente em banco vazio. Faça uma restauração de teste antes de substituir o banco usado no site.

```sh
python backend/restore_backup.py copia.json.gz --sqlite teste-restaurado.db
# PostgreSQL: defina DATABASE_URL apontando para um banco vazio de destino.
python backend/restore_backup.py copia.json.gz --postgres
```

A restauração preserva IDs e pagamentos e atualiza as sequências do PostgreSQL. Bancos com cadastros existentes são recusados. O backup é específico para o esquema desta versão da aplicação; não é um dump completo de infraestrutura da Neon. Ao iniciar o servidor, os períodos serão recalculados conforme os horários restaurados, pela regra atual.
