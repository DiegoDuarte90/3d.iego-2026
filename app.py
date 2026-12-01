import os, sqlite3, csv, io, tempfile, secrets
from pathlib import Path
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from flask import Flask, g, request, render_template, redirect, url_for, flash, abort, send_file, session
from pdfgen import build_entrega_pdf
import backup_manager as bm
from flask import jsonify
app=Flask(__name__)
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('MANAGER_DATA',ROOT/'data')); DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'manager.db'; BACK=DATA/'backups'; BACK.mkdir(exist_ok=True)
key=DATA/'secret.key'
if not key.exists(): key.write_text(secrets.token_hex(32))
app.secret_key=key.read_text()
def db():
 if 'db' not in g:
  g.db=sqlite3.connect(DB,timeout=15); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
 return g.db
@app.teardown_appcontext
def close(e):
 if 'db' in g: g.db.close()
def init():
 with closing(sqlite3.connect(DB)) as c, c:
  c.executescript('''CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY,name TEXT NOT NULL,contact TEXT,notes TEXT,opening INTEGER DEFAULT 0,active INTEGER DEFAULT 1);
 CREATE TABLE IF NOT EXISTS deliveries(id INTEGER PRIMARY KEY,day TEXT,client INTEGER REFERENCES clients(id),name TEXT,notes TEXT,total INTEGER,kind TEXT DEFAULT 'entrega');
 CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,delivery INTEGER REFERENCES deliveries(id) ON DELETE CASCADE,name TEXT,qty INTEGER,price INTEGER);
 CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY,day TEXT,kind TEXT,client INTEGER REFERENCES clients(id),name TEXT,notes TEXT,amount INTEGER,mult TEXT,inv TEXT,share TEXT,oper INTEGER DEFAULT 0,investment INTEGER DEFAULT 0,helper INTEGER DEFAULT 0,mine INTEGER DEFAULT 0,detail TEXT DEFAULT '',kg TEXT DEFAULT '');''')
  if 'category' not in [x[1] for x in c.execute('PRAGMA table_info(movements)')]:
   c.execute("ALTER TABLE movements ADD COLUMN category TEXT NOT NULL DEFAULT ''")
   c.execute("UPDATE movements SET category=CASE WHEN kind='filamento' THEN 'Filamentos' ELSE 'Otros' END WHERE kind IN ('general','filamento')")
  if 'cost_payer' not in [x[1] for x in c.execute('PRAGMA table_info(movements)')]:
   c.execute("ALTER TABLE movements ADD COLUMN cost_payer TEXT NOT NULL DEFAULT ''")
  c.executemany('INSERT OR IGNORE INTO settings VALUES (?,?)',[('inv','10'),('share','50'),('multipliers','1,3,3.5,4'),('oper','0'),('investment','0'),('helper','0')])
