import json,sys,random,hashlib
sys.path.insert(0,'/home/claude/nba-sim')
from sim.engine import Game
from sim.props import PropBook, val
L=json.load(open('/home/claude/nba-sim/data/league.json')); res=[]
def T(n,ok,info=''): res.append(ok); print(('PASS ' if ok else 'FAIL ')+n+('  '+info if info else ''))
ab=list(L['teams']); rng=random.Random(5)
# A reconciliation over 1000 games
bad=0; ot=fo=inj=pf6=0
for i in range(1000):
    h,a=rng.sample(ab,2); g=Game(L,h,a,seed=i); g.sim_all(); v=g.validate()
    bad+=bool(v); ot+=g.q>4; fo+=any(p.dq for t in g.sides.values() for p in t.roster); inj+=bool(g.injured)
T('A box score/PBP reconciliation, 1000 games',bad==0,'%d problems'%bad)
T('B seed determinism',hashlib.md5(json.dumps(Game(L,'ATL','BOS',seed=9).sim_all().events,sort_keys=True).encode()).hexdigest()==hashlib.md5(json.dumps(Game(L,'ATL','BOS',seed=9).sim_all().events,sort_keys=True).encode()).hexdigest())
T('C different seeds differ',len({tuple(Game(L,'ATL','BOS',seed=k).sim_all().score.values()) for k in range(20)})>10)
T('D Hawks are the re-badged Suns roster',L['teams']['ATL']['name']=='Atlanta Hawks' and 'ATL_nasirtolbert' in L['players'] and 'PHX' in L['teams'])
T('E rare events occur (OT, foul-outs, injuries) in 1000 games',ot>0 and fo>0 and inj>0,'OT %d, foul-outs in %d games, injury games %d'%(ot,fo,inj))
# F quick sim == live sim on same engine: stepping possession-by-possession equals sim_all
g1=Game(L,'ATL','BOS',seed=77); g1.sim_all(); g2=Game(L,'ATL','BOS',seed=77)
while not g2.over: g2.step()
T('F step-by-step equals quick sim (same engine/seed)',g1.score==g2.score and len(g1.events)==len(g2.events))
# G props calibration: pregame over rate vs fresh games
pb=PropBook(L,'ATL','BOS',n=150,seed=3); rows=pb.pregame(); lines={(r['pid'],p['stat']):(p['line'],p['p_over']) for r in rows for p in r['props'] if p['line'] is not None and p['stat'] in('pts','reb','ast','tpm')}
hit=tot=0; pred=0.0
for i in range(120):
    g=Game(L,'ATL','BOS',seed=900000+i); g.sim_all()
    for tm in g.sides.values():
        for p in tm.roster:
            for st in('pts','reb','ast','tpm'):
                k=(p.id,st)
                if k in lines: L_,po=lines[k]; hit+=val(g.pstat(p),st)>L_; pred+=po; tot+=1
T('G prop over-rate matches predicted probability (out-of-sample)',abs(hit/tot-pred/tot)<.03,'actual %.3f vs predicted %.3f over %d props'%(hit/tot,pred/tot,tot))
print('ALL PASS' if all(res) else 'SOME FAIL')
