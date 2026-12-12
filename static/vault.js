/* Courtside - a Real-style live game feed for GM Lab: play-by-play with ratings, reactions and comments, box scores, polls, karma, rankings, standings, and collectible play cards. Separate from Hardwood Wire. */
(()=>{
const V={st:null,tab:'home',mode:'season',home:null,day:null,G:null,gid:null,gtab:'feed',filt:'live',polls:null,rank:{kind:'players',win:7,rows:null},table:null,ctab:'packs',col:null,f:{cat:'all',rar:'all',q:''},timer:null,bside:'A'};
const E=t=>String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const XM=()=>({'X-Mode':V.mode});
const jget=p=>fetch(p,{headers:XM()}).then(r=>r.json());
const jpost=(p,b)=>fetch(p,{method:'POST',headers:XM(),body:JSON.stringify(b||{})}).then(r=>r.json());
const root=()=>document.getElementById('vault');
const clk=(q,c)=>(q>4?'OT'+(q-4):'Q'+q)+' '+c;
const EM=[['fire','\u{1F525}'],['clap','\u{1F44F}'],['wow','\u{1F62E}'],['cry','\u{1F62D}']];
const emo=k=>(EM.find(x=>x[0]===k)||[0,''])[1];
function court(c){const[x,y]=c.x,by=5.25,yy=Math.min(y,34);
  return '<svg viewBox="0 0 50 36"><g fill="none" stroke="rgba(255,255,255,.35)" stroke-width=".35"><path d="M1 .5H49V36"/><path d="M1 .5V36"/><rect x="17" y=".5" width="16" height="19"/><circle cx="25" cy="19.5" r="6"/><path d="M3 .5V14A23.75 23.75 0 0 0 47 14V.5"/><path d="M22 4H28"/><circle cx="25" cy="5.25" r=".75"/></g>'
  +'<line x1="25" y1="'+by+'" x2="'+x+'" y2="'+yy+'" stroke="var(--rc)" stroke-width=".4" stroke-dasharray="1 1"/><circle cx="'+x+'" cy="'+yy+'" r="1.8" fill="var(--rc)" opacity=".3"/><circle cx="'+x+'" cy="'+yy+'" r=".95" fill="var(--rc)"/></svg>'}
function card(c,big){
  const perf=c.k==='perf',pre=c.pres;
  return '<div class="vt-card rar-'+c.rar+(pre?' pres':'')+(big?' big':'')+'" data-id="'+E(c.id)+'" style="--tc:'+c.color+'"><div class="in"><div class="top"><span class="vt-chp">'+E(pre?'Prestige · '+c.catl:c.catl)+'</span><span class="vt-chp r">'+c.rar+'</span></div>'
  +(perf?'<div class="perf"><small style="color:var(--mu);letter-spacing:.14em;font-weight:800;font-size:10px">GAME PERFORMANCE</small><b>'+c.pts+' PTS</b><small style="color:var(--mu)">vs '+E(c.o)+' · '+c.sc[0]+'-'+c.sc[1]+'</small></div>'
  :'<div class="court">'+court(c)+'<div class="dist">'+(c.cat==='free throw'?'<b>FT</b>':'<b>'+c.dist+'</b><span>&nbsp;ft</span>')+'</div></div>')
  +'<div class="who"><div class="n">'+E(c.n)+'</div><div class="m">'+E(c.t)+(c.num?' · #'+E(c.num):'')+(c.pos?' · '+E(c.pos):'')+'</div></div>'
  +'<div class="play"><b>'+E(c.w)+'</b>'+(perf?'':'<br><span style="color:var(--mu)">'+clk(c.q,c.c)+' · vs '+E(c.o)+'</span>')+'</div>'
  +'<div class="tr">'+(c.tr||[]).map(t=>'<span class="vt-chp">'+E(t)+'</span>').join('')+'</div>'
  +'<div class="foot"><div class="meta">'+E(c.slabel||'')+'<br>'+(c.sn?'Serial <b>#'+c.sn+'/'+c.sup+'</b>':E(c.date))+'</div><div class="rate"><div><b>'+c.rt+'</b><small>RATING</small></div></div></div></div></div>'}

window.openVault=async function(){
  let r=root();if(!r){r=document.createElement('div');r.id='vault';document.body.appendChild(r)}
  r.classList.remove('hide');document.body.style.overflow='hidden';
  V.mode=(typeof MODE!=='undefined'&&MODE==='gm')?'gm':'season';V.tab='home';V.day=null;V.gid=null;V.col=null;await loadState();
};
function close(){stopTimer();root().classList.add('hide');document.body.style.overflow=''}
function stopTimer(){if(V.timer){clearInterval(V.timer);V.timer=null}}
async function loadState(){V.st=await jget('/api/vault/state');if(V.st.error){draw();return}await go()}
async function go(){
  stopTimer();
  if(V.tab==='home'&&!V.gid){V.home=await jget('/api/vault/home'+(V.day?'?day='+V.day.d+'&po='+V.day.po:''));if(!V.day&&V.home.cur)V.day=V.home.cur}
  if(V.tab==='home'&&V.gid){V.G=await jget('/api/vault/game?gid='+encodeURIComponent(V.gid));if(V.G.state==='live')V.timer=setInterval(refreshGame,4000)}
  if(V.tab==='polls')V.polls=await jget('/api/vault/polls');
  if(V.tab==='rank')V.rank.rows=(await jget('/api/vault/rankings?win='+V.rank.win+'&kind='+V.rank.kind)).rows;
  if(V.tab==='table')V.table=(await jget('/api/vault/standings')).st;
  if(V.tab==='cards'&&!V.col)V.col=await jget('/api/vault/collection');
  draw()}
async function refreshGame(){
  if(!V.gid||V.tab!=='home'){stopTimer();return}
  const g=await jget('/api/vault/game?gid='+encodeURIComponent(V.gid));if(g.error)return;V.G=g;
  if(g.state!=='live')stopTimer();
  const m=document.getElementById('vtGame');if(m){m.innerHTML=gameBody();bind()}}
const TABS=[['home','Home'],['polls','Polls'],['rank','Rankings'],['table','Standings'],['cards','Cards'],['me','Profile']];
function draw(){
  const S=V.st,r=root();let inner;
  if(!S||S.error)inner='<div class="vt-msg">'+E(S&&S.error||'Start a season first.')+'</div>';
  else inner=({home:homeView,polls:pollsView,rank:rankView,table:tableView,cards:cardsView,me:meView})[V.tab]();
  r.innerHTML='<div class="vt-app"><div class="vt-head"><div class="vt-logo">Court<b>side</b><small>LIVE FEED</small></div><div class="vt-sp"></div>'
   +'<div class="vt-mode"><button data-m="season" class="'+(V.mode==='season'?'on':'')+'">League season</button><button data-m="gm" class="'+(V.mode==='gm'?'on':'')+'">GM career</button></div>'
   +(S&&!S.error?'<div class="vt-chip"><small>KARMA</small><b>'+S.karma.toLocaleString()+'</b></div><div class="vt-chip"><small>CHIPS</small><b>'+S.chips.toLocaleString()+'</b></div>':'')
   +'<button class="vt-x" id="vtX">Close</button></div><div class="vt-tabs">'+TABS.map(t=>'<button class="vt-tab'+(V.tab===t[0]?' on':'')+'" data-t="'+t[0]+'">'+t[1]+'</button>').join('')+'</div><div class="vt-body">'+inner+'</div></div>';
  r.querySelector('#vtX').onclick=close;
  r.querySelectorAll('.vt-mode button').forEach(b=>b.onclick=()=>{V.mode=b.dataset.m;V.day=null;V.gid=null;V.col=null;loadState()});
  r.querySelectorAll('.vt-tab').forEach(b=>b.onclick=()=>{V.tab=b.dataset.t;if(V.tab!=='home')V.gid=null;go()});
  bind()}
function regame(){const m=document.getElementById('vtGame');if(m){m.innerHTML=gameBody();bind()}}
function bind(){
  const r=root();
  r.querySelectorAll('[data-day]').forEach(b=>b.onclick=()=>{const[po,d]=b.dataset.day.split(',');V.day={po:+po,d:+d};V.gid=null;go()});
  r.querySelectorAll('[data-game]').forEach(b=>b.onclick=()=>{V.gid=b.dataset.game;V.gtab='feed';go()});
  r.querySelectorAll('[data-back]').forEach(b=>b.onclick=()=>{V.gid=null;go()});
  r.querySelectorAll('[data-gtab]').forEach(b=>b.onclick=()=>{V.gtab=b.dataset.gtab;regame()});
  r.querySelectorAll('[data-filt]').forEach(b=>b.onclick=()=>{V.filt=b.dataset.filt;regame()});
  r.querySelectorAll('[data-play]').forEach(b=>b.onclick=()=>playModal(b.dataset.play));
  r.querySelectorAll('[data-side]').forEach(b=>b.onclick=()=>{V.bside=b.dataset.side;regame()});
  r.querySelectorAll('[data-perf]').forEach(b=>b.onclick=()=>perfModal(b.dataset.perf));
  r.querySelectorAll('[data-poll]').forEach(b=>b.onclick=async()=>{const d=JSON.parse(b.dataset.poll);const w=document.getElementById('wg_'+d.gid.replace(/\W/g,''));if(d.kind==='spread'&&w)d.wager=+w.value;const x=await jpost('/api/vault/poll',d);if(x.error)alert(x.error);else{V.polls=await jget('/api/vault/polls');if(V.gid)V.G=await jget('/api/vault/game?gid='+encodeURIComponent(V.gid));draw()}});
  r.querySelectorAll('[data-rk]').forEach(b=>b.onclick=()=>{const[k,v]=b.dataset.rk.split(':');V.rank[k]=k==='win'?+v:v;go()});
  r.querySelectorAll('[data-ct]').forEach(b=>b.onclick=()=>{V.ctab=b.dataset.ct;draw()});
  r.querySelectorAll('.vt-card[data-id]').forEach(el=>el.onclick=()=>inspect(el.dataset.id));
  r.querySelectorAll('[data-buy]').forEach(b=>b.onclick=()=>buy(b.dataset.buy));
  r.querySelectorAll('[data-pc]').forEach(b=>b.onclick=()=>pcEditor(b.dataset.pc));
  r.querySelectorAll('.vt-f').forEach(el=>el.onchange=()=>{V.f[el.dataset.f]=el.value;draw()});
  r.querySelectorAll('[data-pres]').forEach(b=>b.onclick=async()=>{const x=await jpost('/api/vault/prestige',{ids:b.dataset.pres.split('|')});if(x.error){alert(x.error)}else{V.col=null;await loadState();reveal([x.card],'Prestige card')}});
}
/* ---------- home: the day's games ---------- */
function homeView(){
  if(V.gid)return gamePage();
  const H=V.home;if(!H||!H.days.length)return '<div class="vt-msg">No games yet. Sim a game day and every play shows up here.</div>';
  const t=(g,s)=>'<div class="vt-tm"><i style="background:'+(s==='h'?g.hc:g.ac)+'"></i><b>'+E(s==='h'?g.h:g.a)+'</b><small>'+E(s==='h'?g.hr:g.ar)+'</small><span class="sc">'+(g.state==='pre'?'':(s==='h'?g.hs:g.as_))+'</span></div>';
  return '<div class="vt-days">'+H.days.map(d=>'<button class="vt-day'+(H.cur&&d.d===H.cur.d&&d.po===H.cur.po?' on':'')+'" data-day="'+d.po+','+d.d+'">'+(d.today?'Today · ':'')+E(d.date)+'</button>').join('')+'</div>'
  +'<div class="vt-gl">'+H.games.map(g=>'<button class="vt-gt" data-game="'+E(g.gid)+'"><div class="vt-st '+g.state+'">'+(g.state==='live'?'<i></i>LIVE · '+clk(g.q,g.clock):g.state==='final'?'FINAL'+(g.ot?' / OT':''):'UPCOMING'+(g.poll?' · POLLED':''))+'</div>'+t(g,'a')+t(g,'h')+'</button>').join('')+'</div>'
  +'<p class="vt-note" style="margin-top:14px">Every play of a game lands in its feed as it happens. Recent games keep the full play-by-play; older ones keep the box score, momentum chart and notable plays.</p>'}
/* ---------- game page ---------- */
function gamePage(){
  const G=V.G;if(!G)return '<div class="vt-msg">Loading...</div>';if(G.error)return '<button class="vt-x" data-back="1">&larr; All games</button><div class="vt-msg">'+E(G.error)+'</div>';
  return '<button class="vt-x" data-back="1" style="margin-bottom:12px">&larr; All games</button><div id="vtGame">'+gameBody()+'</div>'}
function gameBody(){
  const G=V.G;if(!G||G.error)return '';
  const pre=G.state==='pre';
  const head='<div class="vt-gh"><div class="vt-gt2"><i style="background:'+G.ac+'"></i><div><b>'+E(G.a)+'</b><small>'+E(G.an||'')+' '+E(G.ar||'')+'</small></div><span class="big">'+(pre?'':G.as_)+'</span></div>'
   +'<div class="vt-mid"><div class="vt-st '+G.state+'">'+(G.state==='live'?'<i></i>LIVE · '+clk(G.q,G.clock):pre?'UPCOMING':'FINAL'+(G.ot?' / OT':''))+'</div><small>'+E(G.date||'')+'</small>'
   +(G.qs&&G.qs.length?'<table class="vt-q"><tr><th></th>'+G.qs.map((_,i)=>'<th>'+(i<4?i+1:'OT'+(i-3))+'</th>').join('')+'<th>T</th></tr><tr><td>'+E(G.a)+'</td>'+G.qs.map(q=>'<td>'+q[1]+'</td>').join('')+'<td><b>'+G.as_+'</b></td></tr><tr><td>'+E(G.h)+'</td>'+G.qs.map(q=>'<td>'+q[0]+'</td>').join('')+'<td><b>'+G.hs+'</b></td></tr></table>':'')+'</div>'
   +'<div class="vt-gt2 r"><span class="big">'+(pre?'':G.hs)+'</span><div><b>'+E(G.h)+'</b><small>'+E(G.hn||'')+' '+E(G.hr||'')+'</small></div><i style="background:'+G.hc+'"></i></div></div>';
  const tabs=[['feed','Feed'],['game','Game'],['box','Box score'],['polls','Polls']];
  const bar='<div class="vt-sub">'+tabs.map(t=>'<button class="vt-st2'+(V.gtab===t[0]?' on':'')+'" data-gtab="'+t[0]+'">'+t[1]+'</button>').join('')+'</div>';
  let b='';
  if(V.gtab==='feed')b=feedView();else if(V.gtab==='game')b=gameTab();else if(V.gtab==='box')b=boxView();else b=gamePolls();
  return head+bar+b}
function gamePolls(){
  const G=V.G;if(!G.poll)return '<div class="vt-msg">No polls were placed on this game.</div>';
  if(G.poll.card)return pollBlock(G.poll);
  const m=G.poll.mine||{},res=m.res||{};
  return '<div class="vt-poll">'+Object.entries(res).map(([k,v])=>'<div class="vt-note">'+({spread:'Spread',top:'Top scorer',h2:'Second half',q4:'Fourth quarter'}[k])+': <b style="color:'+(v.ok?'#46d28a':'#ff6b6b')+'">'+(v.d>0?'+':'')+v.d+' karma</b></div>').join('')+'</div>'}
function feedView(){
  const G=V.G,rows=G.pbp||[];
  if(G.state==='pre')return '<div class="vt-msg">This game has not started. Place your polls, then sim the day and the feed fills in.</div>';
  if(!rows.length)return '<div class="vt-msg">The full play-by-play for this older game was trimmed to keep saves small. The Game and Box score tabs still have everything else.</div>';
  const F=V.filt;let list=rows;
  if(F==='top')list=rows.filter(r=>r.rt>0).sort((a,b)=>b.rt-a.rt||b.i-a.i).slice(0,40);
  else if(F==='scoring')list=rows.filter(r=>(r.k==='make'||(r.k==='ft'&&r.m)));
  if(F==='live')list=[...list].reverse();
  return '<div class="vt-fl">'+[['live','Live'],['top','Top'],['all','All'],['scoring','Scoring']].map(f=>'<button class="vt-day'+(F===f[0]?' on':'')+'" data-filt="'+f[0]+'">'+f[1]+'</button>').join('')+'</div>'
   +list.map(r=>{
    const col=r.t===G.h?G.hc:(r.t===G.a?G.ac:'#555'),sys=false;
    return '<div class="vt-row'+(r.rt>=4?' hot':'')+(sys?' sys':'')+'" '+(r.k==='make'||r.k==='miss'||r.k==='ft'||r.k==='block'?'data-play="'+E(r.id)+'"':'')+' style="--tc:'+col+'"><div class="clk">'+clk(r.q,r.c)+'</div><i class="dot"></i><div class="txt"><span class="kd kd-'+r.k+'">'+({make:'MADE',miss:'MISS',ft:'FT',block:'BLOCK',steal:'STEAL',turnover:'TURNOVER',foul:'FOUL'}[r.k]||'')+'</span>'+(r.k==='make'?'<b>':'')+E(r.x)+(r.k==='make'?'</b>':'')+(r.tr&&r.tr.length?'<div class="trs">'+r.tr.map(t=>'<span class="vt-chp">'+E(t)+'</span>').join('')+'</div>':'')+'</div>'
     +'<div class="sc2">'+E(G.a)+' '+r.sa+' - '+r.sh+' '+E(G.h)+'</div>'+(r.k==='make'||(r.k==='ft'&&r.rt)?'<span class="rtg'+(r.rt<0?' neg':'')+'">'+r.rt+'</span>':'')
     +(r.my?'<span class="rx">'+emo(r.my)+'</span>':'')+(r.n?'<span class="rx">\u{1F4AC}'+r.n+'</span>':'')+'</div>'}).join('')}
function shotChart(G,r){
  const mine=(G.pbp||[]).filter(x=>x.p===r.p&&x.sp);
  return '<svg viewBox="0 0 50 36" class="vt-sc"><g fill="none" stroke="rgba(255,255,255,.3)" stroke-width=".35"><path d="M1 .5H49V36"/><path d="M1 .5V36"/><rect x="17" y=".5" width="16" height="19"/><circle cx="25" cy="19.5" r="6"/><path d="M3 .5V14A23.75 23.75 0 0 0 47 14V.5"/><path d="M22 4H28"/><circle cx="25" cy="5.25" r=".75"/></g>'
   +mine.map(x=>x.id===r.id?'':'<circle cx="'+x.sp[0]+'" cy="'+x.sp[1]+'" r=".9" '+(x.m?'fill="#46d28a"':'fill="none" stroke="#ff5a5a" stroke-width=".35"')+' opacity=".85"/>').join('')
   +(r.sp[0]>0?'<circle class="blink" cx="'+r.sp[0]+'" cy="'+r.sp[1]+'" r="1.5" fill="#ffc43d"/>':'')+'</svg>'}
function playModal(id){
  const G=V.G,r=(G.pbp||[]).find(x=>x.id===id);if(!r)return;
  const m=document.createElement('div');m.className='vt-modal';
  const cm=(G.comments&&G.comments[id])||[];
  m.innerHTML='<div class="vt-pm"><div class="vt-k">'+clk(r.q,r.c)+' · '+E(r.t||'')+'</div><h3>'+E(r.x)+'</h3>'+(r.sp?shotChart(G,r):'')
   +'<div class="vt-pmeta">'+(r.d!=null?'<span class="vt-tag">'+r.d+' ft</span>':'')+(r.cat?'<span class="vt-tag">'+E(r.cat)+'</span>':'')+(r.rt?'<span class="rtg'+(r.rt<0?' neg':'')+'">'+r.rt+'</span>':'')+(r.ra!=null&&r.tr&&r.tr.length?'<span class="vt-tag">'+['common','uncommon','rare','epic','legendary'][r.ra]+'</span>':'')+(r.own?'<span class="vt-tag" style="color:#46d28a">IN YOUR VAULT</span>':r.pk?'<span class="vt-tag">Collectible</span>':'')+'</div>'
   +'<div class="vt-rxb">'+EM.map(e=>'<button class="vt-rb'+(r.my===e[0]?' on':'')+'" data-em="'+e[0]+'">'+e[1]+'</button>').join('')+'</div>'
   +'<div class="vt-cm">'+cm.map(c=>'<p>'+E(c.t)+'</p>').join('')+'</div><div style="display:flex;gap:8px"><input class="vt-in" id="vtCm" placeholder="Add a comment" maxlength="280"><button class="vt-x" id="vtSend">Post</button></div>'
   +'<div style="text-align:center;margin-top:12px"><button class="vt-x" id="vtOk">Close</button></div></div>';
  root().appendChild(m);m.onclick=e=>{if(e.target===m)m.remove()};m.querySelector('#vtOk').onclick=()=>m.remove();
  m.querySelectorAll('[data-em]').forEach(b=>b.onclick=async()=>{const x=await jpost('/api/vault/react',{id,emoji:b.dataset.em});r.my=x.my;V.st.karma=x.karma;m.remove();playModal(id);regame()});
  m.querySelector('#vtSend').onclick=async()=>{const t=m.querySelector('#vtCm').value;const x=await jpost('/api/vault/comment',{id,text:t});if(x.error)return;G.comments=G.comments||{};G.comments[id]=x.comments;r.n=x.comments.length;V.st.karma=x.karma;m.remove();playModal(id);regame()}}
function gameTab(){
  const G=V.G;if(!G.mom||!G.mom.length)return '<div class="vt-msg">The momentum chart appears once the game is underway.</div>';
  const tot=2880+(G.ot?300*(G.qs.length-4):0),mx=Math.max(10,...G.mom.map(m=>Math.abs(m[1]))),W=640,H=170,y0=H/2,k=(H/2-8)/mx;
  const X=e=>e/tot*W;let pos='M0 '+y0,neg='M0 '+y0,py=0;
  G.mom.forEach(([e,m])=>{const x=X(e);pos+=' L'+x+' '+(y0-Math.max(py,0)*k)+' L'+x+' '+(y0-Math.max(m,0)*k);neg+=' L'+x+' '+(y0+Math.max(-py,0)*k)+' L'+x+' '+(y0+Math.max(-m,0)*k);py=m});
  pos+=' L'+W+' '+y0+' Z';neg+=' L'+W+' '+y0+' Z';
  const tt={};['H','A'].forEach(s=>{const t=[0,0,0,0,0,0,0,0,0];(G.box[s]||[]).forEach(r=>{t[0]+=r[11];t[1]+=r[12];t[2]+=r[13];t[3]+=r[14];t[4]+=r[15];t[5]+=r[16];t[6]+=r[5];t[7]+=r[6];t[8]+=r[9]});tt[s]=t});
  const row=(l,f)=>'<tr><td>'+f(tt.A)+'</td><th>'+l+'</th><td>'+f(tt.H)+'</td></tr>';
  return '<div class="vt-k" style="margin-top:14px">Momentum <small style="font-weight:600;letter-spacing:0;text-transform:none">· '+E(G.h)+' above the line, '+E(G.a)+' below</small></div><svg viewBox="0 0 '+W+' '+H+'" class="vt-mom"><path d="'+pos+'" fill="'+G.hc+'" opacity=".85"/><path d="'+neg+'" fill="'+G.ac+'" opacity=".85"/><line x1="0" x2="'+W+'" y1="'+y0+'" y2="'+y0+'" stroke="rgba(255,255,255,.4)"/>'+[1,2,3].map(i=>'<line x1="'+X(720*i)+'" x2="'+X(720*i)+'" y1="0" y2="'+H+'" stroke="rgba(255,255,255,.12)" stroke-dasharray="3 3"/>').join('')+'</svg>'
   +'<div class="vt-k" style="margin-top:18px">Team stats</div><table class="vt-tbl vt-ts">'+row('FG',t=>t[0]+'/'+t[1]+' ('+Math.round(t[0]/Math.max(1,t[1])*100)+'%)')+row('3PT',t=>t[2]+'/'+t[3])+row('FT',t=>t[4]+'/'+t[5])+row('Rebounds',t=>t[6])+row('Assists',t=>t[7])+row('Turnovers',t=>t[8])+'</table>'}
function boxView(){
  const G=V.G;if(!G.box||!(G.box.H||[]).length)return '<div class="vt-msg">No box score yet.</div>';
  const sd=V.bside||'A',rows=[...G.box[sd]].sort((a,b)=>b[18]-a[18]||b[3]-a[3]);
  return '<div class="vt-fl"><button class="vt-day'+(sd==='A'?' on':'')+'" data-side="A">'+E(G.a)+'</button><button class="vt-day'+(sd==='H'?' on':'')+'" data-side="H">'+E(G.h)+'</button></div>'
  +'<div style="overflow-x:auto"><table class="vt-tbl"><tr><th>Player</th><th>R</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th><th>PF</th><th>FG</th><th>3P</th><th>FT</th><th>+/-</th></tr>'
  +rows.map(r=>'<tr class="vt-pr" data-perf="'+E(r[0])+'"><td><b>'+E(r[1])+'</b></td><td><span class="rtg'+(r[19]<0?' neg':'')+'">'+r[19]+'</span></td><td>'+r[3]+'</td><td><b>'+r[4]+'</b></td><td>'+r[5]+'</td><td>'+r[6]+'</td><td>'+r[7]+'</td><td>'+r[8]+'</td><td>'+r[9]+'</td><td>'+r[10]+'</td><td>'+r[11]+'-'+r[12]+'</td><td>'+r[13]+'-'+r[14]+'</td><td>'+r[15]+'-'+r[16]+'</td><td>'+(r[17]>0?'+':'')+r[17]+'</td></tr>').join('')+'</table></div>'
  +'<p class="vt-note">R is the performance rating: game score scaled, boosted in close games and trimmed in blowouts. Tap a player for his shot chart.</p>'}
function perfModal(pid){
  const G=V.G,rows=(G.pbp||[]).filter(r=>r.p===pid&&r.sp);
  const all=[...G.box.H,...G.box.A].find(r=>r[0]===pid);if(!all)return;
  const m=document.createElement('div');m.className='vt-modal';
  m.innerHTML='<div class="vt-pm"><div class="vt-k">Performance</div><h3>'+E(all[1])+' <span class="rtg">'+all[19]+'</span></h3><p class="vt-note">'+all[4]+' PTS · '+all[5]+' REB · '+all[6]+' AST · '+all[7]+' STL · '+all[8]+' BLK · '+all[11]+'-'+all[12]+' FG · '+all[3]+' min</p>'
   +(rows.length?shotChart(G,{id:'',p:pid,sp:[-9,-9]}):'<p class="vt-note">Shot locations are kept for recent games.</p>')+'<div style="text-align:center;margin-top:12px"><button class="vt-x" id="vtOk">Close</button></div></div>';
  root().appendChild(m);m.onclick=e=>{if(e.target===m)m.remove()};m.querySelector('#vtOk').onclick=()=>m.remove()}
/* ---------- polls ---------- */
function pollBlock(P){
  const c=P.card,m=P.mine||{},gid=P.gid,wid='wg_'+gid.replace(/\W/g,'');
  const fav=c.fav==='H'?P.h:P.a,line=c.line;
  const pb=(kind,pick,label)=>'<button class="vt-opt'+((m[kind]&&(m[kind].pick===pick||m[kind].pid===pick))?' on':'')+'" data-poll=\''+JSON.stringify({gid,kind,pick})+'\'>'+label+'</button>';
  return '<div class="vt-poll"><div class="vt-k">'+E(P.a)+' @ '+E(P.h)+'</div><div class="vt-pq">Who covers? <b>'+E(fav)+' by '+line+'</b></div>'
   +'<div class="vt-opts">'+pb('spread','A',E(P.a)+' '+(c.fav==='A'?'-':'+')+line)+pb('spread','H',E(P.h)+' '+(c.fav==='H'?'-':'+')+line)+'</div>'
   +'<label class="vt-note">Wager <input type="range" id="'+wid+'" min="10" max="100" step="10" value="'+((m.spread&&m.spread.wager)||10)+'"> karma (win it or lose it)</label>'
   +'<div class="vt-pq">Who scores the most points?</div><div class="vt-opts">'+c.top.map(t=>pb('top',t.pid,E(t.n)+' <small>'+E(t.t)+' · '+t.ppg+' ppg · +'+t.pay+'</small>')).join('')+'</div>'
   +'<div class="vt-pq">Who wins the second half?</div><div class="vt-opts">'+pb('h2','A',E(P.a))+pb('h2','H',E(P.h))+'</div>'
   +'<div class="vt-pq">Who wins the fourth quarter?</div><div class="vt-opts">'+pb('q4','A',E(P.a))+pb('q4','H',E(P.h))+'</div></div>'}
function pollsView(){
  const P=V.polls;if(!P)return '';
  return '<div class="vt-note" style="margin-bottom:12px">Pick before the game starts. A correct spread pick wins your wager in karma; a wrong one loses it. Every 1,000 karma pays 100 chips. You are '+P.next+' karma from the next payout.</div>'
   +(P.slate.length?'<div class="vt-pgrid">'+P.slate.map(pollBlock).join('')+'</div>':'<div class="vt-msg">No upcoming games to poll. Sim the day to settle your picks.</div>')
   +'<h4 class="vt-k" style="margin-top:22px">Settled</h4>'+(P.past.length?P.past.map(p=>'<div class="vt-feed"><div class="txt"><b>'+E(p.gid.split('|').slice(1).reverse().join(' @ '))+'</b> <span class="sc">final '+(p.final?p.final[1]+'-'+p.final[0]:'')+'</span><div class="sc">'+Object.entries(p.res).map(([k,v])=>({spread:'Spread',top:'Top scorer',h2:'2nd half',q4:'Q4'}[k])+': '+(v.ok?'<b style="color:#46d28a">':'<b style="color:#ff6b6b">')+(v.d>0?'+':'')+v.d+'</b>').join(' · ')+'</div></div></div>').join(''):'<p class="vt-note">Nothing settled yet.</p>')}
/* ---------- rankings / standings / profile ---------- */
function rankView(){
  const R=V.rank,rows=R.rows||[];
  const pill=(k,v,l)=>'<button class="vt-day'+(R[k]===v?' on':'')+'" data-rk="'+k+':'+v+'">'+l+'</button>';
  return '<div class="vt-fl">'+pill('kind','players','Players')+pill('kind','teams','Teams')+'<span style="width:14px"></span>'+pill('win',7,'7 days')+pill('win',30,'30 days')+pill('win',0,'Season')+'</div>'
   +'<p class="vt-note">Rankings sum every performance rating over the window.</p><table class="vt-tbl"><tr><th>#</th><th>'+(R.kind==='players'?'Player':'Team')+'</th><th>Team</th><th>GP</th><th>Rating</th></tr>'+rows.map((r,i)=>'<tr><td>'+(i+1)+'</td><td><b>'+E(r.n)+'</b></td><td>'+E(r.t)+'</td><td>'+r.gp+'</td><td><span class="rtg">'+r.rating+'</span></td></tr>').join('')+'</table>'}
function tableView(){
  const T=V.table;if(!T)return '';
  return '<div class="vt-pgrid">'+Object.entries(T).map(([c,rows])=>'<div><div class="vt-k">'+E(c)+'ern Conference</div><table class="vt-tbl"><tr><th>#</th><th>Team</th><th>W</th><th>L</th><th>PCT</th><th>L10</th></tr>'+rows.map((t,i)=>'<tr><td>'+(i+1)+'</td><td><i class="vt-sw" style="background:'+t.color+'"></i><b>'+E(t.abbr)+'</b> <small>'+E(t.name)+'</small></td><td>'+t.w+'</td><td>'+t.l+'</td><td>'+(t.w+t.l?(t.w/(t.w+t.l)).toFixed(3).replace(/^0/,''):'.000')+'</td><td>'+t.last10+'-'+(Math.min(10,t.w+t.l)-t.last10)+'</td></tr>').join('')+'</table></div>').join('')+'</div>'}
function meView(){
  const S=V.st,U=[[1000,'Profile banner'],[5000,'Flair emoji'],[10000,'10k role'],[50000,'Super upvote']];
  return '<div class="vt-pgrid"><div class="vt-poll"><div class="vt-k">Karma</div><div style="font-size:34px;font-weight:900">'+S.karma.toLocaleString()+'</div><p class="vt-note">'+S.next_k+' to the next 100-chip payout.</p>'
   +'<div class="vt-bar"><i style="width:'+((1000-S.next_k)/10)+'%"></i></div>'
   +'<h4 class="vt-k" style="margin-top:16px">Ways to earn</h4><ul class="vt-note"><li>Open a live game feed: +10 per game</li><li>Spread polls: win or lose your wager (10-100)</li><li>Top-scorer polls: +10 to +50 for a harder pick</li><li>Second-half and Q4 polls: +20</li><li>React to a play: +10 once a day</li><li>Comment: +10 once a day</li></ul>'
   +'<h4 class="vt-k">Milestones</h4><table class="vt-tbl">'+U.map(u=>'<tr><td>'+u[0].toLocaleString()+'</td><td>'+u[1]+'</td><td>'+(S.karma>=u[0]?'<b style="color:#46d28a">Unlocked</b>':'')+'</td></tr>').join('')+'</table></div>'
   +'<div class="vt-poll"><div class="vt-k">Chips</div><div style="font-size:34px;font-weight:900">'+S.chips.toLocaleString()+'</div><p class="vt-note">Chips buy card packs. You get them from karma payouts, a small daily payout, and your player cards.</p><h4 class="vt-k">Recent</h4>'
   +(S.ledger.length?S.ledger.map(l=>'<div class="vt-note">'+E(l[0])+' '+(l[1]>0?'+':'')+l[1]+'</div>').join(''):'<p class="vt-note">Nothing yet.</p>')+'</div></div>'}
/* ---------- cards (collect) ---------- */
function cardsView(){
  const C=[['packs','Packs'],['col','Collection'],['pl','Player cards'],['ach','Achievements'],['how','How cards work']];
  const sub='<div class="vt-fl">'+C.map(c=>'<button class="vt-day'+(V.ctab===c[0]?' on':'')+'" data-ct="'+c[0]+'">'+c[1]+'</button>').join('')+'<span class="vt-note" style="margin-left:auto;align-self:center">'+V.st.owned+' cards · '+V.st.in_circ+' plays in circulation</span></div>';
  if(!V.col)return sub;
  return sub+({packs,col:colView,pl:plView,ach:achView,how:howView})[V.ctab]()}
function packs(){
  const S=V.st,teams=S.teams;
  const pl=(S.pplayers||[]).map(x=>[x[0],x[1]+' ('+x[2]+')']);
  return '<p class="vt-note">Packs draw from plays that are already in circulation and that you do not own. Odds favor common plays; the rarest traits come up rarely. You earn chips from a small daily payout and from your player cards each game.</p><div class="vt-packs">'+Object.entries(S.packs).map(([k,p])=>{
    let sel='';if(k==='player')sel='<select id="sel_player">'+pl.map(x=>'<option value="'+E(x[0])+'">'+E(x[1])+'</option>').join('')+'</select>';
    if(k==='team')sel='<select id="sel_team">'+teams.map(t=>'<option'+(t===S.my?' selected':'')+'>'+t+'</option>').join('')+'</select>';
    if(k==='game')sel='<select id="sel_game">'+(S.games.length?S.games.map(g=>'<option value="'+E(g.g)+'">'+E(g.label)+'</option>').join(''):'<option value="">No games yet</option>')+'</select>';
    return '<div class="vt-pack"><h3>'+p.label+' pack</h3><p>'+p.blurb+'</p>'+sel+'<button class="vt-buy" data-buy="'+k+'"'+(S.chips<p.price?' disabled':'')+'>Open for '+p.price+' chips</button></div>'}).join('')+'</div>'}
async function buy(k){
  const b={kind:k};const g=id=>{const e=document.getElementById(id);return e&&e.value};
  if(k==='player')b.pid=g('sel_player');if(k==='team')b.team=g('sel_team');if(k==='game')b.game=g('sel_game');
  const r=await jpost('/api/vault/open',b);if(r.error){alert(r.error);return}
  V.col=null;await loadState();reveal(r.cards,(V.st.packs[k].label)+' pack')}
function reveal(cards,title){
  const m=document.createElement('div');m.className='vt-modal';
  m.innerHTML='<div><div class="vt-k" style="text-align:center">'+E(title)+'</div><div class="vt-reveal">'+cards.map((c,i)=>card(c).replace('class="vt-card','style="animation-delay:'+i*.25+'s" class="vt-card')).join('')+'</div><div style="text-align:center;margin-top:18px"><button class="vt-x" id="vtOk">Done</button></div></div>';
  root().appendChild(m);m.querySelector('#vtOk').onclick=()=>m.remove()}
function allCards(){return [...(V.col&&V.col.cards||[])]}
function inspect(id){
  const c=allCards().find(x=>x.id===id);if(!c)return;
  const m=document.createElement('div');m.className='vt-modal';
  m.innerHTML='<div style="width:340px;max-width:92vw">'+card(c,true)+'<div style="text-align:center;margin-top:14px;display:flex;gap:8px;justify-content:center"><button class="vt-x" id="vtOk">Close</button>'+(c.sn?'<button class="vt-x" id="vtU">'+(c.untouch?'Remove untouchable':'Mark untouchable')+'</button>':'')+'</div><p class="vt-note" style="margin-top:12px">'+E(c.date)+' · '+E(c.t)+' vs '+E(c.o)+' · rarity comes from the traits, rating from how much the play moved the win odds.</p></div>';
  root().appendChild(m);m.onclick=e=>{if(e.target===m)m.remove()};m.querySelector('#vtOk').onclick=()=>m.remove();
  const u=m.querySelector('#vtU');if(u)u.onclick=async()=>{const r=await jpost('/api/vault/untouch',{id:c.id});if(r.error)alert(r.error);m.remove();V.col=null;draw()}}
function colView(){
  const C=V.col,f=V.f;let cs=C.cards.filter(c=>(f.cat==='all'||c.cat===f.cat)&&(f.rar==='all'||c.rar===f.rar)&&(!f.q||(c.n+' '+c.w+' '+c.t).toLowerCase().includes(f.q.toLowerCase())));
  const opt=(a,v)=>a.map(x=>'<option value="'+x[0]+'"'+(v===x[0]?' selected':'')+'>'+x[1]+'</option>').join('');
  let h='';
  if(C.prestige.length)h+='<div class="vt-k">Ready for prestige (three of the same play combine into one card at 3x the rating)</div>'+C.prestige.map(p=>'<div class="vt-feed"><div class="txt"><b>'+E(p.n)+'</b> '+E(p.w)+' <span class="vt-tag">'+p.have+' owned</span></div><button class="vt-x" data-pres="'+p.ids.join('|')+'">Combine 3</button></div>').join('');
  h+='<div style="display:flex;gap:8px;margin:10px 0 16px;flex-wrap:wrap"><select class="vt-f vt-x" data-f="cat">'+opt([['all','All categories'],...C.cats.map(c=>[c,c]),['performance','performance']],f.cat)+'</select><select class="vt-f vt-x" data-f="rar">'+opt([['all','All rarities'],['common','Common'],['uncommon','Uncommon'],['rare','Rare'],['epic','Epic'],['legendary','Legendary']],f.rar)+'</select></div>';
  return h+(cs.length?'<div class="vt-grid">'+cs.map(c=>card(c)).join('')+'</div>':'<div class="vt-msg">No cards yet. Open a pack.</div>')}
function plView(){
  const P=V.col.players,T=V.st.tiers;
  return '<p class="vt-note">A player card levels up from the total rating of every card you own for that player in a season. Higher tiers multiply the chips he earns for you after each game (playoffs pay double). Tap a card to edit his photo, name and more.</p>'
  +(P.length?'<div class="vt-pcs">'+P.map(pcard).join('')+'</div>':'<div class="vt-msg">Collect a play or performance card to start a player card.</div>')
  +'<h4 class="vt-k" style="margin-top:22px">Tiers</h4><table class="vt-tbl"><tr><th>Tier</th><th>Total rating</th><th>Multiplier</th></tr>'+T.map(t=>'<tr><td>'+t.name+'</td><td>'+t.at+'</td><td>'+t.mult+'x</td></tr>').join('')+'</table>'}
function pcard(p,live){
  const e=live||p.edit||{},col=e.color||p.color,nm=e.name||p.n,ini=nm.split(' ').map(x=>x[0]).slice(0,2).join('');
  return '<div class="vt-pcard" data-pc="'+E(p.season+'|'+p.pid)+'" style="--tc:'+col+'"><div class="ph">'+(e.img?'<img src="'+e.img+'" alt="">':'<span>'+E(ini)+'</span>')+'<em class="tier">'+E(p.tier)+' · '+p.mult+'x</em></div>'
   +'<div class="nm">'+E(nm)+'</div>'+(e.nick?'<div class="nk">"'+E(e.nick)+'"</div>':'')+'<div class="mt">'+E(p.t)+(e.num?' · #'+E(e.num):'')+(e.pos?' · '+E(e.pos):'')+' · '+E(p.slabel)+'</div>'
   +(e.note?'<div class="bio">'+E(e.note)+'</div>':'')
   +'<div class="lv"><div class="vt-bar"><i style="width:'+(p.next?Math.min(100,p.total/p.next*100):100)+'%"></i></div><small>'+p.total+(p.next?' / '+p.next+' to '+p.nexttier:' (max)')+' · '+p.count+' cards</small></div></div>'}
function shrink(file,cb){
  const rd=new FileReader();rd.onload=()=>{const im=new Image();im.onload=()=>{const s=320,c=document.createElement('canvas');c.width=s;c.height=s;const x=c.getContext('2d'),m=Math.min(im.width,im.height);x.drawImage(im,(im.width-m)/2,(im.height-m)/2,m,m,0,0,s,s);cb(c.toDataURL('image/jpeg',.82))};im.src=rd.result};rd.readAsDataURL(file)}
function pcEditor(key){
  const[season,pid]=key.split('|'),p=V.col.players.find(x=>x.season===season&&x.pid===pid);if(!p)return;
  const e={...(p.edit||{})};
  const m=document.createElement('div');m.className='vt-modal';
  const render=()=>{m.innerHTML='<div class="vt-pm vt-pe"><div class="vt-k">Edit player card</div><div class="pv">'+pcard(p,e)+'</div>'
    +'<div class="fr"><label>Name<input class="vt-in" data-f="name" value="'+E(e.name||'')+'" placeholder="'+E(p.n)+'" maxlength="40"></label><label>Nickname<input class="vt-in" data-f="nick" value="'+E(e.nick||'')+'" maxlength="40"></label>'
    +'<label>Number<input class="vt-in" data-f="num" value="'+E(e.num||'')+'" maxlength="3"></label><label>Position<input class="vt-in" data-f="pos" value="'+E(e.pos||'')+'" maxlength="6"></label>'
    +'<label>Accent color<input type="color" class="vt-in" data-f="color" value="'+(e.color&&e.color.length===7?e.color:'#4b9cd3')+'"></label><label>Bio line<input class="vt-in" data-f="note" value="'+E(e.note||'')+'" maxlength="140"></label></div>'
    +'<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><label class="vt-x" style="cursor:pointer">Upload photo<input type="file" accept="image/*" id="pcF" hidden></label><button class="vt-x" id="pcRmImg">Remove photo</button><span style="flex:1"></span><button class="vt-x" id="pcReset">Reset card</button><button class="vt-x" id="pcCancel">Cancel</button><button class="vt-buy" id="pcSave" style="padding:8px 16px;border-radius:10px">Save</button></div></div>';
    m.querySelectorAll('.vt-in[data-f]').forEach(i=>i.oninput=()=>{e[i.dataset.f]=i.value;const pv=m.querySelector('.pv');const keep=document.activeElement&&document.activeElement.dataset.f;pv.innerHTML=pcard(p,e)});
    m.querySelector('#pcF').onchange=ev=>{const f=ev.target.files[0];if(f)shrink(f,d=>{e.img=d;render()})};
    m.querySelector('#pcRmImg').onclick=()=>{e.img=null;render()};
    m.querySelector('#pcCancel').onclick=()=>m.remove();
    m.querySelector('#pcReset').onclick=async()=>{await jpost('/api/vault/pcard',{season,pid,reset:1});V.col=await jget('/api/vault/collection');m.remove();draw()};
    m.querySelector('#pcSave').onclick=async()=>{const b={season,pid,name:e.name||'',nick:e.nick||'',num:e.num||'',pos:e.pos||'',color:e.color||'',note:e.note||'',img:e.img||''};const x=await jpost('/api/vault/pcard',b);if(x.error){alert(x.error);return}V.col=await jget('/api/vault/collection');m.remove();draw()}};
  render();root().appendChild(m)}
function achView(){
  const C=V.col;
  return '<p class="vt-note">Fill all five categories for a team. A red dot means you hold a play card of that category from that team.</p><div class="vt-ach"><span></span>'+C.cats.map(c=>'<b>'+c.toUpperCase()+'</b>').join('')+C.ach.map(a=>'<span><b style="color:var(--tx)">'+a.team+'</b></span>'+a.cats.map(o=>'<div class="vt-dot'+(o?' on':'')+'"></div>').join('')).join('')+'</div>'}
function howView(){
  const S=V.st;
  return '<div class="vt-note" style="max-width:820px"><p>Every game you sim leaves a trail of plays. The Vault keeps the notable ones and turns them into cards. Terms are worded the way Real words them: distance first, then traits, then the shot (<b>22\' Lead-taking off-steal two</b>, <b>37\' Lead-taking bomb</b>). Shot distance is not tracked by the sim, so it is drawn at random by shot type; threes over 30 feet are rare.</p>'
  +'<p><b>Rarity</b> comes from the traits. <b>Rating</b> comes from the moment: how much the play moved the team\'s win odds, so a play in a blowout rates -1 and a go-ahead basket in the last seconds rates up to 10.</p></div>'
  +'<h4 class="vt-k">Trait glossary</h4><table class="vt-tbl"><tr><th>Trait</th><th>Rarity</th><th>Where the term comes from</th></tr>'+S.traits.map(t=>'<tr><td><b>'+E(t.name)+'</b></td><td>'+['common','uncommon','rare','epic','legendary'][t.tier]+'</td><td>'+({confirmed:'Used by Real',user:'Real term, definition is this game\'s',invented:'This game\'s own'}[t.src])+'</td></tr>').join('')+'</table>'
  +'<p class="vt-note" style="margin-top:12px">Bomb: a made three of 30 feet or more. Snipe: a three of 28-29 feet. Dagger: a late shot (last 3:00) that pushes a winning team\'s lead to 4-14 and the other side never gets back within 2. Game-winning: the last lead-taking basket of the game, inside the last 90 seconds. Real does not publish its exact definitions, so these are this game\'s.</p>'}

})();
