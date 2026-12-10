#!/usr/bin/env python3
"""AdaptTwin local-first demo server. All seed data is fictional."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import json, sqlite3, os, csv, io, random
from datetime import datetime, timedelta

ROOT = Path(__file__).parent
DB = ROOT / 'data' / 'adapttwin.db'
DB.parent.mkdir(exist_ok=True)
ASSETS = [
 ('Filler 2','Filling','Krones Modulfill','High speed filler · Line A','critical'),
 ('Labeler 1','Labelling','Krones Contiroll','Sleeve label applicator · Line A','watch'),
 ('Case Packer 1','Packaging','KHS Innopack','Case erector and packer · Line A','good'),
 ('CIP Skid 1','Utilities','Alfa Laval CIP','Clean-in-place supply · Shared','good'),
 ('Rinser 1','Filling','Krones VarioClean','Rotary bottle rinser · Line A','watch'),
 ('Air Compressor 1','Utilities','Atlas Copco GA55','Plant air · Shared','good'),
 ('Capper 1','Filling','Zalkin CA6','Rotary capper · Line A','good'),
 ('Conveyor Zone 3','Conveying','FlexLink X85','Infeed accumulation · Line A','watch')]
CAUSES = ['Cap feed jam','Low air pressure','Photo-eye misalignment','Label roll change','CIP temperature recovery','Motor overload','Bottle star-wheel jam','Conveyor accumulation']

def connect():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init_db():
 c=connect(); c.executescript('''CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, area TEXT, make TEXT, description TEXT, status TEXT);
 CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, asset TEXT, occurred_at TEXT, duration_min REAL, cause TEXT, action TEXT, source TEXT, reviewed INTEGER DEFAULT 1, shift TEXT DEFAULT 'A');
 CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, asset TEXT, title TEXT, priority TEXT, owner TEXT, due TEXT, status TEXT DEFAULT 'Proposed', created TEXT, rationale TEXT);
 CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, outcome TEXT, note TEXT, created TEXT);
 CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT, created TEXT);''')
 if not c.execute('select count(*) from assets').fetchone()[0]:
  c.executemany('insert into assets values(?,?,?,?,?)',ASSETS)
  rng=random.Random(41); now=datetime.now().replace(second=0,microsecond=0)
  for name,*_ in ASSETS:
   n={'Filler 2':15,'Labeler 1':11,'Case Packer 1':5,'CIP Skid 1':3,'Rinser 1':8,'Air Compressor 1':2,'Capper 1':4,'Conveyor Zone 3':7}[name]
   for i in range(n):
    age=(i*3+rng.randint(0,4))
    cause=({'Filler 2':['Cap feed jam','Bottle star-wheel jam','Cap feed jam','Low air pressure'], 'Labeler 1':['Label roll change','Photo-eye misalignment'], 'Rinser 1':['CIP temperature recovery','Low air pressure']}.get(name,CAUSES))
    dur=round(rng.uniform(7,44) * (1.12 if name=='Filler 2' and i<4 else 1),1)
    c.execute('insert into events(asset,occurred_at,duration_min,cause,action,source,reviewed,shift) values(?,?,?,?,?,?,1,?)',(name,(now-timedelta(days=age,hours=rng.randint(0,8))).isoformat(timespec='minutes'),dur,rng.choice(cause),'Checked, adjusted and returned to service','Demo history',rng.choice(['A','B','C'])))
  c.execute("insert into orders(asset,title,priority,owner,due,status,created,rationale) values(?,?,?,?,?,?,?,?)",('Filler 2','Inspect cap-feed escapement and star-wheel timing','Urgent','R. Kulkarni',(now+timedelta(hours=3)).isoformat(timespec='minutes'),'Proposed',now.isoformat(timespec='minutes'),'Repeat cap-feed / bottle-starwheel stops in the last 7 days; schedule inspection at next safe changeover. Verify with operator before work.'))
  c.execute("insert into activity(message,created) values(?,?)",('AdaptTwin demo workspace initialised — fixture data is synthetic.',now.isoformat(timespec='minutes')))
 c.commit(); c.close()

def data_quality(c):
 total=c.execute('select count(*) from events').fetchone()[0]
 bad=c.execute("select count(*) from events where asset not in (select id from assets) or duration_min<=0 or occurred_at=''").fetchone()[0]
 pending=c.execute('select count(*) from events where reviewed=0').fetchone()[0]
 return {'rows':total,'complete_pct':round(100*(total-bad)/total) if total else 100,'flagged':bad,'needs_review':pending,'checks':['Asset ID exists','Event time present','Duration is positive','Cause and action recorded'],'note':'Completeness checks required fields only; they do not establish measurement accuracy.'}

def dashboard(c):
 events=[dict(r) for r in c.execute('select * from events order by occurred_at desc')]
 assets=[dict(r) for r in c.execute('select * from assets')]
 now=datetime.now(); results=[]
 for a in assets:
  hist=[e for e in events if e['asset']==a['id']]; recent=[e for e in hist if (now-datetime.fromisoformat(e['occurred_at'])).days<=30]
  week=[e for e in hist if (now-datetime.fromisoformat(e['occurred_at'])).days<=7]
  # transparent triage index; deliberately not a learned probability
  score=min(96, 12+len(week)*11 + (12 if len(recent)>=6 else 0) + (8 if recent and sum(e['duration_min'] for e in recent[-3:])/min(3,len(recent))>25 else 0))
  conf='Low' if len(hist)<5 else ('Medium' if len(hist)<10 else 'High')
  level='High' if score>= sixty else 'Watch' if score>=42 else 'Stable'
  reasons=[]
  if week: reasons.append(f'{len(week)} stoppage'+('s' if len(week)!=1 else '')+' in 7 days')
  if len(recent)>=6: reasons.append('repeat events in 30-day window')
  if recent and sum(e['duration_min'] for e in recent[-3:])/min(3,len(recent))>25: reasons.append('recent repairs taking longer')
  if not reasons: reasons=['No repeat-stop pattern in available log']
  results.append({**a,'events_7d':len(week),'events_30d':len(recent),'downtime_30d':round(sum(e['duration_min'] for e in recent)), 'score':score,'level':level,'confidence':conf,'reasons':reasons[:3], 'last_seen':hist[0]['occurred_at'] if hist else None})
 orders=[dict(r) for r in c.execute("select * from orders where status not in ('Closed','Rejected') order by case priority when 'Urgent' then 0 when 'High' then 1 else 2 end, due")]
 total_down=sum(x['duration_min'] for x in events if (now-datetime.fromisoformat(x['occurred_at'])).days<=7)
 causes={}
 for e in events:
  if (now-datetime.fromisoformat(e['occurred_at'])).days<=30: causes[e['cause']]=causes.get(e['cause'],0)+e['duration_min']
 pareto=sorted([{'cause':k,'minutes':round(v)} for k,v in causes.items()],key=lambda x:-x['minutes'])[:6]
 return {'assets':results,'orders':orders,'events':events[:30],'quality':data_quality(c),'pareto':pareto,'summary':{'assets':len(assets),'high':sum(x['level']=='High' for x in results),'open_orders':len(orders),'downtime_7d':round(total_down),'oee':84.6,'availability':91.2,'performance':94.1,'quality_rate':98.6,'cost_per_min':180},'activity':[dict(r) for r in c.execute('select * from activity order by id desc limit 8')]}
sixty=60

def add_activity(c,msg): c.execute('insert into activity(message,created) values(?,?)',(msg,datetime.now().isoformat(timespec='minutes')))

class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT/'static'),**kwargs)
 def send_json(self,obj,status=200):
  b=json.dumps(obj).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(b)
 def read_body(self): return json.loads(self.rfile.read(int(self.headers.get('Content-Length',0)) or 0))
 def do_GET(self):
  path=urlparse(self.path).path
  if path=='/api/dashboard':
   c=connect(); out=dashboard(c); c.close(); return self.send_json(out)
  if path=='/api/health': return self.send_json({'ok':True,'service':'AdaptTwin local demo','database':'SQLite'})
  return super().do_GET()
 def do_POST(self):
  path=urlparse(self.path).path; c=connect()
  try:
   body=self.read_body()
   if path=='/api/orders':
    asset=body.get('asset'); title=body.get('title','').strip()
    if not c.execute('select 1 from assets where id=?',(asset,)).fetchone() or not title: return self.send_json({'error':'Select a valid asset and enter a work description.'},400)
    due=body.get('due') or (datetime.now()+timedelta(hours=8)).isoformat(timespec='minutes')
    c.execute('insert into orders(asset,title,priority,owner,due,status,created,rationale) values(?,?,?,?,?,?,?,?)',(asset,title,body.get('priority','Routine'),body.get('owner','Unassigned'),due,'Proposed',datetime.now().isoformat(timespec='minutes'),body.get('rationale','Supervisor-created maintenance task.')))
    oid=c.execute('select last_insert_rowid()').fetchone()[0]; add_activity(c,f'Work order #{oid} proposed for {asset}.'); c.commit(); return self.send_json({'id':oid,'ok':True},201)
   if path.startswith('/api/orders/'):
    oid=int(path.split('/')[-1]); action=body.get('action'); row=c.execute('select * from orders where id=?',(oid,)).fetchone()
    if not row: return self.send_json({'error':'Work order not found.'},404)
    if action=='feedback':
     outcome=body.get('outcome',''); c.execute('insert into feedback(order_id,outcome,note,created) values(?,?,?,?)',(oid,outcome,body.get('note',''),datetime.now().isoformat(timespec='minutes'))); add_activity(c,f'Outcome recorded for work order #{oid}: {outcome}.')
    else:
     statuses={'approve':'Approved','start':'In progress','close':'Closed','reject':'Rejected'}
     if action not in statuses: return self.send_json({'error':'Unknown workflow action.'},400)
     c.execute('update orders set status=? where id=?',(statuses[action],oid)); add_activity(c,f'Work order #{oid} {statuses[action].lower()} by supervisor.')
    c.commit(); return self.send_json({'ok':True})
   if path=='/api/events':
    required=['asset','occurred_at','duration_min','cause']
    if any(not str(body.get(k,'')).strip() for k in required): return self.send_json({'error':'Asset, time, duration and stop cause are required.'},400)
    if not c.execute('select 1 from assets where id=?',(body['asset'],)).fetchone(): return self.send_json({'error':'Unknown asset. Add it to the asset register first.'},400)
    try: duration=float(body['duration_min'])
    except: return self.send_json({'error':'Duration must be numeric.'},400)
    if duration<=0: return self.send_json({'error':'Duration must be greater than zero.'},400)
    c.execute('insert into events(asset,occurred_at,duration_min,cause,action,source,reviewed,shift) values(?,?,?,?,?,?,0,?)',(body['asset'],body['occurred_at'],duration,body['cause'],body.get('action',''),body.get('source','Manual entry'),'A'))
    add_activity(c,f'New breakdown entry submitted for review: {body["asset"]} — {body["cause"]}.'); c.commit(); return self.send_json({'ok':True,'id':c.execute('select last_insert_rowid()').fetchone()[0]},201)
   if path=='/api/review':
    eid=int(body.get('id',0)); c.execute('update events set asset=?,occurred_at=?,duration_min=?,cause=?,action=?,reviewed=1 where id=?',(body['asset'],body['occurred_at'],float(body['duration_min']),body['cause'],body.get('action',''),eid)); add_activity(c,f'Event #{eid} reviewed and accepted.'); c.commit(); return self.send_json({'ok':True})
   if path=='/api/import':
    rows=body.get('rows',[]); imported=0; rejected=[]
    for i,r in enumerate(rows):
     try:
      if not c.execute('select 1 from assets where id=?',(r['asset'],)).fetchone(): raise ValueError('Unknown asset')
      d=float(r['duration_min']); datetime.fromisoformat(r['occurred_at'].replace('Z','+00:00'))
      if d<=0: raise ValueError('Duration must be positive')
      c.execute('insert into events(asset,occurred_at,duration_min,cause,action,source,reviewed,shift) values(?,?,?,?,?,?,0,?)',(r['asset'],r['occurred_at'],d,r.get('cause',''),r.get('action',''), 'CSV import',r.get('shift','A'))); imported+=1
     except Exception as e: rejected.append({'row':i+2,'reason':str(e)})
    add_activity(c,f'CSV import: {imported} rows accepted into review; {len(rejected)} rejected.'); c.commit(); return self.send_json({'imported':imported,'rejected':rejected})
   return self.send_json({'error':'Not found'},404)
  except Exception as e:
   return self.send_json({'error':str(e)},400)
  finally: c.close()
 def do_OPTIONS(self): self.send_response(204); self.send_header('Access-Control-Allow-Origin','*'); self.send_header('Access-Control-Allow-Headers','Content-Type'); self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS'); self.end_headers()

def main():
 init_db(); host=os.environ.get('HOST','0.0.0.0'); port=int(os.environ.get('PORT','8000')); print(f'AdaptTwin running at http://{host}:{port}'); ThreadingHTTPServer((host,port),Handler).serve_forever()
if __name__=='__main__': main()
