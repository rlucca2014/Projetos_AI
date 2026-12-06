"""Restaura backup lógico em banco vazio; nunca sobrescreve cadastros existentes."""
import argparse,gzip,json,os
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('backup',type=Path)
parser.add_argument('--sqlite',type=Path,help='Arquivo SQLite novo, que ainda não existe')
parser.add_argument('--postgres',action='store_true',help='Usa DATABASE_URL de um banco vazio')
args=parser.parse_args()
if bool(args.sqlite)==args.postgres: parser.error('Escolha --sqlite ARQUIVO_NOVO ou --postgres.')
if args.sqlite:
 if args.sqlite.exists(): parser.error('O arquivo de destino já existe. Escolha um novo arquivo.')
 os.environ.pop('DATABASE_URL',None);os.environ['HOTEL_DB_PATH']=str(args.sqlite.resolve())
elif not os.environ.get('DATABASE_URL'): parser.error('Defina DATABASE_URL para o banco vazio de destino.')
import server
snapshot=json.loads(gzip.decompress(args.backup.read_bytes()))
server.init()
with server.connect() as c: server.restore_snapshot(c,snapshot)
print('Restauração concluída em banco vazio. Confira os dados antes de configurar a aplicação.')
