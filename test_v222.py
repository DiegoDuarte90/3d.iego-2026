import os, tempfile, sqlite3, unittest
from pathlib import Path

with tempfile.TemporaryDirectory() as t:
    os.environ['MANAGER_DATA'] = t
    with sqlite3.connect(Path(t)/'manager.db') as conn:
        conn.executescript('''CREATE TABLE movements(id INTEGER PRIMARY KEY,day TEXT,kind TEXT,client INTEGER,name TEXT,notes TEXT,amount INTEGER,mult TEXT,inv TEXT,share TEXT,oper INTEGER DEFAULT 0,investment INTEGER DEFAULT 0,helper INTEGER DEFAULT 0,mine INTEGER DEFAULT 0,detail TEXT DEFAULT '',kg TEXT DEFAULT '',category TEXT DEFAULT '');
        INSERT INTO movements(day,kind,name,amount,mult,inv,share,oper) VALUES ('2026-11-01','venta','Histórico',1000,'1','10','50',1000);''')
    from app import app, db, balances, init

    class Test222(unittest.TestCase):
        def test_x1(self):
            init()  # migration is idempotent
            c = app.test_client()
            self.assertEqual(c.get('/').status_code, 200)
            with c.session_transaction() as s: csrf = s['csrf']
            def post(path, status=302, **kw):
                r = c.post(path, data=dict(csrf=csrf, **kw))
                self.assertEqual(r.status_code, status, path)
            def sale(payer, amount='80', path='/mov/venta', mult='1', status=302):
                post(path, status, day='2026-12-01', name='Regalo', amount=amount, mult=mult, cost_payer=payer)
            def check(expected):
                with app.app_context(): self.assertEqual(balances(), expected)
            check([1000,0,0])
            with app.app_context():
                self.assertEqual(db().execute('SELECT cost_payer FROM movements WHERE id=1').fetchone()[0], '')
            sale('Romina', '400', mult='4')
            check([11000,3000,13500])
            sale('Diego')
            check([19000,3000,13500])
            sale('Romina')
            check([27000,3000,5500])
            for path in ['/mov/venta?month=all','/mov/ayudante?month=all','/?month=all','/reportes?year=2026','/export','/mov/venta?edit=4','/mov/venta?edit=1']:
                self.assertEqual(c.get(path).status_code, 200, path)
            self.assertIn(b'Romina', c.get('/export').data)
            self.assertIn(b'Regalo', c.get('/mov/ayudante?month=all').data)
            sale('Romina','100',path='/mov/venta?edit=4')
            check([29000,3000,3500])
            sale('Diego','100',path='/mov/venta?edit=4')
            check([29000,3000,13500])
            sale('Romina','100',path='/mov/venta?edit=4')
            sale('Romina','100',path='/mov/venta?edit=4',mult='4')
            check([21500,3750,16875])
            with app.app_context():
                self.assertEqual(db().execute('SELECT cost_payer FROM movements WHERE id=4').fetchone()[0], '')
            sale('Romina','100',path='/mov/venta?edit=4')
            post('/delete/movements/4',back='/mov/venta')
            check([19000,3000,13500])
            sale('Otro',status=200)
            check([19000,3000,13500])
            sale('Romina','200')
            check([39000,3000,-6500])
    unittest.main()
