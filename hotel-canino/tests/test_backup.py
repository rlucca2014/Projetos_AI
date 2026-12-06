import sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[1]/'backend'))
import importlib.util,tempfile,pathlib,os,json,gzip,base64,hashlib,threading,urllib.request,urllib.error
p=pathlib.Path(__file__).resolve().parents[1]/'backend'/'server.py';spec=importlib.util.spec_from_file_location('hotelbackup',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'source.db';m.init()
 with m.connect() as c:
  c.execute('INSERT INTO dogs(name,owner,phone) VALUES(?,?,?)',('Cão teste','Tutor','000'))
  c.execute('INSERT INTO stays(dog_id,start,end,day_rate_cents,night_rate_cents,day_units,night_units) VALUES(?,?,?,?,?,?,?)',(1,'2026-12-01T06:00','2026-12-02T06:00',6000,8000,1,1))
  c.execute('INSERT INTO payments(stay_id,amount_cents,paid_on,method,request_key,created) VALUES(?,?,?,?,?,?)',(1,5000,'2026-12-01','Pix','test','2026-12-01'))
  snapshot=m.backup_snapshot(c)
 assert len(snapshot['tables']['payments'])==1
 captured={};private=True
 def fake(path,method='GET',payload=None):
  if method=='GET':return {'private':private,'default_branch':'main'}
  packed=base64.b64decode(payload['content']);captured['snapshot']=json.loads(gzip.decompress(packed));captured['path']=path
  return {'content':{'sha':hashlib.sha1(b'blob '+str(len(packed)).encode()+b'\0'+packed).hexdigest()}}
 m.github_request=fake
 report=m.save_github_backup(snapshot);assert report['counts']['dogs']==1 and report['counts']['payments']==1 and captured['snapshot']==snapshot
 private=False
 try:m.save_github_backup(snapshot);raise AssertionError('public repository accepted')
 except ValueError:pass
 private=True
 source=m.DB;m.DB=pathlib.Path(td)/'restored.db';m.init()
 with m.connect() as c:
  m.restore_snapshot(c,snapshot)
  assert m.backup_snapshot(c)['tables']==snapshot['tables']
 try:
  with m.connect() as c:m.restore_snapshot(c,snapshot)
  raise AssertionError('nonempty restore accepted')
 except ValueError:pass
 m.DB=source
 server=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(server.server_port)
 def post(d):
  try:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/admin/backup',data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as e:return e.code,json.load(e)
 assert post({})[0]==503
 os.environ['BACKUP_GITHUB_TOKEN']='fake-test-only';os.environ['BACKUP_ADMIN_KEY']='fake-admin-test-only'
 assert post({'admin_key':'wrong'})[0]==403
 status,result=post({'admin_key':'fake-admin-test-only'});assert status==200 and result['counts']['payments']==1
 assert 'fake-test-only' not in json.dumps(result)
 server.shutdown();server.server_close()
print('OK: snapshot completo, upload privado validado, checksum, pagamentos, restauracao integral, protecao por senha e configuracao pendente')
