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
  assert code==expected,(route,code)
 def state():
  with urllib.request.urlopen(base+'/api/state') as r:
   assert r.headers['Cache-Control']=='no-store'
   return json.load(r)
 dog={'name':'Amber','owner':'Consumidor','phone':'000'}
 post('dogs',dog)
 stay={'dog_id':1,'start':'2026-12-16T06:00','end':'2026-12-16T18:00','transport_service':'round_trip','transport_amount':'45.50'}
 post('stays',stay)
 post('dogs',{**dog,'id':1,'owner':'Tutora exemplo'})
 data=state();assert data['dogs'][0]['owner']==data['stays'][0]['owner']=='Tutora exemplo'
 s=data['stays'][0];assert (s['lodging_cents'],s['transport_cents'],s['total_cents'],s['due_cents'])==(7000,4550,11550,11550)
 assert data['finance']['total_cents']==0
 post('stays/confirmation',{'id':1,'action':'confirm'})
 post('payments/batch',{'request_key':'transport-batch','allocations':[{'stay_id':1,'amount':'100'}],'paid_on':'2026-12-16','method':'Pix'})
 assert state()['stays'][0]['due_cents']==1550
 post('payments',{'request_key':'transport-rest','stay_id':1,'amount':'15.50','paid_on':'2026-12-16','method':'Pix'})
 assert state()['stays'][0]['due_cents']==0
 for path in ('export.xlsx','reports/tutor.xlsx'):
  with urllib.request.urlopen(base+'/api/'+path+'?owner=Tutora%20exemplo') as r:
   book=load_workbook(BytesIO(r.read()));rows=list(book['Estadias'].values);assert 'Valor do transporte' in rows[0]
   assert rows[1][rows[0].index('Valor do transporte')]==45.5
   assert 'Consumidor' not in str(rows)
 with urllib.request.urlopen(base+'/api/reports/tutor.pdf?dog_id=1') as r:
  text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(r.read())).pages)
  assert 'Leva e traz' in text and 'R$ 45,50' in text and 'R$ 115,50' in text and 'Tutora exemplo' in text
 post('stays',{**stay,'id':1,'transport_service':'invalid'},400)
 post('stays',{**stay,'id':1,'transport_amount':'-1'},400)
 # Omitting service while editing preserves it; explicit removal resets its price.
 post('stays',{'id':1,'dog_id':1,'start':stay['start'],'end':stay['end']})
 assert state()['stays'][0]['transport_cents']==4550
 post('stays',{**stay,'id':1,'transport_service':'none'})
 assert state()['stays'][0]['total_cents']==7000 and state()['stays'][0]['credit_cents']==4550
 with m.connect() as c:snapshot=m.backup_snapshot(c)
 m.DB=pathlib.Path(td)/'restored.db';m.init()
 with m.connect() as c:
  m.restore_snapshot(c,snapshot);assert m.backup_snapshot(c)['tables']==snapshot['tables']
 server.shutdown();server.server_close()
print('OK: tutor atualizado, transporte no total, pagamentos, PDF/Excel, edição e backup')
