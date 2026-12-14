"""Migration, confirmation, atomic partial batches and shared report scope."""
import sys,pathlib,tempfile,sqlite3,json,threading,urllib.request,urllib.error
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import server as m
from io import BytesIO
from openpyxl import load_workbook
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'legacy.db'
 with sqlite3.connect(m.DB) as c:
  c.execute("CREATE TABLE stays(id INTEGER PRIMARY KEY,dog_id INTEGER,start TEXT,end TEXT,status TEXT NOT NULL DEFAULT 'reserved',checkin TEXT,checkout TEXT,rate_cents INTEGER)")
  c.execute("INSERT INTO stays VALUES(1,1,'2026-12-01T06:00','2026-12-01T18:00','reserved',NULL,NULL,7000)")
 m.init()
 with m.connect() as c:
  c.execute("INSERT INTO dogs(id,name,owner,phone) VALUES(1,'Luna','Ana','000')")
  m.recalculate(c)
  assert c.execute('SELECT confirmation_status FROM stays WHERE id=1').fetchone()['confirmation_status']=='confirmed'
 server=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(server.server_port)
 def post(route,d,expected=200):
  try:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/'+route,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})) as r: code=r.status
  except urllib.error.HTTPError as e: code=e.code
  assert code==expected,(route,code,expected)
 def state():
  with m.connect() as c:return m.state(c)
 post('stays',{'dog_id':1,'start':'2026-12-02T06:00','end':'2026-12-02T18:00'})
 m.init();assert state()['stays'][0]['confirmation_status']=='planned'
 assert state()['finance']['due_cents']==7000
 payment={'stay_id':2,'amount':'10','paid_on':'2026-12-14','method':'Pix','request_key':'planned'}
 post('payments',payment,400)
 post('payments/batch',{'allocations':[{'stay_id':2,'amount':'10'}],'paid_on':'2026-12-14','method':'Pix','request_key':'no'},400)
 post('stays/confirmation',{'id':2,'action':'confirm'})
 assert state()['finance']['due_cents']==14000
 post('payments/batch',{'allocations':[{'stay_id':1,'amount':'10'},{'stay_id':2,'amount':'71'}],'paid_on':'2026-12-14','method':'Pix','request_key':'atomic-fail'},400)
 assert not state()['payments']
 batch={'allocations':[{'stay_id':1,'amount':'70'},{'stay_id':2,'amount':'20'}],'paid_on':'2026-12-14','method':'Pix','request_key':'batch-test'}
 post('payments/batch',batch);post('payments/batch',batch)
 assert len(state()['payments'])==2 and state()['finance']['due_cents']==5000
 post('payments/batch',{**batch,'note':'changed'},400)
 post('payments/batch',{**batch,'request_key':'over','allocations':[{'stay_id':1,'amount':'1'},{'stay_id':2,'amount':'10'}]},400)
 assert len(state()['payments'])==2
 post('stays/confirmation',{'id':2,'action':'reopen'},400)
 post('stays/confirmation',{'id':1,'action':'cancel'},400)
 selected=m.finance_selection(state(),'2026-12-01','2026-12-31','start','Ana',None,1,'due','confirmed')
 assert [s['id'] for s in selected['stays']]==[2] and len(selected['payments'])==1
 for route,sheet in [('export.xlsx','Estadias'),('reports/tutor.xlsx','Estadias')]:
  with urllib.request.urlopen(base+'/api/'+route+'?owner=Ana&dog_id=1&payment_filter=due&flow=confirmed&date_from=2026-12-01&date_to=2026-12-31') as r:
   book=load_workbook(BytesIO(r.read()));assert book[sheet].max_row==2 and book[sheet]['A2'].value==2
   if route=='export.xlsx':
    assert book['Fluxo de caixa'].max_row==3
    assert sum(row[5] for row in book['Fluxo de caixa'].iter_rows(min_row=2,values_only=True) if row[0]=='Realizado')==20
 post('stays',{'dog_id':1,'start':'2026-12-03T06:00','end':'2026-12-03T18:00'})
 post('stays/confirmation',{'id':3,'action':'cancel'})
 assert not m.finance_selection(state(),flow='planned')['stays']
 post('stays/confirmation',{'id':3,'action':'reopen'})
 assert len(m.finance_selection(state(),flow='planned')['stays'])==1
 with m.connect() as c:snapshot=m.backup_snapshot(c)
 assert len(snapshot['tables']['payment_batches'])==1
 m.DB=pathlib.Path(td)/'restore.db';m.init()
 with m.connect() as c:
  m.restore_snapshot(c,snapshot)
  assert m.backup_snapshot(c)['tables']==snapshot['tables']
 server.shutdown();server.server_close()
print('OK: migração única, novas planejadas, confirmação, lote parcial atômico e idempotente, filtros compartilhados e backup completo')
