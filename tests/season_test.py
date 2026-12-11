import json,sys,os
sys.path.insert(0,'/home/claude/nba-sim')
from sim.season import Season
L=json.load(open('/home/claude/nba-sim/data/league.json')); ok=[]
def T(n,c,i=''): ok.append(c); print(('PASS ' if c else 'FAIL ')+n+('  '+i if i else ''))
a=Season(L,seed=3); b=Season(L,seed=3)
cnt={t:0 for t in L['teams']}
for d in a.sched:
    for h,aw in d: cnt[h]+=1; cnt[aw]+=1
T('H every team has exactly 82 scheduled games',set(cnt.values())=={82},str(sorted(set(cnt.values()))))
a.advance_to_end(); b.advance_to_end()
T('I 1230 games played; wins == losses league-wide',len(a.log)==1230 and sum(r['w'] for r in a.rec.values())==sum(r['l'] for r in a.rec.values())==1230)
T('J every team 82 GP',all(r['w']+r['l']==82 for r in a.rec.values()))
T('K season deterministic for a seed',a.rec==b.rec and a.log==b.log)
tp=sum(s['pts'] for s in a.pst.values()); T('L player points == team points for season',tp==sum(r['pf'] for r in a.rec.values()),str(tp))
A=a.awards()
T('M All-NBA/All-Defense/All-Rookie have 3 teams of 5, no duplicate players',all(len(A[k])==3 and all(len(t)==5 for t in A[k]) and len({x['pid'] for t in A[k] for x in t})==15 for k in ('All-NBA','All-Defense','All-Rookie')))
T('N rookies only on rookie lists',all(L['players'][x['pid']]['rookie'] for k in ('ROY','All-Rookie') for t in (A[k] if k=='All-Rookie' else [A[k]]) for x in t))
T('O injuries persisted across games',len(a.injlog)>50,'%d injuries logged'%len(a.injlog))
s=Season(L,seed=3); g=s.start_live(); T('P live game for my team created, other games that day simulated',g is not None and s.live is not None and s.gid>=1)
s.finish_live(); T('Q live game recorded on finish',s.rec['ATL']['w']+s.rec['ATL']['l']==1)
# ---- postseason
b2=Season(L,seed=21); b2.advance_to_end(); T('R regular season end starts the play-in',b2.phase=='playin' and len(b2.playin['games'])==4)
b2.po_step('day'); T('S play-in stage 2 created (2 finals)',b2.playin['stage']==2 and len(b2.playin['games'])==6)
b2.po_step('day'); T('T playoffs have 8 series (16 teams) in round 1',b2.phase=='playoffs' and len([x for x in b2.series if x['round']==1])==8 and len({t for x in b2.series for t in (x['hi'],x['lo'])})==16)
b2.po_step('end')
ser=b2.series
T('U every series won 4-x with <=7 games',all(x['done'] and max(x['wins'].values())==4 and min(x['wins'].values())<=3 and len(x['games'])<=7 for x in ser))
T('V 15 series, champion + Finals MVP from champion',len(ser)==15 and b2.phase=='done' and b2.champion and b2.finals_mvp and b2.finals_mvp['team']==b2.champion)
T('W playoff player points == playoff game points',sum(v['pts'] for v in b2.pst_po.values())==sum(r[3]+r[4] for r in b2.po_log),str(len(b2.po_log)))
T('X home court 2-2-1-1-1',all(g['home']==(x['hi'] if g['n'] in (1,2,5,7) else x['lo']) for x in ser for g in x['games']))
s3=Season(L,seed=21); s3.advance_to_end(); s3.po_step('day'); s3.po_step('day'); g=s3.start_live()
T('Y live playoff game for my team',g is not None and s3.live and s3.live.get('item') is not None and g.opts.get('playoffs'))
n0=s3.po_games; s3.finish_live(); T('Z live playoff game recorded',s3.po_games>n0)
print('ALL PASS' if all(ok) else 'SOME FAIL')
