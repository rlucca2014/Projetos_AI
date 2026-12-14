import sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[1]/'backend'))
import importlib.util,tempfile,pathlib,threading,urllib.request,urllib.error,json
p=pathlib.Path(__file__).resolve().parents[1]/'backend'/'server.py';sp=importlib.util.spec_from_file_location('hotel',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
assert m.period_units('2026-12-01T06:00','2026-12-01T18:00')==[1,0]
assert m.period_units('2026-12-01T18:00','2026-12-02T06:00')==[0,1]
assert m.period_units('2026-12-01T10:00','2026-12-02T10:00')==[2,1]
assert m.period_units('2026-12-01T05:59','2026-12-01T06:00')==[0,1]
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'test.db';m.init();m.init()
 server=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(server.server_port)
 def post(route,d):
  try:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/'+route,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})) as r:return r.status
  except urllib.error.HTTPError as e:return e.code
 def state():
  with urllib.request.urlopen(base+'/api/state') as r:return json.load(r)
 assert post('dogs',{'name':'Teste','owner':'Tutor','phone':'000','day_rate':'60','night_rate':'80'})==200
 assert post('stays',{'dog_id':1,'start':'2026-12-01T10:00','end':'2026-12-02T10:00','day_units':999})==200
 s=state()['stays'][0];assert (s['day_units'],s['night_units'],s['total_cents'])==(2,1,20000)
 assert post('dogs/delete',{'id':1,'expected_stay_ids':[1]})==400
 assert post('dogs/delete',{'id':1,'confirm_stays':True,'expected_stay_ids':[]})==400
 assert post('stays/confirmation',{'id':1,'action':'confirm'})==200
 assert post('payments',{'stay_id':1,'amount':'200','paid_on':'2026-12-01','method':'Pix','request_key':'p1'})==200
 assert post('dogs/delete',{'id':1,'confirm_stays':True,'expected_stay_ids':[1]})==400
 assert post('settings/periods',{'day_start':'11:00','night_start':'18:00'})==200
 s=state()['stays'][0];assert s['day_units']==1 and s['night_units']==2 and s['paid_cents']==20000 and s['due_cents']==2000
 assert post('settings/periods',{'day_start':'20:00','night_start':'18:00'})==400
 assert post('stays',{'id':1,'dog_id':1,'start':'2026-12-01T12:00','end':'2026-12-01T13:00'})==200
 s=state()['stays'][0];assert s['credit_cents']==14000 and s['paid_cents']==20000
 assert post('dogs',{'name':'Excluir','owner':'Tutor','phone':'000'})==200
 did=state()['dogs'][0]['id']
 assert post('stays',{'dog_id':did,'start':'2026-12-01T10:00','end':'2026-12-02T10:00'})==200
 sid=state()['stays'][0]['id']
 assert post('dogs/delete',{'id':did,'confirm_stays':True,'expected_stay_ids':[sid]})==200
 assert len(state()['dogs'])==1 and len(state()['payments'])==1
 assert post('dogs',{'name':'Sem estadia','owner':'Tutor','phone':'000'})==200
 assert post('dogs/delete',{'id':state()['dogs'][0]['id'],'expected_stay_ids':[]})==200
 with m.connect() as c:
  c.execute("INSERT INTO stays(dog_id,start,end,rate_cents) VALUES(?,?,?,?)",(1,'2026-11-01','2026-11-02',11000))
  m.recalculate(c);m.recalculate(c)
 old=state()['stays'][0];assert old['day_rate_cents']==6000 and old['night_rate_cents']==8000 and old['day_units']==1 and old['night_units']==2
 with urllib.request.urlopen(base+'/api/export.xlsx') as r:
  from openpyxl import load_workbook
  from io import BytesIO
  wb=load_workbook(BytesIO(r.read()));assert wb['Recebimentos'].max_row==2
 server.shutdown();server.server_close()
print('OK: limites dia/noite, calculo servidor, historico idempotente, precos, saldos, pagamentos preservados, exclusao e Excel')
