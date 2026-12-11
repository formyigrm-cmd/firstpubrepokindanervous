/* Live slate + multi-game scoreboard. Replays the day's other games (pre-simulated server-side) against the clock of the game being played live. */
(function(){
const $=s=>document.querySelector(s);
const E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const LV={gid:null,oth:[],popOn:true,col:false,last:0};
try{LV.popOn=localStorage.getItem('lv_pop')!=='0';LV.col=localStorage.getItem('lv_col')==='1'}catch(e){}
const elapsed=s=>{if(s.over)return 1e9;const z=s.sec<=0.05; /* between quarters the engine shows the next quarter with 0.0 left: that is the end of the previous one */ return s.q<=4?(s.q-1)*720+(z?0:720-s.sec):2880+(s.q-5)*300+(z?0:300-s.sec)};
function qc(t,total){ // elapsed -> "Q3 4:12"
  if(t>=total)return 'FINAL';let q,r;
  if(t<2880){q=Math.floor(t/720)+1;r=720-(t-(q-1)*720)}else{const o=Math.floor((t-2880)/300);q='OT'+(o+1);r=300-(t-2880-o*300)}
  r=Math.max(0,Math.ceil(r));return (typeof q==='number'?'Q'+q:q)+' '+Math.floor(r/60)+':'+String(r%60).padStart(2,'0')}
function inClutch(t,hs,as){const rem=t<2880?2880-t:300-((t-2880)%300);return t>=2640&&rem<=180&&Math.abs(hs-as)<=5}
function pop(kind,k,t,s,o){
  if(!LV.popOn)return;let host=$('#lvPop');if(!host){host=E('div');host.id='lvPop';host.setAttribute('aria-live','polite');document.body.appendChild(host)}
  while(host.children.length>=4)host.lastChild.remove();
  const p=E('div','lvp '+kind,'<div class="bar"></div><div><div class="k">'+esc(k)+'</div><div class="t">'+esc(t)+'</div><div class="s">'+esc(s)+'</div></div>');
  if(o){p.style.setProperty('--c1',o.home.color);p.style.setProperty('--c2',o.away.color)}
  const kill=()=>{if(!p.isConnected)return;p.classList.add('out');setTimeout(()=>p.remove(),320)};
  p.onclick=kill;host.prepend(p);setTimeout(kill,kind==='final'?7500:5500)}
function build(){
  let st=$('#lvStrip');if(st)st.remove();if(!LV.oth.length)return;
  st=E('div'+'','');st.id='lvStrip';st.className=LV.col?'col':'';
  st.innerHTML='<div class="hd"><span class="dot"></span><span>Around the league · live</span><span class="sp"></span><button id="lvPopB" title="Pop-up alerts for finals, clutch finishes and runs">Alerts</button><button id="lvColB">'+(LV.col?'Show':'Hide')+'</button></div><div class="row"></div>';
  const row=st.querySelector('.row');
  LV.oth.forEach((o,i)=>{const t=E('div','lvt','<div class="fl"></div><div class="ln a"><span></span><i></i></div><div class="ln h"><span></span><i></i></div><div class="st"><span></span><b></b></div>');
    t.style.setProperty('--c1',o.home.color);t.style.setProperty('--c2',o.away.color);
    if(SS&&(o.home.abbr===SS.my||o.away.abbr===SS.my))t.classList.add('mine');
    t.querySelector('.a span').textContent=o.away.abbr;t.querySelector('.h span').textContent=o.home.abbr;o.el=t;o.i=0;o.hs=0;o.as=0;o.fin=false;o.cl=false;o.runK=0;row.appendChild(t)});
  const b=st.querySelector('#lvPopB');b.classList.toggle('off',!LV.popOn);
  b.onclick=()=>{LV.popOn=!LV.popOn;b.classList.toggle('off',!LV.popOn);try{localStorage.setItem('lv_pop',LV.popOn?'1':'0')}catch(e){}};
  st.querySelector('#lvColB').onclick=e=>{LV.col=!LV.col;st.classList.toggle('col',LV.col);e.target.textContent=LV.col?'Show':'Hide';try{localStorage.setItem('lv_col',LV.col?'1':'0')}catch(x){}};
  const host=$('#v-game');host.insertBefore(st,host.firstChild)}
function paint(o,t){
  const e=o.el,a=e.querySelector('.a i'),h=e.querySelector('.h i');
  if(a.textContent!==String(o.as)){a.textContent=o.as;a.classList.remove('bump');void a.offsetWidth;a.classList.add('bump')}
  if(h.textContent!==String(o.hs)){h.textContent=o.hs;h.classList.remove('bump');void h.offsetWidth;h.classList.add('bump')}
  e.querySelector('.a').classList.toggle('lead',o.as>=o.hs);e.querySelector('.h').classList.toggle('lead',o.hs>=o.as);
  e.classList.toggle('fin',o.fin);e.classList.toggle('clutch',o.cl&&!o.fin);
  const s=e.querySelector('.st');s.firstChild.textContent=o.fin?'Final'+(o.ot?' / OT':''):qc(t,o.total);
  s.lastChild.textContent=o.cl&&!o.fin?'Clutch':''}
function flash(o){const e=o.el;e.classList.remove('flash');void e.offsetWidth;e.classList.add('flash')}
LV.tick=function(){
  if(!snap||gid!==LV.gid||!LV.oth.length)return;
  const t=elapsed(snap),jump=t-LV.last>150;LV.last=t;let allDone=true;const fins=[];
  LV.oth.forEach(o=>{
    let moved=false,lc=false,scorer='';
    while(o.i<o.tl.length&&o.tl[o.i][0]<=t){const x=o.tl[o.i++],pl=o.hs-o.as;o.hs=x[1];o.as=x[2];moved=true;scorer=x[5];
      if(!jump){const nl=o.hs-o.as;if(pl!==0&&nl!==0&&(pl>0)!==(nl>0)&&x[0]>=2520&&Math.abs(nl)<=3)lc=true;
        // run tracking: points in the last 150s by one side
        o.runL=(o.runL||[]);o.runL.push([x[0],x[3],x[4]]);}}
    if(o.runL){o.runL=o.runL.filter(r=>t-r[0]<=150);
      const ph=o.runL.filter(r=>r[1]==='H').reduce((n,r)=>n+r[2],0),pa=o.runL.filter(r=>r[1]==='A').reduce((n,r)=>n+r[2],0);
      const k=(pa===0&&ph>=11)?'H':(ph===0&&pa>=11)?'A':'';
      if(k&&o.runK!==k&&!jump){o.runK=k;const tm=k==='H'?o.home:o.away;pop('run','Scoring run',tm.abbr+' on a '+(k==='H'?ph:pa)+'-0 run','vs '+(k==='H'?o.away:o.home).abbr+' · '+o.away.abbr+' '+o.as+', '+o.home.abbr+' '+o.hs,o)}
      else if(!k)o.runK=0}
    const cl=!o.fin&&t<o.total&&inClutch(t,o.hs,o.as);
    if(cl&&!o.cl&&!jump)pop('clutch','Clutch time',o.away.abbr+' '+o.as+', '+o.home.abbr+' '+o.hs,qc(t,o.total)+' · '+o.away.name+' at '+o.home.name,o);
    o.cl=cl;
    if(lc&&cl)pop('clutch','Lead change',(o.hs>o.as?o.home:o.away).abbr+' takes the lead'+(scorer?' · '+scorer:''),o.away.abbr+' '+o.as+', '+o.home.abbr+' '+o.hs+' · '+qc(t,o.total),o);
    if(((o.total<1e9&&t>=o.total)||(snap.over&&o.over))&&!o.fin){o.fin=true;fins.push(o);if(o.uhs!=null){o.hs=o.uhs;o.as=o.uas}}
    if(!o.fin)allDone=false;
    paint(o,t);if(moved)flash(o)});
  fins.forEach((o,i)=>setTimeout(()=>{const w=o.hs>o.as?o.home:o.away,l=o.hs>o.as?o.away:o.home;
    pop('final','Final'+(o.ot?' · OT':''),w.abbr+' '+Math.max(o.hs,o.as)+', '+l.abbr+' '+Math.min(o.hs,o.as),w.name+' beat '+l.name,o)},i*650));
  const st=$('#lvStrip');if(st)st.classList.toggle('done',allDone)};
LV.pop=pop;
// the server sends each other game's new scoring plays with every step; merge them into the running timeline
LV.merge=function(list){(list||[]).forEach(u=>{const o=LV.oth.find(x=>x.id===u.id);if(!o)return;
  if(u.tl&&u.tl.length)o.tl=o.tl.concat(u.tl);o.ot=u.ot;o.over=u.over;o.uhs=u.hs;o.uas=u.as_;if(u.total!=null)o.total=u.total});LV.tick()};
LV.start=function(r){
  LV.gid=r.id;LV.last=0;LV.oth=(r.others||[]).map(o=>Object.assign({},o,{as:0,tl:o.tl||[],i:0,total:o.total==null?1e9:o.total}));build();
  LV.oth.forEach(o=>{o.ot=o.ot;o.as=0});LV.tick()};
LV.clear=function(){LV.gid=null;LV.oth=[];const st=$('#lvStrip');if(st)st.remove()};
// slate on the Season screen
LV.slate=function(){
  let h=$('#lvSlate');const S=SS&&SS.slate;
  if(!SS||!SS.active||!S||!S.games||!S.games.length||SS.complete){if(h)h.remove();return}
  if(!h){h=E('div');h.id='lvSlate';const c=$('#sc-scores');c.insertBefore(h,c.firstChild)}
  const mineIn=S.games.some(g=>g.mine);
  h.innerHTML='<div class="lvh"><h3>Today’s slate</h3><span>'+S.games.length+' game'+(S.games.length>1?'s':'')+' · play any of them live; the rest of the slate runs alongside</span></div><div class="lvg"></div>'+(mineIn?'<div class="lvnote">If you play another game live, your own game is simulated in the background.</div>':'');
  const g=h.querySelector('.lvg');
  S.games.forEach(x=>{const c=E('div','lvc'+(x.mine?' mine':''),'<div class="tr"><span>'+esc(x.away.abbr)+'</span><small>'+esc(x.away.rec)+'</small></div><div class="tr"><span>'+esc(x.home.abbr)+'</span><small>'+esc(x.home.rec)+'</small></div><div class="tag'+(x.mine?'':' ctx')+'">'+(x.mine?'★ Your game':esc(x.ctx||x.away.name+' at '+x.home.name))+'</div>');
    c.style.setProperty('--c1',x.home.color);c.style.setProperty('--c2',x.away.color);
    const b=E('button',x.mine?'pri':'','▶ Play live');b.onclick=()=>window.playLive(x.home.abbr,x.away.abbr);c.appendChild(b);g.appendChild(c)})};
window.playLive=async function(home,away){
  const r=await api('/api/season/live',home?{home,away}:{});if(r.error)return toast(r.error);
  gid=r.id;evs=r.events;snap=r.snap;propRows=null;playing=false;$('#bets').innerHTML='';betSel=null;selSub=null;LV.start(r);render();show('game')};
window.LV=LV;
// hooks
const _r=window.render;window.render=function(){const x=_r.apply(this,arguments);try{LV.tick()}catch(e){console.error(e)}return x};
const _ls=window.loadSeason;window.loadSeason=async function(){const x=await _ls.apply(this,arguments);try{LV.slate()}catch(e){console.error(e)}return x};
const _sh=window.show;window.show=function(v){if(v==='game'&&gid!==LV.gid){const s=$('#lvStrip');if(s)s.remove()}return _sh.apply(this,arguments)};
})();