init()
def settings(): return dict(db().execute('SELECT k,v FROM settings').fetchall())
def cents(s):
 d=Decimal(str(s).replace(',','.')); assert d.is_finite() and abs(d)<=Decimal('100000000000'); return int((d*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def rnd(x): return int(Decimal(x).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def money(n): return '$ '+f'{Decimal(n or 0)/100:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
app.jinja_env.filters['money']=money
app.jinja_env.filters['argdate']=lambda s: date.fromisoformat(s).strftime('%d/%m/%Y') if s else ''
CATEGORIES=['Filamentos','Repuestos y mantenimiento','Insumos','Herramientas','Otros']
def period():
 m=request.args.get('month',date.today().strftime('%Y-%m'))
 if m=='all': return m
 try: return datetime.strptime(m,'%Y-%m').strftime('%Y-%m')
 except ValueError: return date.today().strftime('%Y-%m')
@app.get('/server-clock')
def server_clock():
 now=datetime.now().astimezone(); return jsonify(date=now.strftime('%d/%m/%Y'),time=now.strftime('%H:%M:%S'),zone=str(now.tzinfo)),200,{'Cache-Control':'no-store'}
@app.context_processor
def context():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 return dict(today=date.today().isoformat(),csrf=session['csrf'],cfg=settings())
@app.before_request
def guard():
 if request.method=='POST':
  if not secrets.compare_digest(request.form.get('csrf',''),session.get('csrf','!')): abort(400)

@app.errorhandler(400)
def bad(e): return 'Solicitud inválida. Volvé a la pantalla anterior.',400
def rows(sql,args=()): return db().execute(sql,args).fetchall()
def scalar(sql,args=()): return db().execute(sql,args).fetchone()[0] or 0
def clients(): return rows('SELECT * FROM clients ORDER BY name')
def debt(i): return scalar('SELECT opening FROM clients WHERE id=?',(i,))+scalar('SELECT SUM(total) FROM deliveries WHERE client=?',(i,))-scalar("SELECT SUM(amount) FROM movements WHERE client=? AND kind='venta'",(i,))
def dayval(s): return date.fromisoformat(s).isoformat()
def calc(a,m,inv,share):
 m=Decimal(m); inv=Decimal(inv); share=Decimal(share)
 assert m>=1 and 0<=inv<=100 and 0<=share<=100
 op=rnd(Decimal(a)/m); profit=a-op; investment=rnd(Decimal(profit)*inv/100); mine=rnd(Decimal(profit-investment)*share/100); return op,investment,profit-investment-mine,mine
KINDS={'venta':'Ventas','general':'Compras','filamento':'Filamentos','inversion':'Compras de inversión','ayudante':'Pagos al ayudante','aporte_oper':'Aporte al fondo para gastos','aporte_inv':'Aporte inversión','traspaso_oi':'Gastos → inversión','traspaso_io':'Inversión → gastos'}
def balances():
 s=settings(); return [int(s[k])+scalar('SELECT SUM('+k+') FROM movements') for k in ('oper','investment','helper')]
@app.route('/')
def home():
 month=period(); ms=rows('SELECT * FROM movements WHERE (?="all" OR substr(day,1,7)=?) ORDER BY day DESC,id DESC',(month,month)); totals={k:sum(r['amount'] for r in ms if r['kind']==k) for k in KINDS}; b=balances(); return render_template('home.html',month=month,ms=ms,totals=totals,b=b,mine=sum(r['mine'] for r in ms),helper=sum(max(0,r['helper']) for r in ms if r['kind']=='venta'),romina_cost=sum(r['amount'] for r in ms if r['kind']=='venta' and r['cost_payer']=='Romina'),kinds=KINDS,debt_total=sum(debt(c['id']) for c in clients()))
@app.route('/fondos')
def funds():
 return render_template('funds.html',b=balances())
@app.route('/mov/<kind>',methods=['GET','POST'])
def movements(kind):
 if kind not in KINDS: abort(404)
 if kind=='filamento' and request.method=='GET':
  return redirect(url_for('movements',kind='general',**{**request.args.to_dict(),'category':'Filamentos'}))
 purchase=kind in ('general','filamento'); month=period()
 edit=request.args.get('edit',type=int); old=db().execute('SELECT * FROM movements WHERE id=? AND (kind=? OR (? AND kind IN ("general","filamento")))',(edit,kind,purchase)).fetchone() if edit else None
 if request.method=='POST':
  try:
   f=request.form; a=cents(f['amount']); assert a>0; day=dayval(f['day']); name=f.get('name','').strip(); notes=f.get('notes',''); client=int(f['client']) if f.get('client') else None; s=settings(); mult=f.get('mult','4'); inv=old['inv'] if old else s['inv']; share=old['share'] if old else s['share']; op=iv=h=mine=0; cost_payer=''
   if kind=='venta':
    assert mult in s['multipliers'].split(',') or (old and mult==old['mult']); op,iv,h,mine=calc(a,mult,inv,share)
    if Decimal(mult)==1:
     cost_payer=f.get('cost_payer','')
     assert cost_payer in ('Diego','Romina') or (cost_payer=='' and old and Decimal(old['mult'])==1 and not old['cost_payer'])
     if cost_payer=='Romina': h=-a
    if client:
     selected=db().execute('SELECT name FROM clients WHERE id=?',(client,)).fetchone(); assert selected; name=selected[0]
   else:
    client=None
    if kind in ('general','filamento'): op=-a
    elif kind=='inversion': iv=-a
    elif kind=='ayudante': h=-a
    elif kind=='aporte_oper': op=a
    elif kind=='aporte_inv': iv=a
    elif kind=='traspaso_oi': op=-a; iv=a
    elif kind=='traspaso_io': op=a; iv=-a
   category=f.get('category','Filamentos' if kind=='filamento' else 'Otros') if purchase else ''; assert not purchase or category in CATEGORIES
   actual_kind=('filamento' if category=='Filamentos' else 'general') if purchase else kind
   kg=f.get('kg','') if actual_kind=='filamento' else ''; assert not kg or Decimal(kg)>0
   values=(day,actual_kind,client,name,notes,a,mult,inv,share,op,iv,h,mine,f.get('detail','') if actual_kind=='filamento' else '',kg,category,cost_payer)
   if old: db().execute('UPDATE movements SET day=?,kind=?,client=?,name=?,notes=?,amount=?,mult=?,inv=?,share=?,oper=?,investment=?,helper=?,mine=?,detail=?,kg=?,category=?,cost_payer=? WHERE id=?',(*values,edit))
   else: db().execute('INSERT INTO movements(day,kind,client,name,notes,amount,mult,inv,share,oper,investment,helper,mine,detail,kg,category,cost_payer) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',values)
   db().commit(); flash('Movimiento guardado.'); return redirect(url_for('movements',kind='general' if purchase else kind,month=month))
  except (ValueError,ArithmeticError,AssertionError,sqlite3.Error,TypeError): db().rollback(); flash('Revisá los datos ingresados. No se guardó el movimiento.','error')
 ms=rows('SELECT * FROM movements WHERE (kind=? OR (? AND kind IN ("general","filamento"))) AND (?="all" OR substr(day,1,7)=?) ORDER BY day DESC,id DESC',(kind,purchase,month,month))
 category=request.args.get('filter_category',''); ms=[r for r in ms if not purchase or category not in CATEGORIES or r['category']==category]
 generated=scalar('SELECT SUM(investment) FROM movements WHERE kind="venta" AND (?="all" OR substr(day,1,7)=?)',(month,month))
 helper_generated=scalar('SELECT SUM(helper) FROM movements WHERE kind="venta" AND helper>0 AND (?="all" OR substr(day,1,7)=?)',(month,month))
 romina_costs=rows('SELECT * FROM movements WHERE kind="venta" AND cost_payer="Romina" AND (?="all" OR substr(day,1,7)=?) ORDER BY day DESC,id DESC',(month,month)) if kind in ('venta','ayudante') else []
 return render_template('mov.html',kind=kind,title=KINDS[kind],ms=ms,old=old,clients=clients(),month=month,b=balances(),purchase=purchase,categories=CATEGORIES,category=category,generated=generated,helper_generated=helper_generated,romina_costs=romina_costs)

@app.post('/delete/<table>/<int:i>')
def delete(table,i):
 if table not in ('movements','deliveries','clients'): abort(404)
 try:
  db().execute(f'DELETE FROM {table} WHERE id=?',(i,)); db().commit(); flash('Registro eliminado.')
 except sqlite3.IntegrityError: db().rollback(); flash('No se puede eliminar: tiene movimientos asociados.','error')
 return redirect(request.form.get('back') if request.form.get('back','').startswith('/') and not request.form.get('back','').startswith('//') else '/')
@app.route('/revendedores',methods=['GET','POST'])
def resellers():
 edit=request.args.get('edit',type=int); old=db().execute('SELECT * FROM clients WHERE id=?',(edit,)).fetchone() if edit else None
 if request.method=='POST':
  try:
   f=request.form; name=f['name'].strip(); assert name; v=(name,f.get('contact',''),f.get('notes',''),cents(f.get('opening','0')),int(f.get('active','1')))
   if old: db().execute('UPDATE clients SET name=?,contact=?,notes=?,opening=?,active=? WHERE id=?',(*v,edit))
   else: db().execute('INSERT INTO clients(name,contact,notes,opening,active) VALUES (?,?,?,?,?)',v)
   db().commit(); return redirect(url_for('resellers'))
  except (ValueError,ArithmeticError,AssertionError): flash('Datos inválidos.','error')
 return render_template('clients.html',clients=clients(),debt=debt,old=old)
@app.route('/revendedor/<int:i>')
def account(i):
 c=db().execute('SELECT * FROM clients WHERE id=?',(i,)).fetchone();
 if not c: abort(404)
 entries=[(r['day'],r['id'],r['kind'],r['total'],r['notes']) for r in rows('SELECT * FROM deliveries WHERE client=?',(i,))]+[(r['day'],r['id'],'cobro',-r['amount'],r['notes']) for r in rows('SELECT * FROM movements WHERE client=?',(i,))]; entries.sort(); balance=c['opening']; history=[]
 for e in entries: balance+=e[3]; history.append((*e,balance))
 return render_template('account.html',c=c,history=history,balance=balance)
@app.route('/entregas',methods=['GET','POST'])
def deliveries():
 edit=request.args.get('edit',type=int); old=db().execute('SELECT * FROM deliveries WHERE id=?',(edit,)).fetchone() if edit else None
 if request.method=='POST':
  try:
   f=request.form; day=dayval(f['day']); client=int(f['client']) if f.get('client') else None; name=f.get('name','').strip(); kind=f.get('kind','entrega'); assert kind in ('entrega','devolucion')
   assert client
   selected=db().execute('SELECT name FROM clients WHERE id=?',(client,)).fetchone(); assert selected; name=selected[0]
   items=[]
   if kind=='devolucion': assert client; total=-cents(f['refund']); assert total<0
   else:
    for n,q,p in zip(f.getlist('item'),f.getlist('qty'),f.getlist('price')):
     if not n.strip(): continue
     q=int(q); p=cents(p); assert q>0 and p>=0; items.append((n.strip(),q,p))
    assert items; total=sum(q*p for n,q,p in items)
   v=(day,client,name,f.get('notes',''),total,kind)
   if old: i=edit; db().execute('UPDATE deliveries SET day=?,client=?,name=?,notes=?,total=?,kind=? WHERE id=?',(*v,i)); db().execute('DELETE FROM items WHERE delivery=?',(i,))
   else: i=db().execute('INSERT INTO deliveries(day,client,name,notes,total,kind) VALUES (?,?,?,?,?,?)',v).lastrowid
   db().executemany('INSERT INTO items(delivery,name,qty,price) VALUES (?,?,?,?)',[(i,*x) for x in items]); db().commit(); flash('Entrega guardada.'); return redirect(url_for('deliveries',month=period()))
  except (ValueError,ArithmeticError,AssertionError,sqlite3.Error,TypeError): db().rollback(); flash('Revisá los datos de la entrega.','error')
 return render_template('deliveries.html',clients=clients(),old=old,items=rows('SELECT * FROM items WHERE delivery=?',(edit,)) if old else [],month=period(),ds=rows('SELECT * FROM deliveries WHERE (?="all" OR substr(day,1,7)=?) ORDER BY day DESC,id DESC',(period(),period())))
@app.route('/entregas/<int:i>/pdf')
def pdf(i):
 r=db().execute('SELECT * FROM deliveries WHERE id=? AND kind="entrega"',(i,)).fetchone()
 if not r: abort(404)
 items=[dict(pieza=x['name'],cantidad=x['qty'],precio=x['price']/100,total=x['qty']*x['price']/100) for x in rows('SELECT * FROM items WHERE delivery=?',(i,))]
 with tempfile.TemporaryDirectory() as t: data,_=build_entrega_pdf(r['name'],r['day'],items,Path(t)/'entrega.pdf')
 return send_file(io.BytesIO(data),mimetype='application/pdf',as_attachment=True,download_name=f'entrega-{i}.pdf')
@app.route('/config',methods=['GET','POST'])
def config():
 if request.method=='POST':
  try:
   f=request.form; inv=Decimal(f['inv']); share=Decimal(f['share']); assert 0<=inv<=100 and 0<=share<=100; mult=','.join(dict.fromkeys(format(Decimal(x.strip()).normalize(),'f') for x in f['multipliers'].split(','))); assert all(Decimal(x).is_finite() and Decimal(x)>=1 for x in mult.split(',')); v={'inv':str(inv),'share':str(share),'multipliers':mult,**{k:str(cents(f[k])) for k in ('oper','investment','helper')}}; db().executemany('UPDATE settings SET v=? WHERE k=?',[(v,k) for k,v in v.items()]); db().commit(); flash('Configuración guardada.'); return redirect(url_for('config'))
  except (ValueError,ArithmeticError,AssertionError): flash('Configuración inválida.','error')
 return render_template('config.html')
@app.get('/backup')
def download_backup():
 with tempfile.TemporaryDirectory() as t:
  p=Path(t)/'backup.db'
  with closing(sqlite3.connect(p)) as dest: db().backup(dest)
  data=p.read_bytes()
 return send_file(io.BytesIO(data),as_attachment=True,download_name='3d-iego-'+date.today().isoformat()+'.db')
@app.get('/backups')
def backups():
 status=bm.status(); stale=False
 if status:
  try: stale=(datetime.now()-datetime.fromisoformat(status['time'])).total_seconds()>36*3600
  except (KeyError,ValueError,TypeError): stale=True
 return render_template('backups.html',groups={k:bm.listing(k) for k in bm.GROUPS},status=status,stale=stale)
@app.post('/backups/create')
def create_backup():
 try: bm.manual(); flash('Backup manual verificado y guardado.')
 except (OSError,sqlite3.Error,RuntimeError) as e: flash('No se pudo crear el backup: '+str(e),'error')
 return redirect(url_for('backups'))
def backup_path(group,name):
 if group not in bm.GROUPS or Path(name).name!=name or not name.endswith('.db'): abort(404)
 p=bm.folder(group)/name
 if not p.is_file() or p.is_symlink(): abort(404)
 return p
@app.get('/backups/<group>/<name>')
def get_backup(group,name): return send_file(backup_path(group,name),as_attachment=True,download_name=name)
@app.post('/backups/manual/<name>/delete')
def delete_backup(name):
 backup_path('manual',name).unlink(); flash('Backup eliminado.'); return redirect(url_for('backups'))
@app.get('/apariencia')
def appearance(): return render_template('appearance.html')
@app.route('/reportes')
def reports():
 year=request.args.get('year',str(date.today().year)); data=rows("SELECT substr(day,1,7) month,SUM(CASE WHEN kind='venta' THEN amount ELSE 0 END) sales,SUM(mine) mine,SUM(CASE WHEN kind='venta' AND helper>0 THEN helper ELSE 0 END) helper,SUM(CASE WHEN kind='venta' AND cost_payer='Romina' THEN amount ELSE 0 END) romina_cost,SUM(CASE WHEN kind IN ('general','filamento','inversion') THEN amount ELSE 0 END) purchases,SUM(CASE WHEN kind='venta' THEN investment ELSE 0 END) investment FROM movements WHERE substr(day,1,4)=? GROUP BY month ORDER BY month",(year,)); return render_template('reports.html',data=data,year=year)
@app.route('/export')
def export():
 out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(['Fecha','Tipo','Categoría','Cliente','Descripción','Importe','Multiplicador','Quién asume el costo x1','Operativo','Inversión','Ayudante','Mi ganancia']);
 for r in rows('SELECT * FROM movements ORDER BY day,id'): w.writerow([r['day'],r['kind'],r['category'],r['name'],r['notes'],money(r['amount']),r['mult'],r['cost_payer'],*[money(r[k]) for k in ('oper','investment','helper','mine')]])
 return send_file(io.BytesIO(out.getvalue().encode('utf-8-sig')),as_attachment=True,download_name='movimientos.csv',mimetype='text/csv')
if __name__=='__main__': app.run(host=os.getenv('HOST','127.0.0.1'),port=int(os.getenv('PORT','5050')),debug=False)
