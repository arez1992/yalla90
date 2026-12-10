"""Create a synthetic test cache. Arguments: snapshot JSON path and new cache path."""
import json, pathlib, sqlite3, sys, zlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from match_data import SCHEMA, cache_key, stamp
d=json.load(open(sys.argv[1]))
m=next(m for m in d['past'] if str(m['id'])=='1635749')
teams=[int(m['hk']),int(m['ak'])]
p=pathlib.Path(sys.argv[2])
p.touch(mode=0o600,exist_ok=False)
params={'fixture':m['id']}
def store(c,endpoint,params,rows):
 c.execute('INSERT OR REPLACE INTO responses VALUES(?,?,?)',(cache_key(endpoint,params),stamp(),zlib.compress(json.dumps(rows).encode())))
with sqlite3.connect(p) as c:
 c.executescript(SCHEMA)
 store(c,'fixtures',{'id':m['id']},[{'fixture':{'id':m['id'],'venue':{'name':'Test Stadium'},'referee':'Test Referee'},'league':{'id':int(m['league']),'season':2025},'teams':{'home':{'id':teams[0]},'away':{'id':teams[1]}},'score':{'halftime':{'home':0,'away':0}}}])
 store(c,'fixtures/statistics',params,[{'team':{'id':t},'statistics':[{'type':'Expected Goals','value':f'{i}.25'}]} for i,t in enumerate(teams)])
 store(c,'fixtures/events',params,[{'team':{'id':teams[0]},'time':{'elapsed':25},'type':'Goal','player':{'name':'Test Scorer'}}])
 players=[{'player':{'id':i,'grid':g,'name':'Test Player '+str(i),'number':i+1}} for i,g in enumerate(['1:1','2:1','2:2','2:3','2:4','3:1','3:2','3:3','3:4','4:1','4:2'])]
 store(c,'fixtures/lineups',params,[{'team':{'id':t,'name':'Test Team'},'formation':'4-4-2','startXI':players} for t in teams])
 store(c,'standings',{'league':m['league'],'season':2025},[{'league':{'id':int(m['league']),'season':2025,'standings':[[{'rank':i+1,'team':{'id':t,'name':'Test Team'},'all':{'played':4,'win':2,'draw':1,'lose':1,'goals':{'for':6,'against':3}},'points':7} for i,t in enumerate(teams)]]}}])
