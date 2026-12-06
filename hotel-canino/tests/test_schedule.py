import sys, pathlib, tempfile, datetime as dt, concurrent.futures, json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import server as m
import backup_jobs as jobs
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

now=dt.datetime(2026,12,6,18,0,tzinfo=dt.timezone.utc)
assert jobs.next_occurrence(4,'19:00',now)=='2026-12-11T22:00:00+00:00'
assert jobs.next_occurrence(4,'19:00',dt.datetime(2026,12,11,22,0,tzinfo=dt.timezone.utc))=='2026-12-18T22:00:00+00:00'
key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
class FakeKeys:
 def get_signing_key_from_jwt(self,token):
  return type('SigningKey',(),{'key':key.public_key()})()
jobs._oidc_client=FakeKeys()
instant=int(jobs.utcnow().timestamp())
claims={'iss':'https://token.actions.githubusercontent.com','aud':'titio-cachorrao-backup','sub':'repo:rlucca2014@53150532/Projetos_AI@1456605658:ref:refs/heads/main','repository_id':'1456605658','repository_owner_id':'53150532','repository':'rlucca2014/Projetos_AI','ref':'refs/heads/main','workflow_ref':'rlucca2014/Projetos_AI/.github/workflows/hotel-backup.yml@refs/heads/main','event_name':'schedule','iat':instant,'nbf':instant-1,'exp':instant+300}
def token(values):return 'Bearer '+jwt.encode(values,key,algorithm='RS256')
assert jobs.authorize_oidc(token(claims))
for override in [{'repository_id':'999'},{'repository_owner_id':'999'},{'repository':'attacker/repo'},{'aud':'wrong'},{'exp':instant-60},{'ref':'refs/heads/other'},{'workflow_ref':'rlucca2014/Projetos_AI/.github/workflows/other.yml@refs/heads/main'},{'event_name':'pull_request'}]:
 assert not jobs.authorize_oidc(token({**claims,**override})),override
assert not jobs.authorize_oidc('Bearer invalid')
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'test.db';m.init();m.init()
 with m.connect() as c:
  schedule=jobs.status(c);assert schedule['weekday']==4 and schedule['run_time']=='19:00' and schedule['recipient']=='rlucca2014@gmail.com'
  jobs.save(c,{'enabled':True,'weekday':4,'run_time':'19:00','recipient':'test@example.com'},now)
  c.execute('UPDATE backup_schedule SET next_run=? WHERE id=1',('2026-12-11T22:00:00+00:00',))
  unchanged=jobs.save(c,{'enabled':True,'weekday':4,'run_time':'19:00','recipient':'test@example.com'},now);assert unchanged['next_run']=='2026-12-11T22:00:00+00:00'
 calls=[];notices=[]
 def save(snapshot):
  calls.append(snapshot);return {'ok':True,'created_at':jobs.stamp(jobs.utcnow()),'url':'https://github.com/example/private/backup','size_bytes':120,'sha256':'abc','counts':{t:len(rows) for t,rows in snapshot['tables'].items()}}
 def notice(report,recipient,run_key):notices.append((recipient,run_key));return 'accepted',None
 jobs.send_notice=notice
 assert jobs.execute(m.connect,m.backup_snapshot,save,scheduled=True,now=dt.datetime(2026,12,11,21,59,tzinfo=dt.timezone.utc))['skipped']
 due=dt.datetime(2026,12,11,22,0,tzinfo=dt.timezone.utc)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  results=list(pool.map(lambda _:jobs.execute(m.connect,m.backup_snapshot,save,scheduled=True,now=due),range(6)))
 assert len(calls)==1 and len(notices)==1 and sum(not r.get('skipped',False) for r in results)==1
 with m.connect() as c:
  history=jobs.history(c);assert len(history)==1 and history[0]['backup_status']=='succeeded' and history[0]['email_status']=='accepted'
  assert jobs.status(c)['next_run']=='2026-12-18T22:00:00+00:00'
  jobs.save(c,{'enabled':False,'weekday':4,'run_time':'19:00','recipient':'test@example.com'},now)
 assert jobs.execute(m.connect,m.backup_snapshot,save,scheduled=True,now=due+dt.timedelta(days=30))['skipped']
 jobs.send_notice=lambda *args:('failed','Falha simulada')
 manual=jobs.execute(m.connect,m.backup_snapshot,save,scheduled=False)
 assert manual['email_status']=='failed' and len(calls)==2
 jobs.send_notice=notice
 assert jobs.retry_notice(m.connect,manual['run_id'])['email_status']=='accepted'
 assert jobs.retry_notice(m.connect,manual['run_id'])['email_status']=='accepted'
 assert len(calls)==2 and len(notices)==2
 def fail(snapshot):raise ValueError('simulated secret must not leak')
 try:jobs.execute(m.connect,m.backup_snapshot,fail);raise AssertionError('failure hidden')
 except ValueError:pass
 with m.connect() as c:
  history=jobs.history(c);assert history[0]['backup_status']=='failed' and 'secret' not in json.dumps(history)
  for invalid in [{'enabled':True,'weekday':7,'run_time':'19:00','recipient':'a@b.com'},{'enabled':True,'weekday':4,'run_time':'24:00','recipient':'a@b.com'},{'enabled':True,'weekday':4,'run_time':'19:00','recipient':'bad\r\n@x.com'}]:
   try:jobs.save(c,invalid);raise AssertionError('invalid schedule accepted')
   except ValueError:pass
print('OK: sexta 19h Brasilia, edicao e pausa, concorrencia sem duplicacao, historico, falha de email e reenvio sem novo backup, OIDC assinado e rejeicao de acessos indevidos')
