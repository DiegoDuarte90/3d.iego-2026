import os,tempfile,re,unittest
with tempfile.TemporaryDirectory() as t:
 os.environ['MANAGER_DATA']=t
 from app import app,calc,db,balances,debt
 class Test(unittest.TestCase):
  def test_flow(self):
   c=app.test_client(); self.assertEqual(c.get('/').status_code,200)
   with c.session_transaction() as s: token=s['csrf']
   def post(path,**kw):
    r=c.post(path,data=dict(csrf=token,**kw)); self.assertEqual(r.status_code,302,path)
   self.assertEqual(calc(4000000,'4','10','50'),(1000000,300000,1350000,1350000))
   self.assertEqual(calc(100,'1','10','50'),(100,0,0,0))
   post('/revendedores',name='Prueba',opening='0')
   post('/entregas',day='2026-11-01',client='1',kind='entrega',item=['Pieza'],qty=['2'],price=['20000'])
   self.assertTrue(c.get('/entregas/1/pdf').data.startswith(b'%PDF'))
   post('/mov/venta',day='2026-11-02',client='1',amount='40000',mult='4')
   post('/mov/ayudante',day='2026-12-01',amount='3500')
   post('/mov/filamento',day='2026-12-01',amount='5000',kg='1')
   with app.app_context(): self.assertEqual(balances(),[500000,300000,1000000]); self.assertEqual(debt(1),0)
   for p in ['/?month=2026-12','/mov/venta','/mov/venta?edit=1','/fondos','/revendedores','/revendedor/1','/entregas','/entregas?edit=1','/config','/reportes','/backup','/export']:
    self.assertEqual(c.get(p).status_code,200,p)
   post('/delete/movements/3',back='/mov/filamento')
   with app.app_context(): self.assertEqual(balances()[0],1000000)
 unittest.main()
