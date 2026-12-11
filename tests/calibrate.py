import json,sys,random,statistics as S,time
sys.path.insert(0,'/home/claude/nba-sim')
from sim.engine import Game
L=json.load(open('/home/claude/nba-sim/data/league.json'))
def run(n,seed0=1000):
    ab=list(L['teams']); rng=random.Random(seed0)
    A={}; bad=0; t0=time.time(); ot=0
    def add(k,v): A.setdefault(k,[]).append(v)
    for i in range(n):
        h,a=rng.sample(ab,2); g=Game(L,h,a,seed=seed0+i); g.sim_all()
        v=g.validate()
        if v: bad+=1; print('BAD',h,a,seed0+i,v[:3])
        T=g.team_totals(); ot+= g.q>4
        for s in 'HA':
            t=T[s]; o=T['A' if s=='H' else 'H']
            poss=.5*((t['fga']+.44*t['fta']-t['orb']+t['tov'])+(o['fga']+.44*o['fta']-o['orb']+o['tov']))
            add('pts',t['score']); add('fga',t['fga']); add('fg%',t['fgm']/t['fga']); add('3pa',t['tpa']); add('3p%',t['tpm']/max(1,t['tpa']))
            add('fta',t['fta']); add('ft%',t['ftm']/max(1,t['fta'])); add('orb',t['orb']); add('drb',t['drb']); add('ast',t['ast']); add('stl',t['stl'])
            add('blk',t['blk']); add('tov',t['tov']); add('pf',t['pf']); add('poss',poss*(48/ (g.q>4 and (48+5*(g.q-4)) or 48)))
        add('margin',abs(g.score['H']-g.score['A'])); add('home',g.score['H']>g.score['A'])
        add('inj',len(g.injured))
    print('games',n,'bad',bad,'OT%%',round(100*ot/n,1),'sec',round(time.time()-t0,1))
    ref=dict(pts=(112,116),**{'fga':(88,92),'fg%':(.46,.48),'3pa':(35,40),'3p%':(.355,.37),'fta':(22,26),'ft%':(.77,.79),'orb':(9.5,11),'drb':(32,35),'ast':(25,27.5),'stl':(7,8),'blk':(4.5,5.5),'tov':(13,15),'pf':(18.5,21),'poss':(98,102),'margin':(10,13),'home':(.54,.60),'inj':(0.05,0.4)})
    for k,v in A.items():
        m=S.mean(v); lo,hi=ref.get(k,(0,0)); print('%-7s %7.3f  ref %s %s'%(k,m,(lo,hi),'OK' if lo<=m<=hi else '<<<'))
if __name__=='__main__': run(int(sys.argv[1]) if len(sys.argv)>1 else 300)
