import os,tempfile,unittest,sqlite3,subprocess,sys
from pathlib import Path
from datetime import datetime,timedelta,date
with tempfile.TemporaryDirectory() as t:
 os.environ['MANAGER_DATA']=t
 # Simular esquema 2.1 y un movimiento histórico, antes de importar app.
 with sqlite3.connect(Path(t)/'manager.db') as conn:
  conn.executescript('''CREATE TABLE movements(id INTEGER PRIMARY KEY,day TEXT,kind TEXT,client INTEGER REFERENCES clients(id),name TEXT,notes TEXT,amount INTEGER,mult TEXT,inv TEXT,share TEXT,oper INTEGER DEFAULT 0,investment INTEGER DEFAULT 0,helper INTEGER DEFAULT 0,mine INTEGER DEFAULT 0,detail TEXT DEFAULT '',kg TEXT DEFAULT '');
  INSERT INTO movements(day,kind,name,notes,amount,oper,detail,kg) VALUES ('2026-10-01','filamento','Proveedor','Histórico',50000,-50000,'PLA','1');'''.replace('REFERENCES clients(id)',''))
 from app import app,db,balances,calc
 import backup_manager as bm
 class Test22(unittest.TestCase):
  def test_full(self):
   c=app.test_client(); self.assertEqual(c.get('/').status_code,200)
   with c.session_transaction() as s: token=s['csrf']
   def post(path,**kw):
    r=c.post(path,data=dict(csrf=token,**kw)); self.assertEqual(r.status_code,302,(path,r.data[:150]))
   with app.app_context():
    self.assertEqual(db().execute('SELECT category FROM movements WHERE id=1').fetchone()[0],'Filamentos'); self.assertEqual(balances(),[-50000,0,0])
   post('/revendedores',name='Distribuidor',opening='0')
   post('/entregas',day='2026-11-01',client='1',kind='entrega',item=['Pieza'],qty=['2'],price=['1000.25'],notes='Entrega visible')
   r=c.post('/entregas',data=dict(csrf=token,day='2026-11-01',client='',name='Particular',kind='entrega',item='Pieza',qty='1',price='10')); self.assertEqual(r.status_code,200)
   self.assertIn(b'Entrega visible',c.get('/entregas?month=2026-11').data)
   self.assertTrue(c.get('/entregas/1/pdf').data.startswith(b'%PDF'))
   post('/mov/venta',day='2026-11-01',client='1',amount='2000.50',mult='3.5',notes='Venta visible')
   post('/mov/general',day='2026-12-01',amount='500.10',category='Filamentos',kg='1.5',detail='PLA')
   post('/mov/general',day='2026-12-01',amount='100.20',category='Herramientas')
   post('/mov/inversion',day='2026-12-01',amount='10.25')
   post('/mov/ayudante',day='2026-12-01',amount='20.15')
   op,iv,h,m=calc(200050,'3.5','10','50'); self.assertEqual(op+iv+h+m,200050)
   with app.app_context(): self.assertEqual(balances(),[op-50000-50010-10020,iv-1025,h-2015]); self.assertEqual(db().execute('SELECT COUNT(*) FROM deliveries').fetchone()[0],1)
   self.assertIn(b'Venta visible',c.get('/mov/venta?month=2026-11').data); self.assertNotIn(b'Venta visible',c.get('/mov/venta?month=2026-12').data); self.assertIn(b'Venta visible',c.get('/mov/venta?month=all').data)
   self.assertIn(b'29/' if date.today().day==29 else date.today().strftime('%d/%m/%Y').encode(),c.get('/mov/venta').data)
   for p in ['/mov/general?month=2026-12','/mov/general?month=2026-12&edit=3','/mov/inversion','/mov/ayudante','/fondos','/config','/apariencia','/backups','/reportes','/export','/server-clock','/revendedor/1']:
    self.assertEqual(c.get(p).status_code,200,p)
   self.assertIn(b'Herramientas',c.get('/mov/general?month=2026-12').data)
   self.assertEqual(c.get('/server-clock').json['date'],date.today().strftime('%d/%m/%Y'))
   post('/backups/create'); files=bm.listing('manual'); self.assertEqual(len(files),1); name=files[0]['name']; self.assertTrue(c.get('/backups/manual/'+name).data.startswith(b'SQLite format 3'))
   for i in range(400): bm.scheduled(datetime(2025,1,1,3)+timedelta(days=i))
   for group,limit in bm.LIMITS.items(): self.assertEqual(len(bm.listing(group)),limit)
   self.assertEqual(len(bm.listing('manual')),1)
   before={k:bm.listing(k) for k in bm.LIMITS}; original=bm.save
   def fail(*a,**kw): raise RuntimeError('fallo simulado')
   bm.save=fail
   try:
    with self.assertRaises(RuntimeError): bm.scheduled(datetime(2027,1,1,3))
   finally: bm.save=original
   self.assertEqual(before,{k:bm.listing(k) for k in bm.LIMITS}); self.assertTrue(bm.status()['errors'])
   post('/backups/manual/'+name+'/delete'); self.assertFalse(bm.listing('manual'))
   with app.app_context(): self.assertEqual(balances(),[op-50000-50010-10020,iv-1025,h-2015])
 unittest.main()
