import sys,pathlib,tempfile,threading,json,urllib.request,urllib.error
from io import BytesIO
from openpyxl import load_workbook
from pypdf import PdfReader
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import server as m
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'test.db';m.init()
 server=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(server.server_port)
 def post(route,d,expected=200):
  try:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/'+route,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})) as r:code=r.status
  except urllib.error.HTTPError as e:code=e.code
  assert code==expected,(route,code,expected)
 def state():
  with m.connect() as c:return m.state(c)
 post('dogs',{'name':'Luna','owner':'Tutor teste','phone':'000'})
 hotel={'dog_id':1,'start':'2026-12-10T06:00','end':'2026-12-10T18:00'}
 post('stays',hotel)
 daycare={'dog_id':1,'service_type':'daycare','start':'2026-12-16T08:00','end':'2026-12-16T18:00','day_rate':'55','transport_service':'round_trip','transport_amount':'25.50'}
 post('stays',daycare)
 row=state()['stays'][0]
 assert (row['service_type'],row['day_units'],row['night_units'],row['lodging_cents'],row['transport_cents'],row['total_cents'])==('daycare',1,0,5500,2550,8050)
 assert state()['stays'][1]['service_type']=='hotel' and state()['finance']['total_cents']==0
 post('stays',{**daycare,'end':'2026-12-17T08:00'},400)
 post('stays',{**daycare,'id':1},400)
 post('stays',daycare,400)
 post('settings/periods',{'day_start':'09:00','night_start':'17:00'})
 assert state()['stays'][0]['total_cents']==8050 and state()['stays'][0]['night_units']==0
 post('stays/confirmation',{'id':2,'action':'confirm'})
 assert state()['finance']['total_cents']==8050
 for extension in ('xlsx','pdf'):
  with urllib.request.urlopen(base+'/api/reports/tutor.'+extension+'?owner=Tutor%20teste&service_type=daycare') as r:
   if extension=='pdf':
    text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(r.read())).pages);assert 'Creche #' in text and 'R$ 80,50' in text and 'Leva e traz' in text
   else:
    book=load_workbook(BytesIO(r.read()));rows=list(book['Estadias'].values);assert len(rows)==2 and rows[1][-1]=='Creche'
 with urllib.request.urlopen(base+'/api/export.xlsx?service_type=daycare') as r:
  book=load_workbook(BytesIO(r.read()));assert book['Estadias'].max_row==2
  rows=list(book['Clientes e cães'].values);assert rows[1][-2:]==(55,25.5) and rows[1][2]==80.5
 post('payments/batch',{'request_key':'daycare','allocations':[{'stay_id':2,'amount':'80.50'}],'paid_on':'2026-12-16','method':'Pix'})
 assert state()['stays'][0]['due_cents']==0
 with m.connect() as c:snapshot=m.backup_snapshot(c)
 m.DB=pathlib.Path(td)/'restore.db';m.init()
 with m.connect() as c:
  m.restore_snapshot(c,snapshot);assert m.backup_snapshot(c)['tables']==snapshot['tables']
 server.shutdown();server.server_close()
print('OK: creche diária sem noite, transporte discriminado, confirmação, filtros, pagamento e backup')
