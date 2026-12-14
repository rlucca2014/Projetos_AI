import sys, pathlib, tempfile, threading, urllib.request, urllib.error, json
from io import BytesIO
from pypdf import PdfReader
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import server as m
from tutor_report import tutor_pdf,tutor_excel,select_report
with tempfile.TemporaryDirectory() as td:
 m.DB=pathlib.Path(td)/'test.db';m.init()
 with m.connect() as c:
  for dog in [('Luna & Mel','Ana Silva','INTERNO-NAO-ENVIAR'),('Bob','Ana Silva','INTERNO-OUTRO'),('SEGREDO-OUTRO-TUTOR','Bruno','SEGREDO-NOTAS')]:
   c.execute('INSERT INTO dogs(name,owner,phone,notes) VALUES(?,?,?,?)',(dog[0],dog[1],'000',dog[2]))
  for dog_id,start,end,days,nights in [(1,'2026-12-06T10:00','2026-12-07T10:00',2,1),(1,'2026-12-08T06:00','2026-12-08T18:00',1,0),(2,'2026-12-09T18:00','2026-12-10T06:00',0,1),(3,'2026-12-01T10:00','2026-12-02T10:00',2,1)]:
   c.execute('INSERT INTO stays(dog_id,start,end,day_rate_cents,night_rate_cents,day_units,night_units,event_name) VALUES(?,?,?,?,?,?,?,?)',(dog_id,start,end,6000,8000,days,nights,'EVENTO-INTERNO'))
  c.execute('INSERT INTO payments(stay_id,amount_cents,paid_on,method,note,request_key,created) VALUES(?,?,?,?,?,?,?)',(1,5000,'2026-12-07','Pix','NOTA-FINANCEIRA-INTERNA','test','2026-12-07'))
  c.execute("UPDATE stays SET confirmation_status='confirmed'")
  data=m.state(c)
 content=tutor_pdf(data,dog_id=1,owner='Ana Silva');reader=PdfReader(BytesIO(content));text='\n'.join(p.extract_text() for p in reader.pages)
 for expected in ['Luna & Mel','Ana Silva','Entrada (check-in)','Saída (check-out)','06/12/2026 10:00','07/12/2026 10:00','R$ 260,00','R$ 50,00','R$ 210,00','Pix']:
  assert expected in text,expected
 for private in ['SEGREDO-OUTRO-TUTOR','Bruno','INTERNO-NAO-ENVIAR','EVENTO-INTERNO','NOTA-FINANCEIRA-INTERNA','Bob']:
  assert private not in text,private
 scoped=tutor_pdf(data,dog_id=1,stay_id=1);scoped_text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(scoped)).pages)
 assert 'R$ 200,00' in scoped_text and '08/12/2026' not in scoped_text
 owner=tutor_pdf(data,owner='Ana Silva');owner_text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(owner)).pages)
 assert 'Bob' in owner_text and 'R$ 340,00' in owner_text and 'Bruno' not in owner_text
 from openpyxl import load_workbook
 excel=tutor_excel(data,dog_id=1,owner='Ana Silva');book=load_workbook(BytesIO(excel))
 assert book.sheetnames==['Resumo','Estadias','Pagamentos']
 assert book['Resumo']['B6'].value==260 and book['Resumo']['B7'].value==50 and book['Resumo']['B8'].value==210
 assert book['Estadias'].max_row==3 and book['Pagamentos'].max_row==2
 assert sum(book['Estadias'].cell(r,12).value for r in range(2,4))==book['Resumo']['B6'].value
 all_values=' '.join(str(c.value) for ws in book for row in ws for c in row)
 for private in ['SEGREDO-OUTRO-TUTOR','Bruno','NOTA-FINANCEIRA-INTERNA','EVENTO-INTERNO','Bob']: assert private not in all_values
 injection={**data,'stays':[{**stay,'name':'=HYPERLINK("bad")'} if stay['dog_id']==1 else stay for stay in data['stays']]}
 protected=load_workbook(BytesIO(tutor_excel(injection,dog_id=1)))
 assert protected['Estadias']['C2'].value.startswith('=') and protected['Estadias']['C2'].data_type=='s'
 pathlib.Path('tmp/pdfs').mkdir(parents=True,exist_ok=True);pathlib.Path('tmp/pdfs/tutor-report-preview.xlsx').write_bytes(excel)
 for args in [{},{'dog_id':1,'owner':'Bruno'},{'dog_id':1,'stay_id':4}]:
  try:select_report(data,**args);raise AssertionError('Filtro indevido aceito')
  except ValueError:pass
 server=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(server.server_port)
 with urllib.request.urlopen(base+'/api/reports/tutor.pdf?dog_id=1&stay_id=1') as r:
  assert r.headers['Content-Type']=='application/pdf' and r.headers['Cache-Control']=='no-store'
  assert r.read().startswith(b'%PDF')
 with urllib.request.urlopen(base+'/api/reports/tutor.xlsx?dog_id=1') as r:
  assert r.headers['Content-Type']=='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  assert load_workbook(BytesIO(r.read()))['Resumo']['B6'].value==260
 with urllib.request.urlopen(base+'/api/export.xlsx?date_from=2026-12-08&date_to=2026-12-08&date_field=start') as r:
  filtered=load_workbook(BytesIO(r.read()))
  assert filtered['Estadias'].max_row==2 and filtered['Estadias']['A2'].value==2
  assert filtered['Recebimentos'].max_row==1
 with urllib.request.urlopen(base+'/api/export.xlsx?owner=Ana%20Silva&stay_id=1') as r:
  scoped=load_workbook(BytesIO(r.read()));assert scoped['Estadias'].max_row==2 and scoped['Estadias']['A2'].value==1 and scoped['Recebimentos'].max_row==2
 with urllib.request.urlopen(base+'/api/export.xlsx?owner=Bruno&stay_id=1') as r:
  excluded=load_workbook(BytesIO(r.read()));assert excluded['Estadias'].max_row==1 and excluded['Recebimentos'].max_row==1
 for invalid in ['stay_id=invalid','date_from=2026-12-09&date_to=2026-12-08','date_from=2026-12-08','date_field=invalid']:
  try:urllib.request.urlopen(base+'/api/export.xlsx?'+invalid);raise AssertionError('Filtro financeiro inválido aceito')
  except urllib.error.HTTPError as e:assert e.code==400
 for query in ['','?dog_id=bad','?dog_id=1&stay_id=4']:
  try:urllib.request.urlopen(base+'/api/reports/tutor.pdf'+query);raise AssertionError('Filtro HTTP inválido aceito')
  except urllib.error.HTTPError as e:assert e.code==400
 server.shutdown();server.server_close()
 dest=pathlib.Path('tmp/pdfs');dest.mkdir(parents=True,exist_ok=True);(dest/'tutor-report-preview.pdf').write_bytes(owner)
 print('OK: PDF individual e por tutor, estadia especifica, datas e valores, pagamento parcial, filtros e exclusao de notas internas. Previa:',len(PdfReader(BytesIO(owner)).pages),'paginas')
