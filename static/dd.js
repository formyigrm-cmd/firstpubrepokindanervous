/* DailyDraft - a daily-fantasy app that runs on the season simulation. */
(()=>{
const PR={d:null,sub:'player',stat:'all',game:'all',q:'',legs:[],stake:500,msg:''};
const DD={st:null,pos:'PG',picks:{},q:'',sort:['salary',-1],res:null,tab:'draft'};
const SL=['PG','SG','SF','PF','C'];
const $d=s=>document.querySelector('#dd '+s);
const money=n=>(n<0?'-$':'$')+Math.abs(Math.round(n)).toLocaleString();
const short=n=>{const w=n.split(' ');let l=w[w.length-1];if(/^(Jr\.?|Sr\.?|II|III|IV)$/.test(l)&&w.length>1)l=w[w.length-2];return l};
const E=t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const XM=()=>({'X-Mode':(typeof MODE!=='undefined'&&MODE==='gm')?'gm':'season'});
const jget=p=>fetch(p,{headers:XM()}).then(r=>r.json());
const jpost=(p,b)=>fetch(p,{method:'POST',headers:XM(),body:JSON.stringify(b||{})}).then(r=>r.json());
const tc=ab=>{try{const t=(typeof TEAMS!=='undefined'?TEAMS:[]).find(x=>x.abbr===ab);return t?t.color:'#6b5cff'}catch(e){return '#6b5cff'}};
const ini=n=>{const w=n.replace(/\b(Jr\.?|Sr\.?|II|III|IV)$/,'').trim().split(' ');return (w[0][0]+(w.length>1?w[w.length-1][0]:'')).toUpperCase()};
const av=(r,s)=>'<span class="dd-av'+(s?' '+s:'')+'" style="--c:'+tc(r.team)+'">'+ini(r.name)+'</span>';
const ICON={
 slate:'<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18M8 4v5M16 4v5"/></svg>',
 hist:'<svg viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7M3 4v5h5M12 8v5l3 2"/></svg>',
 rules:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/></svg>',
 exit:'<svg viewBox="0 0 24 24"><path d="M10 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5M15 8l4 4-4 4M19 12H9"/></svg>',
 props:'<svg viewBox="0 0 24 24"><path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/><path d="M13 5l3-2 3 2"/></svg>',
 wallet:'<svg viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10h18M16 14.5h2"/></svg>'};
const LOGO='<svg viewBox="0 0 40 40" class="dd-mark"><defs><linearGradient id="ddg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2bff88"/><stop offset="1" stop-color="#00c2ff"/></linearGradient></defs><rect x="2" y="2" width="36" height="36" rx="10" fill="#0d1224" stroke="url(#ddg)" stroke-width="2.5"/><path d="M9 25c4-1 6-5 6-10M20 12c5 0 10 3 11 9M12 31c6 0 12-3 16-8" fill="none" stroke="url(#ddg)" stroke-width="2.6" stroke-linecap="round"/><circle cx="26" cy="14" r="3.2" fill="#2bff88"/></svg>';
window.openDailyDraft=async function(){
  let root=document.getElementById('dd');
  if(!root){root=document.createElement('div');root.id='dd';document.body.appendChild(root)}
  root.classList.remove('hide');document.body.style.overflow='hidden';DD.res=null;DD.tab='draft';await load();
};
function close(){document.getElementById('dd').classList.add('hide');document.body.style.overflow='';if(typeof MODE!=='undefined'&&MODE==='gm'&&window.gmTab)window.gmTab('season');else if(window.loadSeason)window.loadSeason()}
async function load(){
  DD.st=await jget('/api/dd/state');
  const e=DD.st.entry;DD.picks=e&&e.picks?{...e.picks}:{...(DD.picksDraft&&DD.picksDay===DD.st.day?DD.picksDraft:{})};DD.picksDay=DD.st.day;draw();
}
const by=()=>Object.fromEntries((DD.st.slate||[]).map(r=>[r.pid,r]));
const spent=()=>{const b=by();return SL.reduce((a,s)=>a+(DD.picks[s]&&b[DD.picks[s]]?b[DD.picks[s]].salary:0),0)};
function shell(inner){
  const S=DD.st,ok=S&&!S.error;
  const nav=[['draft','slate','Contests'],['props','props','Props'],['hist','hist','History'],['rules','rules','How to play']];
  return '<div class="dd-app"><aside class="dd-rail"><div class="dd-brand">'+LOGO+'</div>'+nav.map(([t,i,l])=>'<button class="dd-ri'+(DD.tab===t?' on':'')+'" data-t="'+t+'">'+ICON[i]+'<span>'+l+'</span></button>').join('')+'<span class="dd-sp"></span><button class="dd-ri" id="ddX" title="Back to season">'+ICON.exit+'<span>Exit</span></button></aside>'
  +'<section class="dd-main"><header class="dd-head"><div class="dd-logo">Daily<b>Draft</b><small>Fantasy Hoops</small></div>'
  +(ok?'<div class="dd-chips"><div class="dd-chip wal">'+ICON.wallet+'<div><small>WALLET</small><b>'+money(S.wallet)+'</b></div></div><div class="dd-chip"><small>CONTESTS</small><b>'+S.record.entries+'</b></div><div class="dd-chip"><small>CASHES</small><b>'+S.record.cashes+'</b></div><div class="dd-chip"><small>NET</small><b class="'+(S.record.profit>=0?'dd-up':'dd-dn')+'">'+(S.record.profit>0?'+':'')+money(S.record.profit)+'</b></div><div class="dd-chip"><small>BEST</small><b>'+S.best+'</b></div></div>':'')
  +'</header><div class="dd-body">'+inner+'</div></section></div>';
}
function draw(){
  const S=DD.st,root=document.getElementById('dd');
  let inner;
  if(!S||S.error)inner='<div class="dd-msg">'+E(S&&S.error||'Start a season first.')+'</div>';
  else if(DD.tab==='rules')inner=rules();else if(DD.tab==='props')inner=propsView();else if(DD.tab==='hist')inner=hist();else if(DD.res)inner=results();else inner=slate();
  root.innerHTML=shell(inner);$d('#ddX').onclick=close;
  root.querySelectorAll('.dd-ri[data-t]').forEach(b=>b.onclick=async()=>{DD.tab=b.dataset.t;if(DD.tab==='props'){await loadProps();return}draw()});
  if(S&&!S.error){
    if(DD.tab==='draft'&&!DD.res)bind();
    if(DD.tab==='props')bindProps();
    if(DD.res&&DD.tab==='draft'){const n=$d('#ddAgain');if(n)n.onclick=async()=>{DD.res=null;await load()};countUp();if(DD.res.prize>0)confetti()}
  }
}
function rules(){const S=DD.st;return '<div class="dd-pad"><div class="dd-hero"><div><div class="dd-k">HOW TO PLAY</div><h1>Draft five. Beat the field.</h1><p>Every regular-season day is a contest. Build a lineup under the cap, simulate the day, climb the leaderboard.</p></div></div>'
 +'<div class="dd-steps">'
 +'<div class="dd-step"><i>1</i><h4>Draft</h4><p>One player at each position (PG, SG, SF, PF, C) from teams playing today, under the <b>'+money(S.cap)+'</b> salary cap. Entry is <b>'+money(S.fee)+'</b>.</p></div>'
 +'<div class="dd-step"><i>2</i><h4>Lock in</h4><p>Lock your lineup, then simulate the day. Your five are scored on what they actually did in the simulated games.</p></div>'
 +'<div class="dd-step"><i>3</i><h4>Get paid</h4><p>You face <b>'+S.cpu+' CPU managers</b>. Top '+S.prizes.length+' finishers cash: '+S.prizes.map((p,i)=>(i+1)+'. '+money(p)).join(' · ')+'.</p></div></div>'
 +'<div class="dd-card"><h3>Scoring</h3><div class="dd-score">'+[['1','Point'],['1.25','Rebound'],['1.5','Assist'],['2','Steal'],['2','Block'],['−0.5','Turnover'],['+0.5','Three-pointer'],['+1.5','Double-double'],['+3','Triple-double']].map(([v,l])=>'<div><b>'+v+'</b><span>'+l+'</span></div>').join('')+'</div>'
 +'<p class="dd-muted">A player who does not play scores 0. Salaries track each player\'s projection (baseline blended with season so far), so stars cost more and bench players are cheap. Injured players and teams that are off do not appear. DailyDraft runs on regular-season days and uses its own wallet; it never touches your props bankroll.</p></div></div>'}
function hist(){const H=DD.st.history.slice().reverse();return '<div class="dd-pad"><div class="dd-card"><h3>My contests</h3>'+(H.length?'<table class="dd-tbl"><tr><th>Day</th><th>Score</th><th>Rank</th><th>Prize</th><th>Best possible</th></tr>'+H.map(x=>'<tr><td>'+x.day+'</td><td><b>'+x.score+'</b></td><td>'+x.rank+' / '+(DD.st.cpu+1)+'</td><td>'+(x.prize?'<span class="dd-up">'+money(x.prize)+'</span>':'–')+'</td><td class="dd-muted">'+x.optimal+'</td></tr>').join('')+'</table>':'<div class="dd-empty">No contests yet. Enter your first one from the Contests tab.</div>')+'</div></div>'}
function ring(sp,cap,over){
  const R=46,C=2*Math.PI*R,f=Math.min(1,sp/cap);
  return '<svg viewBox="0 0 120 120" class="dd-ring"><circle cx="60" cy="60" r="'+R+'" class="bg"/><circle cx="60" cy="60" r="'+R+'" class="fg'+(over?' over':'')+'" stroke-dasharray="'+(C*f)+' '+C+'" transform="rotate(-90 60 60)"/><text x="60" y="56" text-anchor="middle" class="t1">'+money(Math.max(0,cap-sp))+'</text><text x="60" y="73" text-anchor="middle" class="t2">'+(over?'OVER CAP':'REMAINING')+'</text></svg>';
}
function slate(){
  const S=DD.st;if(S.regular&&S.slate&&!S.slate.length&&!(S.games||[]).length)return '<div class="dd-pad"><div class="dd-empty big">'+ICON.slate+'<h3>All-Star break</h3><p>There are no games today, so there is no slate. DailyDraft returns when the schedule resumes. Check the All-Star tab on the Season screen for the weekend.</p></div></div>';
  if(!S.regular||!S.slate)return '<div class="dd-pad"><div class="dd-empty big">'+ICON.slate+'<h3>No slate right now</h3><p>DailyDraft runs on regular-season days. The regular season is over.</p></div></div>';
  const locked=S.entry&&S.entry.scored;const sp=spent(),over=sp>S.cap,full=SL.every(s=>DD.picks[s]);const b=by();
  const pool=S.prizes.reduce((a,x)=>a+x,0);
  let h='<div class="dd-pad"><div class="dd-hero slim"><div><div class="dd-k">DAY '+(S.day+1)+' CONTEST</div><h1>Classic · 5-man</h1></div>'
   +'<div class="dd-facts"><div><small>ENTRY</small><b>'+money(S.fee)+'</b></div><div><small>PRIZES</small><b>'+money(pool)+'</b></div><div><small>FIELD</small><b>'+(S.cpu+1)+'</b></div><div><small>CAP</small><b>'+money(S.cap)+'</b></div><div><small>GAMES</small><b>'+S.games.length+'</b></div></div></div>'
   +'<div class="dd-ticker">'+S.games.map(g=>'<span class="dd-game"><i style="--c:'+tc(g.away)+'"></i>'+g.away+'<em>@</em>'+g.home+'<i style="--c:'+tc(g.home)+'"></i></span>').join('')+'</div>';
  h+='<div class="dd-wrap"><div class="dd-card pool"><div class="dd-posbar">'+SL.map(s=>'<button data-p="'+s+'" class="'+(DD.pos===s?'on':'')+(DD.picks[s]?' full':'')+'">'+s+'</button>').join('')+'</div><input class="dd-search" id="ddQ" placeholder="Search player or team" value="'+E(DD.q)+'">';
  let rows=S.slate.filter(r=>r.pos===DD.pos&&(!DD.q||(r.name+r.team+r.opp).toLowerCase().includes(DD.q.toLowerCase())));
  const [k,d]=DD.sort;rows.sort((a,b2)=>{const x=a[k],y=b2[k];if(typeof x==='string')return -d*x.localeCompare(y);return d*((y??-1)-(x??-1))});
  const cur=DD.picks[DD.pos];
  h+='<div class="dd-scroll"><table class="dd-tbl"><tr><th data-c="name">Player</th><th data-c="opp">Matchup</th><th data-c="salary">Salary</th><th data-c="proj">Proj</th><th data-c="avg">Avg</th><th>Last 5</th><th></th></tr>';
  h+=rows.map(r=>{const taken=Object.values(DD.picks).includes(r.pid);const after=sp-(cur?b[cur].salary:0)+r.salary;const lkS=(S.locks||{})[r.home?r.opp+'@'+r.team:r.team+'@'+r.opp]||'pre';const can=!locked&&!taken&&after<=S.cap&&lkS==='pre';const val=r.avg==null?'':(r.avg>=r.proj?'dd-up':'dd-dn');
    return '<tr class="pk '+(cur===r.pid?'sel':'')+'"><td><div class="dd-pl">'+av(r)+'<div><b>'+E(r.name)+'</b><small>'+r.team+(lkS!=='pre'?' · <span class="dd-lk '+lkS+'">'+(lkS==='live'?'LIVE':'FINAL')+'</span>':'')+'</small></div></div></td><td>'+(r.home?'vs ':'@ ')+r.opp+'</td><td class="dd-sal">'+money(r.salary)+'</td><td>'+r.proj+'</td><td class="'+val+'">'+(r.avg==null?'–':r.avg)+'</td><td class="dd-muted">'+(r.last5.length?r.last5.map(x=>Math.round(x)).join(' '):'–')+'</td><td><button class="dd-add" data-a="'+r.pid+'" '+(can||cur===r.pid?'':'disabled')+'>'+(cur===r.pid?'✓':'+')+'</button></td></tr>'}).join('');
  h+='</table></div></div>';
  h+='<div class="dd-side"><div class="dd-card"><div class="dd-lh"><h3>Your lineup</h3><span class="dd-muted">'+SL.filter(s=>DD.picks[s]).length+'/5</span></div><div class="dd-court">'+SL.map(s=>{const r=b[DD.picks[s]];return '<div class="dd-slot '+(r?'filled':'')+'" data-s="'+s+'"><div class="p">'+s+'</div>'+(r?av(r,'lg'):'<span class="dd-av lg empty">+</span>')+'<div class="n">'+(r?E(r.name)+'<small>'+r.team+' '+(r.home?'vs ':'@ ')+r.opp+' · proj '+r.proj+'</small>':'<span class="dd-muted">Pick a '+s+'</span>')+'</div>'+(r?'<span class="dd-sal">'+money(r.salary)+'</span>':'')+(r&&!locked?'<button data-r="'+s+'" title="Remove">✕</button>':'')+'</div>'}).join('')+'</div>'
   +'<div class="dd-cap">'+ring(sp,S.cap,over)+'<div><div class="dd-muted">Salary used</div><b class="'+(over?'dd-dn':'dd-sal')+'">'+money(sp)+'</b><div class="dd-muted sm">of '+money(S.cap)+'</div><div class="dd-muted sm">Avg open slot '+money(SL.some(s=>!DD.picks[s])?(S.cap-sp)/SL.filter(s=>!DD.picks[s]).length:0)+'</div></div></div>'
   +'<button class="dd-btn alt" id="ddLock" '+(full&&!over&&!locked?'':'disabled')+'>'+(S.entry?'Update lineup':'Lock in lineup')+' · '+money(S.fee)+' entry</button>'
   +'<button class="dd-btn" id="ddPlay" '+(S.entry&&!locked&&!S.tt?'':'disabled')+'>'+(S.tt?'Settles when the night ends':'▶ Simulate the day')+'</button>'
   +'<div class="dd-muted sm" style="margin-top:10px">'+(S.entry?'Lineup locked in. Simulating plays every game today for the whole league.':'Fill all five positions under the cap to lock in.')+'</div></div></div></div></div>';
  return h;
}
function bind(){
  const S=DD.st;if(!S.slate)return;
  document.querySelectorAll('#dd .dd-posbar button').forEach(b=>b.onclick=()=>{DD.pos=b.dataset.p;draw()});
  document.querySelectorAll('#dd .dd-slot').forEach(s=>s.onclick=e=>{if(e.target.closest('button'))return;DD.pos=s.dataset.s;draw()});
  const q=$d('#ddQ');if(q)q.oninput=()=>{DD.q=q.value;const p=q.selectionStart;draw();const n=$d('#ddQ');n.focus();n.setSelectionRange(p,p)};
  document.querySelectorAll('#dd .dd-tbl th[data-c]').forEach(t=>t.onclick=()=>{const c=t.dataset.c;DD.sort=[c,DD.sort[0]===c?-DD.sort[1]:(c==='name'||c==='opp'?1:-1)];draw()});
  document.querySelectorAll('#dd [data-a]').forEach(b=>b.onclick=()=>{DD.picks[DD.pos]=b.dataset.a;stash();const nx=SL.find(s=>!DD.picks[s]);if(nx)DD.pos=nx;draw()});
  document.querySelectorAll('#dd [data-r]').forEach(b=>b.onclick=()=>{delete DD.picks[b.dataset.r];stash();draw()});
  const lk=$d('#ddLock');if(lk)lk.onclick=async()=>{const r=await jpost('/api/dd/enter',{picks:DD.picks});if(r.error){alert(r.error);return}await load()};
  const pl=$d('#ddPlay');if(pl)pl.onclick=async()=>{pl.textContent='Simulating the day…';pl.disabled=true;const r=await jpost('/api/dd/play');if(r.error){alert(r.error);await load();return}DD.res=r;DD.st=await jget('/api/dd/state');DD.picks={};draw()};
}

/* ---------------- Props: PrizePicks-style slips on today's slate */
async function loadProps(){PR.d=await jget('/api/dd/props');if(PR.d&&PR.d.wallet!=null&&DD.st)DD.st.wallet=PR.d.wallet;const r=document.getElementById('dd'),y=r?r.scrollTop:0;draw();if(r)r.scrollTop=y}
setInterval(()=>{const r=document.getElementById('dd');if(r&&!r.classList.contains('hide')&&DD.tab==='props'&&DD.st&&DD.st.tt&&!document.activeElement.matches('input,select'))loadProps()},8000);
const x2=v=>v.toFixed(2)+'x';
const legKey=l=>l.t==='prop'?'p|'+l.pid+'|'+l.stat:l.t==='win'?'w|'+l.home+'|'+l.away:'f|'+l.home+'|'+l.away;
const legId=l=>l.t==='prop'?'p|'+l.pid:l.t==='win'?'w|'+l.home+'|'+l.away:'f|'+l.home+'|'+l.away;
function slipMult(){return Math.min(PR.d.limits.mult,PR.legs.reduce((a,l)=>a*l.dec,1))}
function gname(g){return g.away+' @ '+g.home}
function propsView(){
  const D=PR.d;if(!D)return '<div class="dd-msg">Loading props…</div>';
  const B=D.board;
  if(!B)return '<div class="dd-pad"><div class="dd-empty big">'+ICON.props+'<h3>No props right now</h3><p>Props run on regular-season days.</p></div></div>'+mySlips();
  const gsel='<select id="prG"><option value="all">All games</option>'+B.games.map(g=>'<option value="'+g.gi+'"'+(String(PR.game)===String(g.gi)?' selected':'')+'>'+gname(g)+'</option>').join('')+'</select>';
  const tabs=[['player','Player lines'],['first','First basket'],['win','Game winners']];
  let h='<div class="dd-pad"><div class="dd-hero slim"><div><div class="dd-k">DAY '+(B.day+1)+' PROPS</div><h1>Make your picks</h1></div><div class="dd-facts"><div><small>GAMES</small><b>'+B.games.length+'</b></div><div><small>WALLET</small><b>'+money(D.wallet)+'</b></div><div><small>SLIPS</small><b>'+D.record.slips+'</b></div><div><small>WON</small><b>'+D.record.won+'</b></div></div></div>'
   +'<div class="dd-wrap"><div class="dd-card pool"><div class="dd-posbar" id="prTabs">'+tabs.map(([k,l])=>'<button data-s="'+k+'" class="'+(PR.sub===k?'on':'')+'">'+l+'</button>').join('')+'</div>'
   +'<div class="dd-pfilt">'+gsel+(PR.sub==='player'?'<select id="prS"><option value="all">All stats</option>'+['pts','reb','ast','tpm','pra'].map(k=>'<option value="'+k+'"'+(PR.stat===k?' selected':'')+'>'+({pts:'Points',reb:'Rebounds',ast:'Assists',tpm:'3-pointers',pra:'Pts+Reb+Ast'})[k]+'</option>').join('')+'</select>':'')+((PR.sub==='player'||PR.sub==='first')?'<input class="dd-search" id="prQ" placeholder="Search player or team" value="'+E(PR.q)+'">':'')+'</div><div class="dd-scroll dd-pscroll">';
  const gm=x=>PR.game==='all'||String(x.gi)===String(PR.game);const q=PR.q.toLowerCase();
  const on=(l)=>PR.legs.some(z=>legKey(z)===legKey(l));
  if(PR.sub==='player'){
    const rows=B.props.filter(x=>gm(x)&&(PR.stat==='all'||x.stat===PR.stat)&&(!q||(x.name+x.team).toLowerCase().includes(q)));
    h+='<div class="dd-pgrid">'+rows.slice(0,120).map(x=>{const lo={t:'prop',pid:x.pid,stat:x.stat,side:'over'},lu={t:'prop',pid:x.pid,stat:x.stat,side:'under'};
      return '<div class="dd-pc"><div class="dd-pl">'+av(x)+'<div><b>'+E(x.name)+'</b><small>'+x.team+' '+x.pos+' · '+(x.home?'vs ':'@ ')+x.opp+'</small></div></div><div class="dd-pline"><b>'+x.line+'</b><span>'+x.label+'</span></div><div class="dd-pavg">Projection '+x.mean+'</div>'
      +'<div class="dd-pbtn"><button data-l=\''+JSON.stringify(lu).replace(/'/g,'&#39;')+'\' data-d="'+x.under+'" class="'+(PR.legs.some(z=>z.t==='prop'&&z.pid===x.pid&&z.stat===x.stat&&z.side==='under')?'on':'')+'">Less<small>'+x2(x.under)+'</small></button><button data-l=\''+JSON.stringify(lo).replace(/'/g,'&#39;')+'\' data-d="'+x.over+'" class="'+(PR.legs.some(z=>z.t==='prop'&&z.pid===x.pid&&z.stat===x.stat&&z.side==='over')?'on':'')+'">More<small>'+x2(x.over)+'</small></button></div></div>'}).join('')+'</div>'+(rows.length>120?'<div class="dd-muted sm" style="padding:10px">Showing 120 of '+rows.length+'. Narrow with the filters.</div>':'');
  }else if(PR.sub==='first'){
    const gs=B.games.filter(g=>PR.game==='all'||String(g.gi)===String(PR.game));
    h+=gs.map(g=>{const xs=B.first.filter(x=>x.gi===g.gi&&(!q||(x.name+x.team).toLowerCase().includes(q))).sort((a,b)=>b.p-a.p);return '<div class="dd-fg"><div class="dd-fgh">'+gname(g)+'<span class="dd-muted sm">first made basket of the game</span></div><div class="dd-fgrid">'+xs.map(x=>{const l={t:'fb',home:x.home,away:x.away,pid:x.pid};return '<button class="dd-fb '+(PR.legs.some(z=>z.t==='fb'&&z.home===x.home&&z.away===x.away&&z.pid===x.pid)?'on':'')+'" data-l=\''+JSON.stringify(l)+'\' data-d="'+x.dec+'">'+av(x)+'<span><b>'+E(short(x.name))+'</b><small>'+x.team+' '+x.pos+'</small></span><em>'+x2(x.dec)+'</em></button>'}).join('')+'</div></div>'}).join('');
  }else{
    h+=B.games.filter(g=>PR.game==='all'||String(g.gi)===String(PR.game)).map(g=>{const side=(ab,dc,pp,rt,rc)=>{const l={t:'win',home:g.home,away:g.away,pick:ab};return '<button class="dd-win '+(PR.legs.some(z=>z.t==='win'&&z.home===g.home&&z.away===g.away&&z.pick===ab)?'on':'')+'" data-l=\''+JSON.stringify(l)+'\' data-d="'+dc+'"><i style="--c:'+tc(ab)+'"></i><b>'+ab+'</b><small>'+rc+' · rating '+rt+'</small><span class="dd-pct">'+Math.round(pp*100)+'%</span><em>'+x2(dc)+'</em></button>'};
      return '<div class="dd-wg"><div class="dd-fgh">'+g.away+' @ '+g.home+'</div><div class="dd-wrow">'+side(g.away,g.dec_away,1-g.p_home,g.rating_away,g.rec_away)+'<span class="dd-at">@</span>'+side(g.home,g.dec_home,g.p_home,g.rating_home,g.rec_home)+'</div></div>'}).join('');
  }
  h+='</div></div>';
  // slip
  const m=slipMult(),pay=Math.round(PR.stake*m);
  h+='<div class="dd-side"><div class="dd-card dd-slip"><div class="dd-lh"><h3>Your slip</h3><span class="dd-muted">'+PR.legs.length+'/'+D.limits.legs+'</span></div>'
   +(PR.legs.length?PR.legs.map((l,i)=>'<div class="dd-sl"><div><b>'+E(legTitle(l))+'</b><small>'+E(legSub(l))+'</small></div><em>'+x2(l.dec)+'</em><button data-rm="'+i+'" title="Remove">×</button></div>').join(''):'<div class="dd-muted" style="padding:10px 0">Tap More / Less, a first-basket scorer, or a winner to build a slip. Mix and match: every pick must hit to cash.</div>')
   +'<div class="dd-stake"><label>Stake</label><div class="dd-qs">'+[100,250,500,1000,2500].map(v=>'<button data-st="'+v+'" class="'+(PR.stake===v?'on':'')+'">'+v+'</button>').join('')+'</div><input id="prStake" type="number" min="'+D.limits.min+'" max="'+D.limits.max+'" value="'+PR.stake+'"></div>'
   +'<div class="dd-pay"><div><small>MULTIPLIER</small><b>'+(PR.legs.length?x2(m):'-')+'</b></div><div><small>TO WIN</small><b class="dd-up">'+(PR.legs.length?money(pay):'-')+'</b></div></div>'
   +'<button class="dd-btn alt" id="prPlace" '+(PR.legs.length&&PR.stake>=D.limits.min&&PR.stake<=D.limits.max&&PR.stake<=D.wallet?'':'disabled')+'>Place slip · '+money(PR.stake)+'</button>'
   +(PR.msg?'<div class="dd-muted sm" style="margin-top:8px">'+E(PR.msg)+'</div>':'<div class="dd-muted sm" style="margin-top:8px">Slips settle when the day is simulated. A player who does not play is voided and the slip pays on its remaining picks.</div>')+'</div>'+mySlips()+'</div></div></div>';
  return h;
}
function legTitle(l){return l.t==='prop'?l.name+' '+(l.side==='over'?'More':'Less')+' '+l.line:l.t==='win'?(l.pick+' to win'):l.name+' scores first'}
function legSub(l){return l.t==='prop'?l.label+' · '+l.team+' vs '+l.opp:l.t==='win'?l.away+' @ '+l.home:l.away+' @ '+l.home+' · first basket'}
function mySlips(){
  const D=PR.d;if(!D||!D.slips.length)return '<div class="dd-card"><h3>My slips</h3><div class="dd-muted">No slips yet.</div></div>';
  return '<div class="dd-card"><h3>My slips <span class="dd-muted sm">'+D.record.won+' won of '+D.record.slips+' settled</span></h3>'+D.slips.slice(0,8).map(s=>{const st=s.status;const cls=st==='won'?'dd-up':st==='lost'?'dd-dn':'dd-muted';
   return '<div class="dd-sh"><div class="dd-shh"><b>Day '+(s.day+1)+' · '+s.legs.length+' pick'+(s.legs.length>1?'s':'')+'</b><span class="'+cls+'">'+(st==='open'?'OPEN · to win '+money(s.stake*s.mult):st==='won'?'WON '+money(s.payout):st==='lost'?'Lost '+money(s.stake):'Void · refunded')+'</span></div>'
   +s.legs.map(l=>'<div class="dd-shl '+(l.res||'')+'"><span class="dd-dot"></span><span>'+E(legTitle(l))+(l.actual!=null&&l.actual!==undefined?' <em>('+E(String(l.actual))+')</em>':'')+'</span><small>'+(l.res==='void'?'void':l.res||x2(l.dec))+'</small></div>').join('')+'</div>'}).join('')+'</div>';
}
function bindProps(){
  const D=PR.d;if(!D)return;
  document.querySelectorAll('#prTabs button').forEach(b=>b.onclick=()=>{PR.sub=b.dataset.s;draw()});
  const g=$d('#prG');if(g)g.onchange=()=>{PR.game=g.value;draw()};const st=$d('#prS');if(st)st.onchange=()=>{PR.stat=st.value;draw()};
  const q=$d('#prQ');if(q)q.oninput=()=>{PR.q=q.value;const p=q.selectionStart;draw();const n=$d('#prQ');n.focus();n.setSelectionRange(p,p)};
  document.querySelectorAll('#dd [data-l]').forEach(b=>b.onclick=()=>{
    const B=D.board,l=JSON.parse(b.dataset.l);l.dec=parseFloat(b.dataset.d);
    if(l.t==='prop'){const x=B.props.find(z=>z.pid===l.pid&&z.stat===l.stat);Object.assign(l,{name:x.name,team:x.team,opp:x.opp,label:x.label,line:x.line})}
    else if(l.t==='fb'){const x=B.first.find(z=>z.pid===l.pid&&z.home===l.home&&z.away===l.away);l.name=x.name;l.team=x.team}
    const same=PR.legs.findIndex(z=>legKey(z)===legKey(l)&&z.side===l.side&&z.pick===l.pick&&z.pid===l.pid);
    if(same>=0){PR.legs.splice(same,1)}
    else{PR.legs=PR.legs.filter(z=>!(z.t==='prop'&&l.t==='prop'&&z.pid===l.pid)&&!(z.t==='win'&&l.t==='win'&&z.home===l.home&&z.away===l.away)&&!(z.t==='fb'&&l.t==='fb'&&z.home===l.home&&z.away===l.away));
      if(PR.legs.length>=D.limits.legs){PR.msg='A slip holds at most '+D.limits.legs+' picks.'}else{PR.legs.push(l);PR.msg=''}}
    draw()});
  document.querySelectorAll('#dd [data-rm]').forEach(b=>b.onclick=()=>{PR.legs.splice(+b.dataset.rm,1);draw()});
  document.querySelectorAll('#dd [data-st]').forEach(b=>b.onclick=()=>{PR.stake=+b.dataset.st;draw()});
  const si=$d('#prStake');if(si)si.onchange=()=>{PR.stake=Math.max(0,Math.round(+si.value||0));draw()};
  const pl=$d('#prPlace');if(pl)pl.onclick=async()=>{pl.disabled=true;const r=await jpost('/api/dd/slip',{legs:PR.legs.map(l=>({t:l.t,pid:l.pid,stat:l.stat,side:l.side,home:l.home,away:l.away,pick:l.pick})),stake:PR.stake});
    if(r.error){PR.msg=r.error;draw();return}PR.legs=[];PR.msg='Slip placed. Good luck!';await loadProps()};
}
function stash(){DD.picksDraft={...DD.picks};DD.picksDay=DD.st.day}
function countUp(){const e=$d('.dd-big');if(!e)return;const to=parseFloat(e.dataset.v),t0=performance.now();const f=t=>{const p=Math.min(1,(t-t0)/1100);e.textContent=(to*(1-Math.pow(1-p,3))).toFixed(1);if(p<1)requestAnimationFrame(f);else e.textContent=String(to)};requestAnimationFrame(f)}
function confetti(){const c=document.createElement('div');c.className='dd-conf';const cols=['#2bff88','#00c2ff','#ffcb47','#ff4d8d','#fff'];for(let i=0;i<70;i++){const s=document.createElement('i');s.style.cssText='left:'+Math.random()*100+'%;background:'+cols[i%5]+';animation-delay:'+Math.random()*.7+'s;animation-duration:'+(1.8+Math.random()*1.6)+'s;transform:rotate('+Math.random()*360+'deg)';c.appendChild(s)}document.getElementById('dd').appendChild(c);setTimeout(()=>c.remove(),4200)}
function results(){
  const R=DD.res,win=R.prize>0,pct=Math.round(100*R.score/R.optimal.score),mx=Math.max(...R.lineup.map(x=>x.fp),1);
  let h='<div class="dd-pad"><div class="dd-hero res '+(win?'win':'')+'"><div><div class="dd-k">CONTEST COMPLETE · DAY '+(R.day+1)+'</div><div class="dd-big" data-v="'+R.score+'">'+R.score+'</div><div class="dd-sub">fantasy points</div></div>'
   +'<div class="dd-rk"><div class="dd-badge">#'+R.rank+'</div><div class="dd-muted">of '+R.field+'</div><div class="'+(win?'dd-up':'dd-dn')+' dd-pr">'+(win?'WON '+money(R.prize):'Out of the money')+'</div></div>'
   +'<div class="dd-facts"><div><small>WALLET</small><b>'+money(DD.st.wallet)+'</b></div><div><small>OPTIMAL</small><b>'+R.optimal.score+'</b></div><div><small>EFFICIENCY</small><b>'+pct+'%</b></div></div>'
   +'<button class="dd-btn alt" id="ddAgain" style="width:auto;margin:0">Next contest →</button></div>';
  h+='<div class="dd-res"><div class="dd-card"><h3>Your lineup</h3>'+R.lineup.map(x=>{const l=x.line;const rr={name:x.name,team:x.team};return '<div class="dd-rl">'+av(rr,'lg')+'<div class="dd-rlm"><b>'+E(x.name)+'</b> <span class="dd-muted">'+x.slot+' · '+x.team+'</span><div class="dd-muted sm">'+(l?l.pts+' pts · '+l.reb+' reb · '+l.ast+' ast · '+l.stl+' stl · '+l.blk+' blk · '+l.tov+' to · '+Math.round(l.min)+' min':'Did not play')+'</div><div class="dd-fpbar"><i style="width:'+(100*x.fp/mx)+'%"></i></div></div><div class="dd-fp">'+x.fp+'<small>proj '+x.proj+'</small></div></div>'}).join('')+'</div>';
  h+='<div class="dd-card"><h3>Leaderboard</h3>'+R.board.map(b=>'<div class="dd-rank '+(b.me?'me':'')+'"><span class="r">'+b.rank+'</span><span><b>'+E(b.name)+'</b><div class="dd-muted sm">'+b.lineup.map(x=>E(short(x.name))+' '+x.fp).join(' · ')+'</div></span><span class="s">'+b.score+'</span></div>').join('')+'</div>';
  h+='<div class="dd-card"><h3>Perfect lineup <span class="dd-muted sm">(hindsight)</span></h3>'+R.optimal.lineup.map(x=>'<div class="dd-rank"><span class="r">'+x.slot+'</span><span>'+E(x.name)+' <span class="dd-muted">'+money(x.salary)+'</span></span><span class="s">'+x.fp+'</span></div>').join('')+'</div></div></div>';
  return h;
}
})();
