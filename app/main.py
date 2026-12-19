from __future__ import annotations
import os, sqlite3, json, random, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import networkx as nx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv('NEXUS_DATA_DIR', str(BASE.parent)))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB = DATA_DIR / 'nexus_fin06.db'
app = FastAPI(title='NEXUS FIN06', version='2.4.0', description='Synthetic cross-bank financial network intelligence demo')
app.mount('/static', StaticFiles(directory=BASE / 'static'), name='static')

BANKS = ['Aster Bank', 'Meridian Bank', 'Northstar Bank', 'Crescent Bank']
MERCHANTS = ['Metro Supplies', 'Bluebird Retail', 'Harbor Logistics', 'Cedar Digital', 'Orchid Foods']

def connect():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, bank TEXT, holder TEXT, account_type TEXT, risk_label TEXT DEFAULT 'Normal');
        CREATE TABLE IF NOT EXISTS transactions(id TEXT PRIMARY KEY, source TEXT, target TEXT, amount REAL, ts TEXT, channel TEXT, merchant TEXT, scenario TEXT);
        CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY, title TEXT, severity TEXT, score INTEGER, summary TEXT, evidence TEXT, status TEXT DEFAULT 'Open', created_at TEXT);
        CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, alert_id TEXT, title TEXT, owner TEXT, status TEXT, notes TEXT, created_at TEXT);
        ''')
        count = c.execute('SELECT COUNT(*) n FROM accounts').fetchone()['n']
        if count == 0: seed(c)

def seed(c):
    rng = random.Random(24)
    names = ['A. Kumar','R. Shah','M. Iyer','S. Das','K. Nair','P. Rao','D. Thomas','J. Mehta','L. Fernandes','N. Roy','V. Menon','T. Singh','I. Joseph','B. Patel','C. Reddy','F. Khan']
    for i,n in enumerate(names):
        c.execute('INSERT INTO accounts VALUES(?,?,?,?,?)',(f'AC{i+1:03}',BANKS[i%4],n,'Individual' if i not in (3,8,12) else 'Business','Review' if i in (4,7,11) else 'Normal'))
    now=datetime.now(timezone.utc)
    def tx(src,dst,amt,mins,merchant=None,scenario='baseline'):
        c.execute('INSERT INTO transactions VALUES(?,?,?,?,?,?,?,?)',(f'TX{uuid.uuid4().hex[:8].upper()}',src,dst,amt,(now-timedelta(minutes=mins)).isoformat(),'UPI' if mins%2 else 'IMPS',merchant,scenario))
    # Normal commerce activity
    for _ in range(55):
        a=f'AC{rng.randint(1,16):03}'; b=f'AC{rng.randint(1,16):03}'
        if a!=b: tx(a,b,round(rng.uniform(350,18000),2),rng.randint(5,4000),rng.choice(MERCHANTS))
    # A synthetic layering chain with splitting and convergence
    tx('AC001','AC005',92000,14,None,'layered_demo'); tx('AC001','AC008',87000,13,None,'layered_demo')
    tx('AC005','AC009',89000,10,None,'layered_demo'); tx('AC008','AC009',84000,9,None,'layered_demo')
    tx('AC009','AC012',168000,5,None,'layered_demo'); tx('AC012','AC015',161000,2,None,'layered_demo')
    # Merchant activity with higher volume but broad counterparties (legitimate context)
    for i in range(1,13): tx(f'AC{i:03}', 'AC016', round(rng.uniform(1200,9500),2), rng.randint(20,1500), 'Metro Supplies','merchant_demo')
    c.commit()

def rows(sql,args=()):
    with connect() as c: return [dict(r) for r in c.execute(sql,args).fetchall()]

def graph_data():
    acc=rows('SELECT * FROM accounts'); txs=rows('SELECT * FROM transactions ORDER BY ts DESC LIMIT 250')
    nodes=[{'id':a['id'],'label':a['id'],'holder':a['holder'],'bank':a['bank'],'type':a['account_type'],'risk':a['risk_label']} for a in acc]
    edges=[{'id':t['id'],'source':t['source'],'target':t['target'],'amount':t['amount'],'channel':t['channel'],'ts':t['ts']} for t in txs]
    return nodes,edges

def analyse():
    nodes,edges=graph_data(); G=nx.DiGraph()
    for n in nodes: G.add_node(n['id'],**n)
    for e in edges: G.add_edge(e['source'],e['target'],weight=e['amount'],tx=e['id'])
    findings=[]
    for n in G.nodes:
        out=list(G.out_edges(n,data=True)); inc=list(G.in_edges(n,data=True))
        out_sum=sum(d['weight'] for _,_,d in out); in_sum=sum(d['weight'] for _,_,d in inc)
        # Fan-out / rapid onward movement
        if len(out)>=3 and out_sum>=50000:
            findings.append((n, min(96,55+len(out)*5+int(out_sum/50000)), 'Fan-out activity', f'{n} sent {len(out)} outgoing transfers totalling ₹{out_sum:,.0f}.'))
        if len(inc)>=2 and out and out_sum>=0.72*max(in_sum,1):
            findings.append((n, min(98,62+len(inc)*5), 'Potential convergence and onward movement', f'{n} received funds from {len(inc)} counterparties and subsequently moved ₹{out_sum:,.0f}.'))
    # Short-hop connected components / high-value paths
    for src,dst,data in G.edges(data=True):
        if data['weight']>=80000 and G.out_degree(dst)>=1:
            findings.append((dst,78,'High-value onward transfer',f'A transfer of ₹{data["weight"]:,.0f} was followed by onward movement from {dst}.'))
    # MerchantShield: high volume alone is not a finding; look for narrow counterparties + refund-like context absent in demo.
    merchant_txs=rows("SELECT merchant, COUNT(*) n, COUNT(DISTINCT source) counterparties, SUM(amount) total FROM transactions WHERE merchant IS NOT NULL GROUP BY merchant")
    for m in merchant_txs:
        if m['n']>=8 and m['counterparties']<=2 and m['total']>50000:
            findings.append((m['merchant'],66,'Concentrated merchant counterparties',f'{m["merchant"]} has {m["n"]} transactions but only {m["counterparties"]} distinct counterparties. Volume is not used as a standalone trigger.'))
    # de-duplicate and persist new alerts by title + summary
    seen=set()
    for subject,score,title,summary in sorted(findings,key=lambda x:x[1],reverse=True):
        key=(subject,title)
        if key in seen: continue
        seen.add(key)
        severity='Critical' if score>=90 else 'High' if score>=75 else 'Medium'
        aid='AL-'+uuid.uuid4().hex[:7].upper()
        evidence={'subject':subject,'score_components':['network topology','transfer value','counterparty context'],'method':'Explainable heuristic'}
        with connect() as c:
            exists=c.execute('SELECT id FROM alerts WHERE title=? AND summary=? AND status!=\'Closed\'',(title,summary)).fetchone()
            if not exists: c.execute('INSERT INTO alerts VALUES(?,?,?,?,?,?,?,?)',(aid,title,severity,score,summary,json.dumps(evidence),'Open',datetime.now(timezone.utc).isoformat()))
    return len(findings)

@app.on_event('startup')
def startup():
    init_db()
    analyse()

@app.get('/',response_class=HTMLResponse)
def home(): return (BASE/'static'/'index.html').read_text(encoding='utf-8')

@app.get('/api/health')
def health(): return {'status':'ok','product':'NEXUS FIN06','data_mode':'synthetic demonstration data','version':'2.4.0'}

@app.get('/api/dashboard')
def dashboard():
    a=rows('SELECT COUNT(*) n FROM accounts')[0]['n']; t=rows('SELECT COUNT(*) n FROM transactions')[0]['n']; al=rows("SELECT COUNT(*) n FROM alerts WHERE status='Open'")[0]['n']; cases=rows("SELECT COUNT(*) n FROM cases WHERE status!='Closed'")[0]['n']
    risk=rows('SELECT severity,COUNT(*) count FROM alerts GROUP BY severity')
    recent=rows('SELECT * FROM alerts ORDER BY created_at DESC LIMIT 5')
    volume=rows("SELECT substr(ts,1,10) day, SUM(amount) amount, COUNT(*) count FROM transactions GROUP BY day ORDER BY day DESC LIMIT 7")
    return {'accounts':a,'transactions':t,'open_alerts':al,'active_cases':cases,'risk':risk,'recent_alerts':recent,'volume':list(reversed(volume)),'label':'Synthetic demonstration environment'}

@app.get('/api/alerts')
def alerts(status:Optional[str]=None):
    if status and status!='All': return rows('SELECT * FROM alerts WHERE status=? ORDER BY score DESC',(status,))
    return rows('SELECT * FROM alerts ORDER BY score DESC, created_at DESC')

@app.patch('/api/alerts/{alert_id}')
def update_alert(alert_id:str,payload:dict):
    status=payload.get('status')
    if status not in ['Open','Investigating','Escalated','Closed']: raise HTTPException(400,'Invalid alert status')
    with connect() as c:
        cur=c.execute('UPDATE alerts SET status=? WHERE id=?',(status,alert_id))
        if cur.rowcount==0: raise HTTPException(404,'Alert not found')
    return {'updated':True,'id':alert_id,'status':status}

@app.get('/api/transactions')
def transactions(q:Optional[str]=None):
    base='SELECT t.*,s.bank source_bank,s.holder source_holder,d.bank target_bank,d.holder target_holder FROM transactions t LEFT JOIN accounts s ON s.id=t.source LEFT JOIN accounts d ON d.id=t.target'
    if q: return rows(base+' WHERE t.id LIKE ? OR t.source LIKE ? OR t.target LIKE ? OR t.merchant LIKE ? ORDER BY t.ts DESC LIMIT 150',(f'%{q}%',)*4)
    return rows(base+' ORDER BY t.ts DESC LIMIT 150')

@app.get('/api/accounts')
def accounts(q:Optional[str]=None):
    if q: return rows('SELECT * FROM accounts WHERE id LIKE ? OR holder LIKE ? OR bank LIKE ? ORDER BY id',(f'%{q}%',)*3)
    return rows('SELECT * FROM accounts ORDER BY id')

@app.get('/api/graph')
def graph():
    n,e=graph_data(); return {'nodes':n,'edges':e}

@app.get('/api/trace/{account_id}')
def trace_account(account_id:str, direction:str='both', max_hops:int=4):
    if direction not in ['in','out','both']: raise HTTPException(400,'direction must be in, out or both')
    if max_hops<1 or max_hops>6: raise HTTPException(400,'max_hops must be between 1 and 6')
    nodes,edges=graph_data(); G=nx.DiGraph()
    for n in nodes: G.add_node(n['id'],**n)
    for e in edges: G.add_edge(e['source'],e['target'],**e)
    if account_id not in G: raise HTTPException(404,'Account not found')
    paths=[]
    for mode,graph in ([('out',G)] if direction=='out' else [('in',G.reverse(copy=False))] if direction=='in' else [('out',G),('in',G.reverse(copy=False))]):
        for target in graph.nodes:
            if target==account_id: continue
            try:
                for path in nx.all_simple_paths(graph,account_id,target,cutoff=max_hops):
                    if len(path)>1 and len(paths)<100:
                        oriented=path if mode=='out' else list(reversed(path))
                        legs=[]
                        for a,b in zip(oriented,oriented[1:]):
                            e=G.get_edge_data(a,b) or {}
                            legs.append({'source':a,'target':b,'amount':e.get('amount',0),'transaction_id':e.get('id','')})
                        paths.append({'direction':mode,'accounts':oriented,'legs':legs,'hops':len(legs)})
            except nx.NetworkXNoPath: pass
            if len(paths)>=100: break
    return {'account_id':account_id,'direction':direction,'max_hops':max_hops,'paths':paths[:100],'path_count':len(paths[:100])}

@app.get('/api/alerts/{alert_id}')
def alert_detail(alert_id:str):
    a=rows('SELECT * FROM alerts WHERE id=?',(alert_id,))
    if not a: raise HTTPException(404,'Alert not found')
    return a[0]

class ScenarioRequest(BaseModel):
    kind:str=Field(default='layering',pattern='^(layering|fanout|convergence|merchant)$')
    intensity:int=Field(default=5,ge=2,le=10)

@app.post('/api/scenarios/generate')
def generate_scenario(req:ScenarioRequest):
    rng=random.Random(); now=datetime.now(timezone.utc); created=[]
    with connect() as c:
        # add deterministic-style new accounts per scenario, bounded by current account pool
        ids=[r['id'] for r in c.execute('SELECT id FROM accounts').fetchall()]
        for i in range(req.intensity):
            aid=f'SYN{uuid.uuid4().hex[:5].upper()}'
            c.execute('INSERT INTO accounts VALUES(?,?,?,?,?)',(aid,rng.choice(BANKS),f'Synthetic Entity {i+1}','Individual','Scenario'))
            ids.append(aid); created.append(aid)
        def add(s,d,amount,mins,merchant=None):
            tid='TX'+uuid.uuid4().hex[:8].upper(); c.execute('INSERT INTO transactions VALUES(?,?,?,?,?,?,?,?)',(tid,s,d,amount,(now-timedelta(minutes=mins)).isoformat(),'IMPS',merchant,req.kind));
        if req.kind=='layering':
            start=rng.choice(ids[:16]); chain=created
            add(start,chain[0],rng.randint(70000,130000),req.intensity*3)
            for i in range(len(chain)-1): add(chain[i],chain[i+1],rng.randint(60000,120000),max(1,(len(chain)-i)*2))
            add(chain[-1],rng.choice(ids[:16]),rng.randint(55000,110000),1)
        elif req.kind=='fanout':
            hub=created[0]
            for i in range(1,len(created)): add(hub,created[i],rng.randint(12000,42000),i*2)
        elif req.kind=='convergence':
            hub=created[-1]
            for i in range(len(created)-1): add(created[i],hub,rng.randint(15000,45000),i*2+1)
            add(hub,ids[0],rng.randint(70000,130000),1)
        else:
            merchant='New Horizon Digital';
            for i in range(req.intensity*2): add(rng.choice(ids[:16]),created[0],rng.randint(1000,8000),i*3,merchant)
        c.commit()
    return {'created_accounts':created,'scenario':req.kind,'transactions_added':req.intensity if req.kind!='merchant' else req.intensity*2,'message':'Synthetic scenario generated. Run detection to evaluate it.'}

@app.post('/api/detection/run')
def run_detection():
    count=analyse(); return {'status':'complete','candidate_findings':count,'alerts':len(rows('SELECT id FROM alerts')),'message':'Explainable network and merchant heuristics evaluated the current synthetic dataset.'}

@app.post('/api/cases/from-alert/{alert_id}')
def create_case(alert_id:str):
    a=rows('SELECT * FROM alerts WHERE id=?',(alert_id,))
    if not a: raise HTTPException(404,'Alert not found')
    cid='CASE-'+uuid.uuid4().hex[:6].upper()
    with connect() as c:
        c.execute('INSERT INTO cases VALUES(?,?,?,?,?,?,?)',(cid,alert_id,a[0]['title'],'Unassigned','Open','Created from alert.',datetime.now(timezone.utc).isoformat()))
        c.execute("UPDATE alerts SET status='Investigating' WHERE id=?",(alert_id,))
    return {'id':cid,'status':'Open'}

@app.get('/api/cases')
def cases(): return rows('SELECT c.*,a.severity,a.score,a.summary FROM cases c LEFT JOIN alerts a ON a.id=c.alert_id ORDER BY c.created_at DESC')

@app.patch('/api/cases/{case_id}')
def update_case(case_id:str,payload:dict):
    status=payload.get('status')
    if status not in ['Open','In Review','Escalated','Closed']: raise HTTPException(400,'Invalid case status')
    with connect() as c:
        cur=c.execute('UPDATE cases SET status=? WHERE id=?',(status,case_id))
        if cur.rowcount==0: raise HTTPException(404,'Case not found')
    return {'updated':True,'id':case_id,'status':status}

@app.get('/api/analytics')
def analytics():
    tx=rows('SELECT amount,ts,source,target FROM transactions'); G=nx.DiGraph()
    for t in tx: G.add_edge(t['source'],t['target'],weight=t['amount'])
    return {'nodes':G.number_of_nodes(),'edges':G.number_of_edges(),'density':round(nx.density(G),4) if G.number_of_nodes()>1 else 0,'components':nx.number_weakly_connected_components(G) if G.number_of_nodes() else 0,'total_value':round(sum(t['amount'] for t in tx),2),'avg_ticket':round(sum(t['amount'] for t in tx)/len(tx),2) if tx else 0,'top_hubs':sorted([{'account':n,'in':G.in_degree(n),'out':G.out_degree(n)} for n in G.nodes],key=lambda x:x['in']+x['out'],reverse=True)[:5]}
