"""Respaldo consistente SQLite, independiente del servidor web."""
import os, sqlite3, tempfile, json
from contextlib import closing
from pathlib import Path
from datetime import datetime, timedelta
ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv('MANAGER_DATA',ROOT/'data')).resolve()
DB=DATA/'manager.db'; BACK=DATA/'backups'
LIMITS={'diario':7,'semanal':4,'mensual':12}
GROUPS=(*LIMITS,'manual','anteriores')
def folder(group):
 if group not in GROUPS: raise ValueError('Tipo inválido')
 return BACK if group=='anteriores' else BACK/group

def save(group, name):
 path=folder(group); path.mkdir(parents=True,exist_ok=True)
 target=path/name
 if not DB.is_file(): raise FileNotFoundError('No existe la base de datos')
 fd,tmp=tempfile.mkstemp(prefix='.backup-',suffix='.tmp',dir=path); os.close(fd)
 try:
  with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=30)) as src, closing(sqlite3.connect(tmp)) as dest:
   src.backup(dest)
   if dest.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise RuntimeError('La copia no superó integrity_check')
  os.replace(tmp,target)
 finally:
  if os.path.exists(tmp): os.unlink(tmp)
 return target

def manual(): return save('manual',datetime.now().strftime('%Y-%m-%d_%H-%M-%S_%f')+'.db')
def scheduled(now=None):
 now=now or datetime.now(); week_start=now.date()-timedelta(days=(now.weekday()+1)%7)
 keys={'diario':now.strftime('%Y-%m-%d'),'semanal':week_start.isoformat(),'mensual':now.strftime('%Y-%m')}
 BACK.mkdir(parents=True,exist_ok=True); errors=[]
 for group,key in keys.items():
  try:
   p=folder(group)/(key+'.db')
   if not p.exists(): save(group,p.name)
   for old in sorted(folder(group).glob('*.db'),reverse=True)[LIMITS[group]:]: old.unlink()
  except Exception as e: errors.append(f'{group}: {e}')
 previous=status() or {}
 result={'time':now.isoformat(timespec='seconds'),'errors':errors,'last_success':previous.get('last_success') if errors else now.isoformat(timespec='seconds')}
 fd,tmp=tempfile.mkstemp(prefix='.status-',dir=BACK)
 with os.fdopen(fd,'w') as f: json.dump(result,f)
 os.replace(tmp,BACK/'status.json')
 if errors: raise RuntimeError('; '.join(errors))
 return result

def listing(group):
 return [{'name':p.name,'date':datetime.fromtimestamp(p.stat().st_mtime).strftime('%d/%m/%Y %H:%M:%S'),'size':p.stat().st_size} for p in sorted(folder(group).glob('*.db'),reverse=True) if p.is_file()]
def status():
 try: return json.loads((BACK/'status.json').read_text())
 except (OSError,ValueError): return None
if __name__=='__main__':
 print(scheduled())
