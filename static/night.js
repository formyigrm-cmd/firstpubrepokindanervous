/* True Time: the slate plays on the wall clock (48 real minutes per game). Slate cards, live viewer, global alerts. Self-contained. */
(function(){
const $=s=>document.querySelector(s),E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const LV=window.LV;let B=null,timer=null,prev={},sigS='',V=null;
const mmss=s=>{s=Math.max(0,Math.ceil(s));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
function clockOf(g){if(g.state==='pre')return'Tips in '+mmss(g.tip_in);if(g.over||g.state==='final')return'Final'+(g.ot?' / OT':'');
  if(g.clock<=0.05&&g.q>1)return'End Q'+(g.q-1>4?'OT'+(g.q-5):g.q-1);return(g.q>4?'OT'+(g.q-4):'Q'+g.q)+' '+mmss(g.clock)}
const colorOf=ab=>{const S=window.SS&&SS.slate;let c='#19d3ff';(S?S.games:[]).forEach(x=>{if(x.home.abbr===ab)c=x.home.color;if(x.away.abbr===ab)c=x.away.color});return c};
const post=(p,b)=>api(p,b||{});
function sidOf(h,a){const g=(B&&B.games||[]).find(x=>x.home===h&&x.away===a);return g&&g.sid}
/* ---------- polling ---------- */
function need(){return window.SS&&SS.active&&SS.night}
async function poll(){
  if(!need()){stop();return}
  let b;try{b=await fetch('/api/hw/board',{headers:{'X-Mode':MODE}}).then(r=>r.json())}catch(e){return}
  B=b;alerts(b);paintSlate();if(V)viewTick();
  if(!b.night){stop();await window.loadSeason()}}
function start(){if(!timer){timer=setInterval(poll,1500);poll()}}
function stop(){if(timer){clearInterval(timer);timer=null}}
/* ---------- alerts (every screen) ---------- */
function alerts(b){
  (b.games||[]).forEach(g=>{const p=prev[g.sid];const o={home:{color:colorOf(g.home)},away:{color:colorOf(g.away)}};const sc=g.away+' '+g.as_+', '+g.home+' '+g.hs;
    if(p){
      if(p.state==='pre'&&g.state==='live')LV.pop('tip','Tip-off',g.away+' at '+g.home,'Live now · True Time',o);
      if(p.state!=='final'&&g.state==='final'){const w=g.hs>g.as_?g.home:g.away,l=g.hs>g.as_?g.away:g.home;LV.pop('final','Final'+(g.ot?' · OT':''),w+' '+Math.max(g.hs,g.as_)+', '+l+' '+Math.min(g.hs,g.as_),g.mine?'Your game is final':'',o)}
      const cl=g.state==='live'&&g.q>=4&&g.clock<=180&&Math.abs(g.hs-g.as_)<=5&&(g.q>4||g.q===4);
      if(cl&&!p.cl)LV.pop('clutch','Clutch time',sc,clockOf(g)+' · one possession game',o);
      g.cl=cl;
      if(cl&&p.cl){const pl=Math.sign(p.hs-p.as_),nl=Math.sign(g.hs-g.as_);if(pl&&nl&&pl!==nl)LV.pop('clutch','Lead change',(nl>0?g.home:g.away)+' takes the lead',sc+' · '+clockOf(g),o)}
      if(g.state==='live'&&g.q>4&&p.q<=4)LV.pop('clutch','Overtime',sc,g.away+' at '+g.home+' is headed to overtime',o)}
    else g.cl=false;
    prev[g.sid]={state:g.state,hs:g.hs,as_:g.as_,q:g.q,cl:g.cl}})}
/* ---------- slate (Scores tab) ---------- */
function paintSlate(){const h=$('#lvSlate');if(!h||!B||!B.night)return;
  const sig=JSON.stringify(B.games.map(g=>[g.sid,g.state,g.hs,g.as_,g.q,Math.floor(g.clock),g.tip_in]));if(sig===sigS)return;sigS=sig;LV.slate()}
LV.slate=function(){
  let h=$('#lvSlate');const S=window.SS&&SS.slate;
  if(!window.SS||!SS.active||!S||SS.complete||!(S.games&&S.games.length)){if(h)h.remove();return}
  if(!h){h=E('div');h.id='lvSlate';const c=$('#sc-scores');c.insertBefore(h,c.firstChild)}
  const tt=SS.tt,night=SS.night&&B&&B.night,mineIn=S.games.some(g=>g.mine);
  let games=S.games.map(x=>Object.assign({},x));
  if(night)games=B.games.map(g=>{const x=S.games.find(s=>s.home.abbr===g.home&&s.away.abbr===g.away)||{home:{abbr:g.home,name:g.home,color:colorOf(g.home),rec:''},away:{abbr:g.away,name:g.away,color:colorOf(g.away),rec:''}};return Object.assign({},x,{live:g})});
  const live=night?B.games.filter(g=>g.state==='live').length:0;
  h.innerHTML='<div class="lvh"><h3>Today’s slate</h3><span class="lvs">'+games.length+' game'+(games.length>1?'s':'')+(night?' · <b class="lvlive">'+live+' live</b>':(tt?' · True Time is on':' · play any of them live'))+'</span><span class="lvsp"></span>'
    +'<button class="lvtt'+(tt?' on':'')+'" id="lvTT" title="True Time: every game runs in real time, 48 minutes, and you jump in to watch"><i></i>True Time</button>'
    +(tt&&!night?'<button class="pri" id="lvNight">▶ Start game night</button>':'')+(night?'<button id="lvSkip" title="Finish every game right now">Skip night</button>':'')
    +'<a class="lvhw" href="/hw'+(MODE==='gm'?'?mode=gm':'')+'" target="_blank" rel="noopener">Hardwood Wire ↗</a></div>'
    +'<div class="lvg"></div>'+(tt&&!night?'<div class="lvnote">True Time is on. Start the game night and the slate plays in real time: tip-off waves, 48 minutes per game, play-by-play at the real clock.</div>':(mineIn&&!tt?'<div class="lvnote">If you play another game live, your own game is simulated in the background.</div>':''));
  const g=h.querySelector('.lvg');
  games.forEach(x=>{const L=x.live,fin=L&&L.state==='final',lv=L&&L.state==='live';
    const c=E('div','lvc'+(x.mine?' mine':'')+(lv?' islive':'')+(fin?' fin':''));
    const sA=L&&L.state!=='pre'?L.as_:'',sH=L&&L.state!=='pre'?L.hs:'';
    c.innerHTML='<div class="tr'+(fin&&L.as_>L.hs?' w':'')+'"><span>'+esc(x.away.abbr)+'</span><small>'+esc(x.away.rec||'')+'</small><b>'+sA+'</b></div><div class="tr'+(fin&&L.hs>L.as_?' w':'')+'"><span>'+esc(x.home.abbr)+'</span><small>'+esc(x.home.rec||'')+'</small><b>'+sH+'</b></div>'
      +'<div class="tag'+(x.mine||lv?'':' ctx')+(lv?' lv':'')+'">'+(L?(lv?'<i class="ld"></i>':'')+esc(clockOf(L)):(x.mine?'★ Your game':esc(x.ctx||x.away.name+' at '+x.home.name)))+(L&&x.mine?' · ★ yours':'')+'</div>';
    c.style.setProperty('--c1',x.home.color);c.style.setProperty('--c2',x.away.color);
    let b;if(night)b=E('button',lv||fin?'pri':'',lv?'👁 Watch live':fin?'Replay box':'Preview');else if(tt)b=null;else b=E('button',x.mine?'pri':'','▶ Play live');
    if(b){b.onclick=()=>night?LV.watch(L.sid):window.playLive(x.home.abbr,x.away.abbr);c.appendChild(b)}g.appendChild(c)});
  $('#lvTT').onclick=()=>LV.setTT(!SS.tt);const n=$('#lvNight');if(n)n.onclick=()=>LV.startNight();const k=$('#lvSkip');if(k)k.onclick=()=>LV.skip()};
LV.setTT=async function(on){const r=await post('/api/season/truetime',{on});if(r.error)return toast(r.error);await window.loadSeason();toast(on?'True Time on. Games run in real time.':'True Time off.')};
LV.startNight=async function(go){const r=await post('/api/season/night/start');if(r.error)return toast(r.error);await window.loadSeason();start();await poll();return true};
LV.skip=async function(){const r=await post('/api/season/night/skip');if(r.error)return toast(r.error);if(V)LV.closeWatch();prev={};sigS='';await window.loadSeason();toast('Night skipped. Results are in.')};
/* from the postseason schedule or anywhere: watch if True Time, else play */
LV.go=async function(h,a){
  if(!SS.tt)return window.playLive(h,a);
  if(!SS.night){if(!await LV.startNight())return}
  if(!B)await poll();const sid=sidOf(h,a);if(sid)LV.watch(sid);else toast('That game is not on tonight’s slate.')};
/* ---------- live viewer ---------- */
LV.watch=function(sid){
  if(!V){V={sid,since:0,rows:[],busy:false};const o=E('div');o.id='lvView';
    o.innerHTML='<div class="vw"><div class="vt"><button id="vBack">← Back</button><div class="vtabs"></div><a id="vHW" target="_blank" rel="noopener">Open in Hardwood Wire ↗</a></div><div class="vsb"></div><div class="vbody"><div class="vpbp"><h4>Play-by-play <span>live</span></h4><div class="vlist"></div></div><div class="vbox"></div></div></div>';
    document.body.appendChild(o);document.body.style.overflow='hidden';$('#vBack').onclick=LV.closeWatch;o.addEventListener('keydown',e=>{if(e.key==='Escape')LV.closeWatch()});document.addEventListener('keydown',esc_)}
  V.sid=sid;V.since=0;V.last=null;$('#lvView .vlist').innerHTML='';$('#vHW').href='/hw'+(MODE==='gm'?'?mode=gm&':'?')+'#live-'+sid;viewTick(true)};
function esc_(e){if(e.key==='Escape'&&V)LV.closeWatch()}
LV.closeWatch=function(){const o=$('#lvView');if(o)o.remove();document.body.style.overflow='';document.removeEventListener('keydown',esc_);V=null};
async function viewTick(force){
  if(!V||V.busy)return;V.busy=true;let d;
  try{d=await fetch('/api/hw/game?id='+encodeURIComponent(V.sid)+'&since='+V.since,{headers:{'X-Mode':MODE}}).then(r=>r.json())}catch(e){V.busy=false;return}
  V.busy=false;if(!V||d.error)return;
  const tabs=$('#lvView .vtabs');if(B&&(force||!tabs.children.length||tabs.dataset.n!==String(B.games.length))){tabs.dataset.n=B.games.length;tabs.innerHTML='';B.games.forEach(g=>{const b=E('button',g.sid===V.sid?'on':'','<span>'+esc(g.away)+' '+(g.state==='pre'?'':g.as_)+'</span><span>'+esc(g.home)+' '+(g.state==='pre'?'':g.hs)+'</span><small>'+esc(clockOf(g))+'</small>');b.onclick=()=>LV.watch(g.sid);tabs.appendChild(b)})}
  else if(B){[...tabs.children].forEach((b,i)=>{const g=B.games[i];if(g){b.innerHTML='<span>'+esc(g.away)+' '+(g.state==='pre'?'':g.as_)+'</span><span>'+esc(g.home)+' '+(g.state==='pre'?'':g.hs)+'</span><small>'+esc(clockOf(g))+'</small>';b.className=g.sid===V.sid?'on':''}})}
  const T=d.teams,sc=d.score,A=T.A,H=T.H,live=d.state==='live';
  const info=d.state==='pre'?'Tips in '+mmss((B&&B.games.find(g=>g.sid===V.sid)||{}).tip_in||0):d.over?'Final'+(d.ot?' / OT':''):(d.clock<=0.05&&d.q>1?'End Q'+(d.q-1):(d.q>4?'OT'+(d.q-4):'Q'+d.q)+' '+mmss(d.clock));
  const wp=Math.round(d.wp*100);
  $('#lvView .vsb').innerHTML='<div class="vteam" style="--c:'+A.color+'"><b>'+esc(A.abbr)+'</b><span>'+esc(A.name)+'</span><small>'+esc(A.rec)+'</small></div><div class="vsc'+(sc.A>sc.H?' lead':'')+'">'+sc.A+'</div>'
    +'<div class="vmid">'+(live?'<i class="ld"></i>':'')+'<b>'+esc(info)+'</b><small>'+(d.state==='pre'?'True Time · real clock':'Win prob '+(wp>=50?H.abbr+' '+wp:A.abbr+' '+(100-wp))+'%')+'</small></div>'
    +'<div class="vsc'+(sc.H>sc.A?' lead':'')+'">'+sc.H+'</div><div class="vteam" style="--c:'+H.color+'"><b>'+esc(H.abbr)+'</b><span>'+esc(H.name)+'</span><small>'+esc(H.rec)+'</small></div>'
    +'<div class="vwp"><i style="width:'+(100-wp)+'%;background:'+A.color+'"></i><i style="width:'+wp+'%;background:'+H.color+'"></i></div>';
  const list=$('#lvView .vlist');d.events.slice().forEach(e=>{const r=E('div','pe'+(e.pts?' sc':'')+(e.kind==='end'||e.kind==='start'?' mk':''),'<time>'+(e.kind==='start'?'':'Q'+e.q+' '+esc(e.clock))+'</time><span>'+esc(e.text)+'</span><b>'+(e.score?e.score[1]+'-'+e.score[0]:'')+'</b>');list.insertBefore(r,list.firstChild)});
  while(list.children.length>300)list.lastChild.remove();V.since=d.next;
  const tb=(rows,tm)=>'<table><thead><tr><th class="l">'+esc(tm.abbr)+'</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>FG</th><th>3P</th></tr></thead><tbody>'+rows.slice(0,10).map(p=>'<tr class="'+(p.on?'on':'')+'"><td class="l">'+(p.on?'<i class="ld sm"></i>':'')+esc(p.name)+' <small>'+esc(p.pos)+'</small></td><td>'+Math.round(p.min)+'</td><td><b>'+p.pts+'</b></td><td>'+p.reb+'</td><td>'+p.ast+'</td><td>'+p.fgm+'-'+p.fga+'</td><td>'+p.tpm+'-'+p.tpa+'</td></tr>').join('')+'</tbody></table>';
  $('#lvView .vbox').innerHTML=d.state==='pre'?'<div class="vpre">Waiting for tip-off.<br><small>The game clock runs 1:1 with the real clock once it starts.</small></div>':tb(d.rows.A,A)+tb(d.rows.H,H)}
/* ---------- Season controls: the True Time switch ---------- */
function ctl(){const c=$('#sTT');if(!c||!window.SS)return;c.classList.toggle('on',!!SS.tt);c.title=SS.tt?'True Time is on. Games run on the real clock.':'Turn on True Time to watch games in real time';const n=$('#sNight');if(n){n.classList.toggle('hide',!SS.night);n.textContent=SS.night?'● Game night live':''}}
const _ls=window.loadSeason;window.loadSeason=async function(){const x=await _ls.apply(this,arguments);try{ctl();if(SS.night)start();else{stop();B=null;sigS=''}LV.slate()}catch(e){console.error(e)}return x};
document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('#sTT');if(t)LV.setTT(!SS.tt)});
})();
