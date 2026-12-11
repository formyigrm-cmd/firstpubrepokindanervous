'use strict';
/* Hardwood Wire, live layer. Reads straight from the running GM Lab server: league archive, live board,
   play-by-play, odds, best props, advanced stats and DailyDraft. */
const HWX=(()=>{
const Q=new URLSearchParams(location.search);
const X={mode:Q.get('mode')||'',base:(Q.get('api')||'').replace(/\/$/,''),board:null,odds:null,adv:null,advT:0,gp:null,day:null,my:null,timers:[],lg:null,online:false,fails:0};
const pad=n=>String(n).padStart(2,'0');
const mmss=s=>{s=Math.max(0,Math.round(s));return Math.floor(s/60)+':'+pad(s%60)};
const per=q=>q<=4?'Q'+q:(q===5?'OT':'OT'+(q-4));
const pct=(a,b)=>b>0?(100*a/b).toFixed(1):'–';
const sgn=n=>n>0?'+'+n:String(n);
const am=n=>n==null?'–':(n>0?'+'+n:String(n));
const dec=n=>n==null?'–':Number(n).toFixed(2);
function url(p){return X.base+p+(X.mode?(p.includes('?')?'&':'?')+'mode='+X.mode:'')}
async function j(p,body){const r=await fetch(url(p),body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const d=await r.json().catch(()=>({error:'Bad response'}));if(!r.ok&&!d.error)d.error='Request failed';return d}
const T=ab=>S&&S.byAbbrev[(ab||'').toUpperCase()]||null;
const bdg=ab=>badge(T(ab)||{abbrev:ab||'?',colors:['#4b5563']});
function tag(g){ // status line for a board row
  if(g.state==='live')return`<span class="lvtag"><i></i>${per(g.q)} ${mmss(g.clock)}</span>`;
  if(g.state==='pre')return`<span class="mute">Tip-off in ${mmss(g.tip_in)}</span>`;
  return`<span>Final${g.ot||g.q>4?(g.q>5?' / '+(g.q-4)+'OT':' / OT'):''}</span>`}
function stText(g){return g.state==='live'?per(g.q)+' '+mmss(g.clock):g.state==='pre'?'Tip '+mmss(g.tip_in):'Final'+(g.q>4?(g.q>5?' / '+(g.q-4)+'OT':' / OT'):'')}
const emptyLive=`<div class="empty"><b style="display:block;font:800 18px var(--display);color:var(--ink);margin-bottom:6px">No games in progress</b>Open GM Lab, go to Scores and turn on True Time, then start the game night, or press Play live on any game. Every game shows up here in real time.</div>`;

/* ---------- league data ---------- */
let leagueBusy=false;
X.loadLeague=async function(first){
  if(leagueBusy)return;leagueBusy=true;
  try{const raw=await j('/api/hw/league');if(raw.error)throw new Error(raw.error);
    X.my=raw.my;X.day=raw.day;build(normalize(raw),{});if(first)UI.season=S.defSeason;
    if(!first){const a=document.activeElement;const hn=(location.hash.slice(1)||'home').split('-')[0];if(!(a&&a.matches&&a.matches('input,select,textarea'))&&!X.lg&&!['live','odds','props','adv','dd'].includes(hn)){window.__keepScroll=true;render()}else renderChrome()}
  }finally{leagueBusy=false}};

/* ---------- board poll ---------- */
X.setStatus=function(){const el=$('#live');if(!el)return;const b=X.board;
  if(!X.online){el.textContent='Game offline';el.classList.remove('on');return}
  el.classList.add('on');
  el.textContent=b&&b.active?(b.tt?'True Time · ':'Live · ')+(b.games.filter(g=>g.state==='live').length)+' in progress':'Connected · day '+(b?b.day:'–')};
async function poll(){
  let wait=5000;
  try{const b=await j('/api/hw/board');if(b.error)throw new Error(b.error);
    const first=!X.board;X.online=true;X.fails=0;
    const gpChanged=X.gp!=null&&b.gp!==X.gp;
    X.board=b;X.gp=b.gp;
    X.setStatus();X.drawTicker();
    const lv=b.active?b.games.filter(g=>g.state==='live').length:0;
    const dot=document.querySelector('#nav a[href="#live"]');
    if(dot){const has=dot.querySelector('.ldot');if(lv&&!has)dot.insertAdjacentHTML('beforeend','<i class="ldot"></i>');if(!lv&&has)has.remove()}
    if(gpChanged||(X.day!=null&&b.day!==X.day&&!first)){X.day=b.day;X.loadLeague().catch(()=>{})}
    if(X.onBoard)X.onBoard(b);
    wait=b.active&&b.games.some(g=>g.state!=='final')?1500:(b.active?3000:6000);
  }catch(e){X.fails++;X.online=false;X.setStatus();wait=Math.min(15000,3000*X.fails)}
  setTimeout(poll,wait)}

/* ---------- ticker ---------- */
X.drawTicker=function(){
  const el=$('#ticker');if(!el||!S)return;const B=X.board;let h='';
  if(B&&B.active&&B.games.length){
    h=B.games.map(g=>{const pre=g.state==='pre',aw=g.as_>g.hs,hw=g.hs>g.as_;
      return`<a class="tk ${g.state==='live'?'lv':''} ${g.mine?'mine':''}" href="#live-${g.sid}"><small>${g.state==='live'?'<i class="ld"></i>':''}${esc(stText(g))}</small>
      <div class="${!pre&&hw?'lo':''}"><span>${esc(g.away)}</span><i>${pre?'':g.as_}</i></div><div class="${!pre&&aw?'lo':''}"><span>${esc(g.home)}</span><i>${pre?'':g.hs}</i></div></a>`}).join('')}
  else{const day=S.latestDay,gs=S.games.filter(g=>g.season===S.defSeason&&g.day===day);
    h=gs.length?gs.map(g=>{const[a,b]=g.teams,A=S.teams[a.tid]||{abbrev:'?'},Bt=S.teams[b.tid]||{abbrev:'?'};
      return`<a class="tk" href="#game-${g.gid}"><small>Final${g.ot?' / OT':''} · D${g.day}</small><div class="${a.pts>b.pts?'':'lo'}"><span>${esc(A.abbrev)}</span><i>${a.pts}</i></div><div class="${b.pts>a.pts?'':'lo'}"><span>${esc(Bt.abbrev)}</span><i>${b.pts}</i></div></a>`}).join(''):'<span class="tk none">No games played yet.</span>'}
  if(el.__h!==h){const sc=el.scrollLeft;el.innerHTML=h;el.scrollLeft=sc;el.__h=h}};

/* ---------- lifecycle ---------- */
X.leave=function(){for(const t of X.timers)clearInterval(t);X.timers=[];X.onBoard=null;X.lg=null};
X.every=(fn,ms)=>{X.timers.push(setInterval(fn,ms))};
X.homeLive=function(){const B=X.board;if(!B||!B.active||!B.games.length)return'';
  return`<div class="c12" id="homeLive">${panel(`<span class="lvh"><i class="ld"></i>${B.tt?'True Time · tonight':'Live now'}</span>`,`<div class="lgrid">${B.games.map(liveCard).join('')}</div>`,'<a href="#live">All live games</a>')}</div>`};

/* ---------- save file for sharing / AI summaries ---------- */
const SAVE_PROMPT='Here is a full export of a fictional basketball league. Summarise the season so far: the best and worst teams, the MVP, Rookie of the Year and Defensive Player of the Year races, the biggest surprises and disappointments, the best individual performances, and the main storylines. Use only the numbers in the file.';
const SAVE_LV=[['lite','Lite','Fits in any chat','Standings with net rating, league leaders, the top 150 scorers, injuries, playoffs, transactions and the last 40 results. Small enough to paste straight into ChatGPT or Claude.'],
 ['std','Stats only','Upload as a file','Everything above for every player, plus all rosters with ratings and the score of every game played. No box scores.'],
 ['full','Everything','Upload as a file','Every box score of every game as well. By the end of a season this is a very large file, so use it with a tool that accepts file uploads and long documents.']];
function viewSave(){const s=X.gp!=null?X.gp:0;
  return`<div class="grid"><div class="c12">${panel('Save your league','<div class="svp" style="padding-top:14px">Download your league as one plain text file (Markdown) with the standings, averages, advanced stats, rosters, injuries, playoffs, transactions and box scores as they stand right now. Send it to a friend, or give it to ChatGPT, Claude or any AI and ask it to summarise your season.</div><div class="sv">'+SAVE_LV.map(([k,t,sz,d])=>`<div class="svc"><span class="sz">${sz}</span><h3>${t}</h3><p>${d}</p><div class="row"><a class="btn" data-sv="${k}" href="${url('/api/hw/savefile?level='+k)}" download>Download .md</a><button class="btn ghost" data-cp="${k}">Copy text</button></div></div>`).join('')+`</div><div class="svp"><b style="color:var(--ink)">Then ask something like:</b><code id="svp">${SAVE_PROMPT}</code><button class="btn ghost" id="svcp">Copy this prompt</button> <span id="svmsg" class="mute"></span><div style="margin-top:12px">The file is a snapshot of your save at this moment, so download it again after you play more games. It is fictional data and is not linked back to your game.</div></div>`)}</div></div>`}
function bindSave(){const m=$('#svmsg');const say=t=>{if(m){m.textContent=t;setTimeout(()=>{if(m)m.textContent=''},2500)}};
  const copy=async t=>{try{await navigator.clipboard.writeText(t);return true}catch(e){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();let ok=false;try{ok=document.execCommand('copy')}catch(_){}a.remove();return ok}};
  document.querySelectorAll('[data-cp]').forEach(b=>b.onclick=async()=>{b.disabled=true;const o=b.textContent;b.textContent='Copying...';
    try{const r=await fetch(url('/api/hw/savefile?level='+b.dataset.cp));const t=await r.text();const ok=await copy(t);b.textContent=ok?'Copied ('+Math.round(t.length/1024)+' KB)':'Copy failed, use Download'}catch(e){b.textContent='Copy failed, use Download'}
    setTimeout(()=>{b.textContent=o;b.disabled=false},2600)});
  const cp=$('#svcp');if(cp)cp.onclick=async()=>{say(await copy(SAVE_PROMPT)?'Prompt copied':'Copy failed')}}

/* ---------- Ask: plain-English stat questions ---------- */
const ASK_EX=['Who leads the league in points per game?','Most assists in a game','Who has the most 30 point games?','Best 3-point percentage','Which team has the best record?','Best defense in the league','Most triple-doubles','Most steals'];
function viewAsk(){return`<div class="grid"><div class="c12">${panel('Ask','<div class="ask"><form class="askb" id="askf"><input id="askq" type="search" autocomplete="off" placeholder="Ask about your league: “Noel Fleming last 5 games”, “Knicks vs Lakers”, “most blocks”" value="'+esc(X.askq||'')+'"><button class="btn" type="submit">Ask</button></form><div class="chips" id="askc">'+ASK_EX.map(e=>`<button type="button" data-q="${esc(e)}">${esc(e)}</button>`).join('')+'</div><div class="askr" id="askr"></div></div>')}</div></div>`}
function askCell(c){return Array.isArray(c)?`<a href="${esc(c[1])}">${esc(c[0])}</a>`:esc(c)}
function askDraw(r){const el=$('#askr');if(!el)return;
  const num=v=>typeof v==='string'&&/^[-+0-9.,%\/]+$/.test(v);
  const tbl=r.rows&&r.rows.length?`<div class="askw"><table class="askt${['leaders','teams','games','best'].includes(r.kind)?' top':''}"><thead><tr>${r.cols.map((c,i)=>`<th class="${num((r.rows[0]||[])[i])?'n':''}">${askCell(c)}</th>`).join('')}</tr></thead><tbody>${r.rows.map(rw=>`<tr>${rw.map(c=>`<td class="${num(c)?'n':''}">${askCell(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'';
  el.innerHTML=`<div class="hd">${esc(r.headline)}</div>${r.sub?`<div class="sb">${esc(r.sub)}</div>`:''}${tbl}${r.chips&&r.chips.length?`<div class="chips">${r.chips.map(e=>`<button type="button" data-q="${esc(e)}">${esc(e)}</button>`).join('')}</div>`:''}`;
  el.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>askGo(b.dataset.q))}
async function askGo(q){q=(q||'').trim();if(!q)return;X.askq=q;const i=$('#askq');if(i)i.value=q;
  const r=await j('/api/hw/ask?q='+encodeURIComponent(q));if(r.error){askDraw({headline:'Could not reach the game.',sub:r.error,cols:[],rows:[]});return}askDraw(r)}
function bindAsk(){const f=$('#askf');if(!f)return;f.onsubmit=e=>{e.preventDefault();askGo($('#askq').value)};
  $('#askc').querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>askGo(b.dataset.q));if(X.askq)askGo(X.askq);else{const i=$('#askq');if(i)i.focus()}}
X.view=async function(name,arg){
  switch(name){case'live':return arg?viewLiveGame(arg):viewLiveList();case'odds':return viewOdds();case'props':return viewProps();case'adv':return viewAdv(arg);case'dd':return viewDD(arg);case'save':return viewSave();case'ask':return viewAsk();}
  return null};
X.after=function(name,arg){
  if(name==='live'){if(arg)startGame(arg);else{X.onBoard=()=>{const e=$('#lgrid');if(e)paintList()}}}
  else if(name==='odds')startOdds();else if(name==='props')startProps();else if(name==='adv')bindAdv();else if(name==='dd')startDD();else if(name==='save')bindSave();else if(name==='ask')bindAsk();
  else if(name==='home'||name===''){X.onBoard=b=>{const e=$('#homeLive');if(e&&b.active)e.querySelector('.lgrid')&&(e.querySelector('.lgrid').innerHTML=b.games.map(liveCard).join(''))}}
  else if(name==='player')advPlayer(+arg);else if(name==='team')advTeam(+arg)};

/* ---------- live cards ---------- */
function liveCard(g){
  const pre=g.state==='pre',aw=g.as_>g.hs,hw=g.hs>g.as_;
  const row=(ab,sc,win)=>`<div class="r ${!pre&&!win&&g.state==='final'?'lo':''}">${bdg(ab)}<span class="n">${esc((T(ab)||{full:ab}).full)}</span><b>${pre?'–':sc}</b></div>`;
  return`<a class="gc lc ${g.state} ${g.mine?'mine':''}" href="#live-${g.sid}"><div class="st">${tag(g)}<span>${g.mine?'<b class="you">YOUR GAME</b>':(g.mode==='night'?'':'')}</span></div>
  ${row(g.away,g.as_,aw)}${row(g.home,g.hs,hw)}
  <div class="wpb" title="Win probability"><i style="width:${Math.round((1-g.wp)*100)}%"></i><b style="width:${Math.round(g.wp*100)}%"></b></div>
  <div class="tp"><span>${esc(g.away)} ${Math.round((1-g.wp)*100)}%</span><span>${g.state==='final'?'Open box score':g.state==='pre'?'Preview':'Watch live'} →</span><span>${Math.round(g.wp*100)}% ${esc(g.home)}</span></div></a>`}
function viewLiveList(){const B=X.board;
  return`<div class="grid"><div class="c12">${panel('Live scoreboard',`<div id="lgrid" class="pb">${B&&B.active&&B.games.length?'':emptyLive}</div>`,'<a href="#odds">Odds</a>')}</div></div>`}
function paintList(){const B=X.board,e=$('#lgrid');if(!e||!B)return;
  if(!B.active||!B.games.length){e.innerHTML=emptyLive;return}
  const sec=(t,l)=>l.length?`<h3 class="sec">${t}<span>${l.length}</span></h3><div class="lgrid">${l.map(liveCard).join('')}</div>`:'';
  e.innerHTML=(B.tt?`<div class="banner"><b>True Time</b> · ${esc(B.date||'')}. Games run at real NBA speed, 48 minutes each, and tip off in waves like a real night.</div>`:'')+
    sec('In progress',B.games.filter(g=>g.state==='live'))+sec('Starting soon',B.games.filter(g=>g.state==='pre'))+sec('Final',B.games.filter(g=>g.state==='final'))}

/* ---------- live game ---------- */
function viewLiveGame(sid){
  X.lg={sid,since:0,ev:[],d:null,tab:'pbp',scoring:false,wps:[],gone:false};
  return`<div id="lgPage"><div class="panel"><div id="lgHead" class="lgh"><div class="empty">Loading game…</div></div></div>
  <div class="lgt" id="lgTabs">${[['pbp','Play-by-play'],['box','Box score'],['team','Team stats'],['adv','Advanced'],['flow','Game flow']].map(([k,l])=>`<button data-t="${k}" class="${k==='pbp'?'on':''}">${l}</button>`).join('')}</div>
  <div id="lgBody" class="pb"></div></div>`}
async function startGame(sid){
  const L=X.lg;if(!L)return;
  $('#lgTabs').onclick=e=>{const b=e.target.closest('button[data-t]');if(!b)return;L.tab=b.dataset.t;for(const x of $('#lgTabs').children)x.classList.toggle('on',x===b);paintGame(true)};
  $('#lgBody').onclick=e=>{const b=e.target.closest('[data-sc]');if(b){L.scoring=!L.scoring;paintGame(true)}};
  async function pull(){
    if(X.lg!==L)return;
    const d=await j(`/api/hw/game?id=${encodeURIComponent(sid)}&since=${L.since}`);
    if(X.lg!==L)return;
    if(d.error){L.gone=true;archived(sid);return}
    L.since=d.next;if(d.events.length)L.ev.push(...d.events);L.d=d;
    if(d.state==='live'){L.wps.push(d.wp)}
    paintGame();
    if(d.state==='final'){L.done=true;X.loadLeague().catch(()=>{})}}
  await pull().catch(()=>{});
  X.every(async()=>{if(X.lg!==L||L.gone||L.done)return;try{await pull()}catch(e){}},1200);
  X.every(async()=>{if(X.lg!==L)return;try{const o=await j('/api/hw/odds');if(!o.error){X.odds=o;if(L.d)paintHead()}}catch(e){}},4000)}
function archived(sid){
  const m=/^[A-Z]?\d+-([A-Z]+)-([A-Z]+)$/.exec(sid),h=m&&T(m[1]),a=m&&T(m[2]);
  let g=null;if(h&&a)g=[...S.games].reverse().find(x=>x.teams[0].tid===h.tid&&x.teams[1].tid===a.tid||x.teams[0].tid===a.tid&&x.teams[1].tid===h.tid);
  const el=$('#lgHead');if(el)el.innerHTML=`<div class="empty"><b style="display:block;font:800 18px var(--display);color:var(--ink);margin-bottom:6px">This game is no longer live</b>${g?`It has been archived. <a href="#game-${g.gid}"><b>Open the final box score →</b></a>`:'It finished and moved into the archive. Check <a href="#scores"><b>Scores</b></a>.'}</div>`;
  const b=$('#lgBody');if(b)b.innerHTML='';const t=$('#lgTabs');if(t)t.hidden=true}
function oddsFor(d){const o=X.odds;if(!o)return null;return o.games.find(x=>x.home===d.teams.H.abbr&&x.away===d.teams.A.abbr)||null}
function paintGame(force){const L=X.lg;if(!L||!L.d)return;paintHead();
  if(!force&&L.tab!=='pbp'&&L.tab!=='box'&&L.tab!=='team'&&L.tab!=='adv'&&L.tab!=='flow')return;
  paintBody()}
function paintHead(){const L=X.lg,d=L&&L.d;if(!d)return;const H=d.teams.H,A=d.teams.A,o=oddsFor(d),pre=d.state==='pre';
  const hp=Math.round(d.wp*100),sc=d.score;
  const qs=d.qs&&d.qs.length?`<div class="tw"><table class="qt"><thead><tr><th class="l"></th>${d.qs.map((_,i)=>`<th>${i<4?i+1:'OT'+(i-3)}</th>`).join('')}<th>T</th></tr></thead><tbody>
    <tr><td class="l">${esc(A.abbr)}</td>${d.qs.map(x=>`<td>${x[1]}</td>`).join('')}<td class="hi">${sc.A}</td></tr><tr><td class="l">${esc(H.abbr)}</td>${d.qs.map(x=>`<td>${x[0]}</td>`).join('')}<td class="hi">${sc.H}</td></tr></tbody></table></div>`:'';
  const side=(t,s,win)=>`<div class="lgs ${d.state==='final'&&!win?'lo':''}">${bdg(t.abbr)}<div><div class="nm"><a href="#team-${t.tid}">${esc(t.name)}</a></div><div class="muted sm">${esc(t.rec)} · TO ${t.to}${t.bonus?' · <b>BONUS</b>':''}</div></div><div class="big">${pre?'–':s}</div></div>`;
  const clock=d.state==='live'?`<div class="lgc"><span class="lvtag"><i></i>${per(d.q)}</span><b>${mmss(d.clock)}</b></div>`:d.state==='pre'?`<div class="lgc"><span class="mute">Tip-off</span><b>Soon</b></div>`:`<div class="lgc"><span>Final</span><b>${d.q>4?(d.q>5?(d.q-4)+'OT':'OT'):''}</b></div>`;
  $('#lgHead').innerHTML=`<div class="lgtop"><div class="tag hot">${d.mine?'YOUR GAME · ':''}${d.state==='live'?'Live':d.state==='pre'?'Preview':'Final'}</div><div class="muted sm">${d.lead_changes} lead changes · ${d.ties} ties</div></div>
  <div class="lgrow">${side(A,sc.A,sc.A>sc.H)}${clock}${side(H,sc.H,sc.H>sc.A)}</div>
  <div class="wpb big" title="Win probability"><i style="width:${100-hp}%;background:${safeColor(A.color)}"></i><b style="width:${hp}%;background:${safeColor(H.color)}"></b></div>
  <div class="tp"><span>${esc(A.abbr)} ${100-hp}%</span><span>Win probability</span><span>${hp}% ${esc(H.abbr)}</span></div>
  ${o?`<div class="oddsline"><span><small>${d.state==='live'?'LIVE ':''}MONEYLINE</small><b>${esc(A.abbr)} ${am(o.ml_away)}</b> <b>${esc(H.abbr)} ${am(o.ml_home)}</b></span><span><small>SPREAD</small><b>${esc(H.abbr)} ${fs(o.spread)}</b></span><span><small>TOTAL</small><b>${o.total}</b></span></div>`:''}${qs}`}
function paintBody(){const L=X.lg,d=L.d,b=$('#lgBody');if(!b)return;
  const sy=window.scrollY;
  if(L.tab==='pbp')b.innerHTML=pbp(L,d);else if(L.tab==='box')b.innerHTML=boxes(d);else if(L.tab==='team')b.innerHTML=teamStats(d);else if(L.tab==='adv')b.innerHTML=advBox(d);else b.innerHTML=flow(d,L)}
const KINDI={make:'●',miss:'○',turnover:'✕',steal:'✕',block:'▲',foul:'◆',sub:'⇄',timeout:'▮',rebound:'◌',start:'▶',end:'■',period:'■',jump:'▶',ft:'●'};
function pbp(L,d){
  let ev=L.ev.slice().reverse();const sc=ev.filter(e=>e.pts>0);const list=(L.scoring?sc:ev).slice(0,260);
  const H=d.teams.H.abbr,A=d.teams.A.abbr;
  return`<div class="ctl"><button class="chip ${L.scoring?'':'on'}" data-sc="0">All plays</button><button class="chip ${L.scoring?'on':''}" data-sc="1">Scoring plays</button><span class="muted sm">${L.ev.length} plays · updates every second</span></div>
  <div class="pbp">${list.map(e=>`<div class="pl ${e.pts>0?'sc':''} k-${esc(e.kind)}"><span class="pc">${esc(per(e.q))} ${esc(e.clock)}</span><span class="pt">${e.team?bdg(e.team):''}</span><span class="px">${esc(e.text)}</span><span class="ps">${e.score?`${e.score[1]}–${e.score[0]}`:''}</span></div>`).join('')||'<div class="empty">Waiting for tip-off.</div>'}</div>
  ${(L.scoring?sc:ev).length>260?'<div class="muted sm" style="padding:10px 0">Showing the latest 260 plays.</div>':''}
  <div class="muted sm" style="padding-top:8px">Score shown ${esc(A)}–${esc(H)}.</div>`}
const mfmt=m=>{const s=Math.round((m||0)*60);return Math.floor(s/60)+':'+pad(s%60)};
function boxT(d,side){const t=d.teams[side],rows=d.rows[side],tt=d.totals[side];
  return panel(`${esc(t.name)}`,`<div class="tw"><table><thead><tr><th class="l">Player</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th><th>PF</th><th>FG</th><th>3PT</th><th>FT</th><th>+/-</th></tr></thead><tbody>
  ${rows.map(r=>`<tr class="${r.on?'oncourt':''}"><td class="l">${r.on?'<i class="ld sm" title="On court"></i>':''}<a href="#player-${r.pid}">${esc(r.name)}</a> <span class="muted sm">${esc(r.pos)}</span></td><td>${mfmt(r.min)}</td><td class="hi">${r.pts}</td><td>${r.reb}</td><td>${r.ast}</td><td>${r.stl}</td><td>${r.blk}</td><td>${r.tov}</td><td>${r.pf}</td><td>${r.fgm}-${r.fga}</td><td>${r.tpm}-${r.tpa}</td><td>${r.ftm}-${r.fta}</td><td>${sgn(r.pm)}</td></tr>`).join('')}
  <tr class="tot"><td class="l">Team</td><td></td><td class="hi">${tt.pts}</td><td>${tt.reb}</td><td>${tt.ast}</td><td>${tt.stl}</td><td>${tt.blk}</td><td>${tt.tov}</td><td>${tt.pf}</td><td>${tt.fgm}-${tt.fga}</td><td>${tt.tpm}-${tt.tpa}</td><td>${tt.ftm}-${tt.fta}</td><td></td></tr></tbody></table></div>`)}
function boxes(d){return boxT(d,'A')+'<div style="height:28px"></div>'+boxT(d,'H')}
function bars(rows,d){const A=d.teams.A,H=d.teams.H;
  return rows.map(([l,a,b,f])=>{f=f||(x=>x);const n=+a+ +b||1;return`<div class="cmp"><b>${f(a)}</b><div class="mid"><span>${l}</span><div class="bar2"><i style="width:${100*a/n}%;background:${safeColor(A.color)}"></i><i style="width:${100*b/n}%;background:${safeColor(H.color)}"></i></div></div><b>${f(b)}</b></div>`}).join('')}
function teamStats(d){const a=d.totals.A,h=d.totals.H,A=d.teams.A,H=d.teams.H;const p=x=>x+'%';
  const rows=[['Field goals',a.fgm,h.fgm,x=>x],['FG%',+pct(a.fgm,a.fga),+pct(h.fgm,h.fga),p],['3-pointers',a.tpm,h.tpm],['3P%',+pct(a.tpm,a.tpa),+pct(h.tpm,h.tpa),p],['Free throws',a.ftm,h.ftm],['Rebounds',a.reb,h.reb],['Offensive rebounds',a.orb,h.orb],['Assists',a.ast,h.ast],['Turnovers',a.tov,h.tov],['Steals',a.stl,h.stl],['Blocks',a.blk,h.blk],['Points in the paint',a.paint,h.paint],['Fast-break points',a.fb,h.fb],['Second-chance points',a.second,h.second],['Points off turnovers',a.off_tov,h.off_tov],['Bench points',a.bench,h.bench],['Largest lead',a.largest_lead,h.largest_lead],['Fouls',a.pf,h.pf]];
  return panel('Team stats',`<div class="cmphead"><b>${esc(A.abbr)}</b><b>${esc(H.abbr)}</b></div>${bars(rows,d)}`)}
function ff(d,s){const t=d.totals[s],o=d.totals[s==='H'?'A':'H'],po=d.poss&&d.poss[s]||0,po2=d.poss&&d.poss[s==='H'?'A':'H']||0;
  const efg=t.fga?100*(t.fgm+.5*t.tpm)/t.fga:0,tov=100*t.tov/Math.max(1,t.fga+.44*t.fta+t.tov),orb=100*t.orb/Math.max(1,t.orb+o.drb),ftr=t.fga?100*t.fta/t.fga:0;
  const ts=100*t.pts/Math.max(1,2*(t.fga+.44*t.fta));
  return{efg,tov,orb,ftr,ts,ortg:po?100*t.pts/po:0,drtg:po2?100*o.pts/po2:0,pace:po}}
function advBox(d){const A=d.teams.A,H=d.teams.H,a=ff(d,'A'),h=ff(d,'H'),f=x=>x.toFixed(1);
  const rows=[['eFG%',a.efg,h.efg,f],['Turnover %',-a.tov,-h.tov,x=>f(-x)],['Off. rebound %',a.orb,h.orb,f],['FT rate (FTA/FGA)',a.ftr,h.ftr,f],['True shooting %',a.ts,h.ts,f],['Offensive rating',a.ortg,h.ortg,f],['Possessions',a.pace,h.pace,x=>Math.round(x)]];
  const four=panel('Four factors',`<div class="cmphead"><b>${esc(A.abbr)}</b><b>${esc(H.abbr)}</b></div>${rows.map(([l,x,y,fm])=>{const aa=Math.abs(x),bb=Math.abs(y),n=aa+bb||1;return`<div class="cmp"><b>${fm(x)}</b><div class="mid"><span>${l}</span><div class="bar2"><i style="width:${100*aa/n}%;background:${safeColor(A.color)}"></i><i style="width:${100*bb/n}%;background:${safeColor(H.color)}"></i></div></div><b>${fm(y)}</b></div>`}).join('')}`);
  const pl=s=>{const t=d.totals[s];const tm=d.rows[s].reduce((q,r)=>q+r.min,0)||1;
    return d.rows[s].filter(r=>r.min>0).map(r=>{const ts=r.pts/Math.max(1,2*(r.fga+.44*r.fta))*100,efg=r.fga?100*(r.fgm+.5*r.tpm)/r.fga:0;
      const usg=r.min>0?100*((r.fga+.44*r.fta+r.tov)*(tm/5))/(r.min*Math.max(1,t.fga+.44*t.fta+t.tov)):0;
      const gm=r.pts+.4*r.fgm-.7*r.fga-.4*(r.fta-r.ftm)+.7*r.orb+.3*(r.reb-r.orb)+r.stl+.7*r.ast+.7*r.blk-.4*r.pf-r.tov;
      return`<tr><td class="l"><a href="#player-${r.pid}">${esc(r.name)}</a></td><td>${mfmt(r.min)}</td><td>${r.fga?f(ts):'–'}</td><td>${r.fga?f(efg):'–'}</td><td>${f(usg)}</td><td>${f(gm)}</td><td>${r.ast}/${r.tov}</td><td>${sgn(r.pm)}</td></tr>`}).join('')};
  const tbl=s=>panel(esc(d.teams[s].name)+' · player advanced',`<div class="tw"><table><thead><tr><th class="l">Player</th><th>MIN</th><th>TS%</th><th>eFG%</th><th>USG%</th><th>GmSc</th><th>AST/TO</th><th>+/-</th></tr></thead><tbody>${pl(s)}</tbody></table></div>`);
  return four+'<div style="height:28px"></div>'+tbl('A')+'<div style="height:28px"></div>'+tbl('H')}
function flow(d,L){const pts=d.flow,W=900,Hh=280,tot=d.q>4?2880+(d.q-4)*300:2880;const mx=Math.max(10,...pts.map(p=>Math.abs(p[1])))+2;
  const X0=t=>40+(W-50)*t/tot,Y0=v=>Hh/2-(Hh/2-20)*v/mx;
  if(!pts.length)return'<div class="empty">Waiting for tip-off.</div>';
  const line=pts.map((p,i)=>(i?'L':'M')+X0(p[0]).toFixed(1)+' '+Y0(p[1]).toFixed(1)).join(' ');
  const area=line+` L${X0(pts[pts.length-1][0]).toFixed(1)} ${Y0(0)} L${X0(pts[0][0]).toFixed(1)} ${Y0(0)} Z`;
  const ch=safeColor(d.teams.H.color),ca=safeColor(d.teams.A.color);
  const grid=[0,1,2,3,4].map(i=>`<line class="gl" x1="${X0(i*720)}" x2="${X0(i*720)}" y1="14" y2="${Hh-6}"/><text class="ax" x="${X0(i*720)+4}" y="${Hh-10}">${i<4?'Q'+(i+1):'OT'}</text>`).join('');
  const wp=L.wps.length>1?`<polyline fill="none" stroke="var(--ink)" stroke-width="1.5" points="${L.wps.map((w,i)=>`${(40+(W-50)*i/(L.wps.length-1)).toFixed(1)},${(120-100*w).toFixed(1)}`).join(' ')}"/>`:'';
  return panel('Game flow',`<div class="muted sm" style="margin-bottom:8px">Score margin through the game. Above the line is ${esc(d.teams.H.abbr)}, below is ${esc(d.teams.A.abbr)}.</div>
  <svg viewBox="0 0 ${W} ${Hh}" width="100%" style="display:block"><defs><clipPath id="up"><rect x="0" y="0" width="${W}" height="${Hh/2}"/></clipPath><clipPath id="dn"><rect x="0" y="${Hh/2}" width="${W}" height="${Hh/2}"/></clipPath></defs>
  ${grid}<line class="gl" x1="40" x2="${W-10}" y1="${Hh/2}" y2="${Hh/2}" style="stroke:var(--line2)"/>
  <path d="${area}" fill="${ch}" opacity=".85" clip-path="url(#up)"/><path d="${area}" fill="${ca}" opacity=".85" clip-path="url(#dn)"/><path d="${line}" fill="none" stroke="var(--ink)" stroke-width="1.3"/>
  <text class="ax" x="4" y="${Y0(mx-2)+4}">+${Math.round(mx-2)}</text><text class="ax" x="4" y="${Y0(-(mx-2))+4}">-${Math.round(mx-2)}</text></svg>
  ${L.wps.length>1?`<h3 class="sec" style="margin-top:20px">Win probability (since you opened this page)</h3><svg viewBox="0 0 ${W} 130" width="100%"><line class="gl" x1="40" x2="${W-10}" y1="70" y2="70"/><text class="ax" x="4" y="24">${esc(d.teams.H.abbr)} 100%</text><text class="ax" x="4" y="124">${esc(d.teams.A.abbr)}</text>${wp}</svg>`:''}`)}

/* ---------- odds ---------- */
async function viewOdds(){const o=await j('/api/hw/odds');X.odds=o;return`<div class="grid"><div class="c12">${panel('Odds',`<div id="oddsBox">${oddsTable(o)}</div>`,'<a href="#props">Best props</a>')}</div></div>`}
const fs=v=>v>0?'+'+v:(v===0?'PK':String(v));
function oddsTable(o){
  if(!o||o.error||!o.games||!o.games.length)return'<div class="empty">No games on the board today.</div>';
  const B=X.board,find=g=>B&&B.games.find(x=>x.home===g.home&&x.away===g.away);
  const rows=o.games.map(g=>{const b=find(g),st=b?b:{state:g.state,q:g.q,clock:g.clock,tip_in:0},sp=g.spread,fav=g.p_home>=.5;
    const hp=Math.round(g.p_home*100);
    return`<tr class="${g.state==='live'?'lvr':''}"><td class="l"><div class="mu">${bdg(g.away)}<span><b>${esc(g.away)}</b> <span class="muted sm">${esc(g.rec_away)}</span></span></div><div class="mu">${bdg(g.home)}<span><b>${esc(g.home)}</b> <span class="muted sm">${esc(g.rec_home)}</span></span></div></td>
    <td class="l stc">${b?`<a href="#live-${b.sid}">${tag(st)}</a>`:(g.state==='final'?'Final':g.state==='live'?'Live':'Pre-game')}${g.state!=='pre'?`<div class="sc"><b>${g.as_}</b><b>${g.hs}</b></div>`:''}</td>
    <td><div class="ln">${fs(-sp)}</div><div class="ln">${fs(sp)}</div></td>
    <td><div class="ln ${g.ml_away<0?'fv':''}">${am(g.ml_away)}</div><div class="ln ${g.ml_home<0?'fv':''}">${am(g.ml_home)}</div></td>
    <td><div class="ln">O ${g.total}</div><div class="ln">U ${g.total}</div></td>
    <td class="wpc"><div class="wpb"><i style="width:${100-hp}%"></i><b style="width:${hp}%"></b></div><div class="wl"><span>${100-hp}%</span><span>${hp}%</span></div></td></tr>`}).join('');
  return`<div class="tw"><table class="odds"><thead><tr><th class="l">Matchup</th><th class="l">Status</th><th>Spread</th><th>Moneyline</th><th>Total</th><th>Win prob.</th></tr></thead><tbody>${rows}</tbody></table></div>
  <p class="muted sm" style="margin:14px 0 0">Away team on top. Lines come from the league's own team ratings, records and recent form, and they move with the score and clock once a game tips off. ${X.board&&X.board.tt?'True Time is on, so live lines tick with real game minutes.':''}</p>`}
function startOdds(){const L={};X.lg=null;
  const upd=async()=>{try{const o=await j('/api/hw/odds');if(!o.error){X.odds=o;const e=$('#oddsBox');if(e)e.innerHTML=oddsTable(o)}}catch(e){}};
  X.every(upd,3000)}

/* ---------- best props ---------- */
const PR={f:'all',stat:'all',game:'all',d:null};
const STATN={pts:'Points',reb:'Rebounds',ast:'Assists',tpm:'3-pointers',pra:'Pts + Reb + Ast',stl:'Steals',blk:'Blocks'};
async function viewProps(){PR.d=await j('/api/hw/props');return`<div class="grid"><div class="c12">${panel('Best props today',`<div id="prBox">${propsBody()}</div>`,'<a href="#dd">Build a slip →</a>')}</div></div>`}
function propsBody(){const D=PR.d;if(!D||D.error)return`<div class="empty">${esc((D&&D.error)||'No props available right now.')}</div>`;
  const all=D.picks||[];if(!all.length)return'<div class="empty">No props on the board right now. Props run on regular-season days.</div>';
  const stats=[...new Set(all.map(p=>p.stat))],games=[...new Set(all.map(p=>p.away+' @ '+p.home).concat([]))];
  let l=all.filter(p=>(PR.f==='all'||p.side===PR.f)&&(PR.stat==='all'||p.stat===PR.stat));
  const ov=all.filter(p=>p.side==='over').length;
  return`<div class="prhead"><div><b>${all.length}</b><small>picks</small></div><div><b>${ov}</b><small>overs</small></div><div><b>${all.length-ov}</b><small>unders</small></div><div><b>${(all.reduce((a,p)=>a+p.edge,0)/all.length*100).toFixed(0)}%</b><small>avg edge</small></div></div>
  <p class="muted sm" style="margin:0 0 14px">Ranked by edge: how far our model's probability beats the book's price. The model blends season mean, last 10 and 5 games, and the opponent's defense, so plenty of the best plays are unders. ${D.live?'<b>Live lines are active.</b>':''}</p>
  <div class="ctl"><div class="chips">${[['all','All'],['over','Overs'],['under','Unders']].map(([k,t])=>`<button class="chip ${PR.f===k?'on':''}" data-pf="${k}">${t}</button>`).join('')}</div><select data-ps aria-label="Stat"><option value="all">All stats</option>${stats.map(s=>`<option value="${s}" ${PR.stat===s?'selected':''}>${STATN[s]||s}</option>`).join('')}</select></div>
  <div class="prgrid">${l.map(propCard).join('')||'<div class="empty">No picks match.</div>'}</div>`}
function propCard(p){const over=p.side==='over',pr=Math.round(p.prob*100),live=p.state!=='pre';
  const prog=p.cur!=null&&live?`<div class="pprog"><div class="bar"><i style="width:${Math.min(100,100*p.cur/Math.max(.5,p.line))}%"></i></div><span>Now <b>${p.cur}</b> of ${p.line}</span></div>`:'';
  const pl=S.players[p.pid_n]||null;
  return`<div class="pc2 ${over?'o':'u'}"><div class="ph">${bdg(p.team)}<div><b>${esc(p.name)}</b><small>${esc(p.team)} ${esc(p.pos)} · ${p.home?'vs':'@'} ${esc(p.opp)}</small></div>${live?`<span class="lvtag sm"><i></i>${p.state==='final'?'FINAL':'LIVE'}</span>`:''}</div>
  <div class="pbig"><span class="side">${over?'OVER':'UNDER'}</span><b>${p.line}</b><span>${esc(p.label||STATN[p.stat]||p.stat)}</span></div>
  <div class="pm"><div><small>PRICE</small><b>${dec(p.price)}</b></div><div><small>MODEL</small><b>${pr}%</b></div><div><small>PROJ</small><b>${p.proj}</b></div><div><small>EDGE</small><b class="pos">+${(p.edge*100).toFixed(1)}%</b></div></div>
  ${prog}<ul class="why">${(p.why||[]).map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>`}
function startProps(){
  const box=()=>$('#prBox');
  $('#main').onclick=e=>{const c=e.target.closest('[data-pf]');if(c){PR.f=c.dataset.pf;box().innerHTML=propsBody()}};
  $('#main').onchange=e=>{if(e.target.matches('[data-ps]')){PR.stat=e.target.value;box().innerHTML=propsBody()}};
  X.every(async()=>{try{const d=await j('/api/hw/props');if(!d.error){PR.d=d;if(box()&&!document.activeElement.matches('select'))box().innerHTML=propsBody()}}catch(e){}},10000)}

/* ---------- advanced ---------- */
async function getAdv(){if(X.adv&&Date.now()-X.advT<20000)return X.adv;const a=await j('/api/hw/adv');if(!a.error){X.adv=a;X.advT=Date.now()}return X.adv||a}
const AD={tab:'teams',ts:'nrtg',td:-1,ps:'ws',pd:-1,q:'',min:100};
const TCOL=[['w','W-L',0],['ortg','ORtg',1],['drtg','DRtg',1,-1],['nrtg','NRtg',1],['pace','Pace',1],['efg','eFG%',1],['tov_pct','TOV%',1,-1],['orb_pct','ORB%',1],['ftr','FT/FGA',1],['opp_efg','Opp eFG%',1,-1],['opp_tov_pct','Opp TOV%',1],['drb_pct','DRB%',1],['ts','TS%',1],['pyth_82','Pyth W-82',1],['srs','SRS',2],['sos','SOS',2]];
const PCOL=[['mpg','MPG',1],['ts','TS%',1],['efg','eFG%',1],['usg','USG%',1],['ast_pct','AST%',1],['tov_pct','TOV%',1,-1],['orb_pct','ORB%',1],['drb_pct','DRB%',1],['stl_pct','STL%',1],['blk_pct','BLK%',1],['ortg_ind','ORtg',0],['drtg_ind','DRtg',0,-1],['ws','WS',2],['ws48','WS/48',3],['obpm','OBPM',1],['dbpm','DBPM',1],['bpm','BPM',1],['vorp','VORP',1],['on_net','On net',1],['onoff','On-off',1]];
async function viewAdv(arg){const a=await getAdv();if(arg==='players')AD.tab='players';else if(arg==='teams')AD.tab='teams';
  if(!a||a.error)return panel('Advanced stats',`<div class="empty">${esc((a&&a.error)||'Advanced stats are not ready yet.')}</div>`);
  return`<div class="grid"><div class="c12">${panel('Advanced stats',`<div class="ctl"><div class="chips"><button class="chip ${AD.tab==='teams'?'on':''}" data-at="teams">Teams</button><button class="chip ${AD.tab==='players'?'on':''}" data-at="players">Players</button></div>${AD.tab==='players'?`<input type="search" id="adq" placeholder="Search players" value="${esc(AD.q)}"><select id="adm"><option value="0" ${AD.min===0?'selected':''}>All players</option><option value="100" ${AD.min===100?'selected':''}>100+ minutes</option><option value="300" ${AD.min===300?'selected':''}>300+ minutes</option><option value="600" ${AD.min===600?'selected':''}>600+ minutes</option></select>`:''}</div><div id="advTbl"></div>
  <p class="muted sm" style="margin:14px 0 0">Possession-based. ORtg and DRtg are points per 100 possessions; USG% is the share of team possessions a player ends while on the floor; WS, BPM and VORP are computed from this league's box scores; On/Off compares team net rating with the player on and off the floor.</p>`)}</div></div>`}
function fx(v,d){return v==null||isNaN(v)?'–':Number(v).toFixed(d)}
function bindAdv(){const a=X.adv;if(!a)return;drawAdv();
  $('#main').onclick=e=>{const c=e.target.closest('[data-at]');if(c){AD.tab=c.dataset.at;location.hash='#adv-'+AD.tab;return}
    const th=e.target.closest('th[data-as]');if(th){const k=th.dataset.as;if(AD.tab==='teams'){if(AD.ts===k)AD.td*=-1;else{AD.ts=k;AD.td=th.dataset.lo==='1'?1:-1}}else{if(AD.ps===k)AD.pd*=-1;else{AD.ps=k;AD.pd=k==='name'?1:(th.dataset.lo==='1'?1:-1)}}drawAdv()}};
  const q=$('#adq');if(q)q.oninput=()=>{AD.q=q.value;drawAdv()};const m=$('#adm');if(m)m.onchange=()=>{AD.min=+m.value;drawAdv()}}
function drawAdv(){const a=X.adv,el=$('#advTbl');if(!a||!el)return;
  const hd=(k,l,lo,ac)=>`<th data-as="${k}" data-lo="${lo?1:0}" class="${ac===k?'sorted':''}">${l}${ac===k?'<i></i>':''}</th>`;
  if(AD.tab==='teams'){let l=a.teams.slice();const k=AD.ts;l.sort((x,y)=>AD.td*((k==='w'?x.w/(x.w+x.l||1):x[k])-(k==='w'?y.w/(y.w+y.l||1):y[k])));
    el.innerHTML=`<div class="tw"><table class="adv"><thead><tr><th class="l">Team</th>${TCOL.map(c=>hd(c[0],c[1],c[3]===-1,k)).join('')}</tr></thead><tbody>${l.map((t,i)=>`<tr><td class="l"><span class="rk">${i+1}</span>${bdg(t.team)} <a href="#team-${t.tid}">${esc(t.name)}</a></td>${TCOL.map(c=>`<td class="${c[0]===k?'hi':''}">${c[0]==='w'?t.w+'-'+t.l:fx(t[c[0]],c[2])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
  else{const q=AD.q.toLowerCase();let l=a.players.filter(p=>p.mp>=AD.min&&(!q||p.name.toLowerCase().includes(q)||p.team.toLowerCase()===q));const k=AD.ps;
    l.sort((x,y)=>k==='name'?AD.pd*x.name.localeCompare(y.name):AD.pd*((x[k]??-1e9)-(y[k]??-1e9)));const sh=l.slice(0,80);
    el.innerHTML=`<div class="tw"><table class="adv"><thead><tr><th class="l" data-as="name" data-lo="1">Player</th><th class="l">Team</th>${PCOL.map(c=>hd(c[0],c[1],c[3]===-1,k)).join('')}</tr></thead><tbody>${sh.map((p,i)=>`<tr><td class="l"><span class="rk">${i+1}</span><a href="#player-${p.pid}">${esc(p.name)}</a> <span class="muted sm">${esc(p.pos)}</span></td><td class="l">${esc(p.team)}</td>${PCOL.map(c=>`<td class="${c[0]===k?'hi':''}">${fx(p[c[0]],c[2])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>${l.length>80?`<div class="muted sm" style="padding:10px 0">Top 80 of ${l.length}. Narrow with search or the minutes filter.</div>`:''}`}}
async function advPlayer(pid){const a=await getAdv();if(!a||!a.players)return;const p=a.players.find(x=>x.pid===pid);if(!p||!$('#main'))return;
  const tiles=[['TS%',fx(p.ts,1)],['eFG%',fx(p.efg,1)],['USG%',fx(p.usg,1)],['AST%',fx(p.ast_pct,1)],['TRB%',fx(p.trb_pct,1)],['STL%',fx(p.stl_pct,1)],['BLK%',fx(p.blk_pct,1)],['TOV%',fx(p.tov_pct,1)],['ORtg',fx(p.ortg_ind,0)],['DRtg',fx(p.drtg_ind,0)],['WS',fx(p.ws,2)],['WS/48',fx(p.ws48,3)],['BPM',fx(p.bpm,1)],['VORP',fx(p.vorp,1)],['On/Off',(p.onoff>0?'+':'')+fx(p.onoff,1)],['GmSc/36',fx(p.gmsc36,1)]];
  $('#main').insertAdjacentHTML('beforeend','<div style="height:28px"></div>'+panel(`Advanced · ${esc(p.name)}`,`<div class="tiles">${tiles.map(([l,v])=>`<div><small>${l}</small><b>${v}</b></div>`).join('')}</div><div class="muted sm" style="padding-top:10px">Team is ${fx(p.on_net,1)} net with him on the floor and ${fx(p.off_net,1)} when he sits (per 100 possessions).</div>`,'<a href="#adv-players">All advanced stats</a>'))}
async function advTeam(tid){const a=await getAdv();if(!a||!a.teams)return;const t=a.teams.find(x=>x.tid===tid);if(!t||!$('#main'))return;
  const rank=(k,lo)=>{const s=a.teams.slice().sort((x,y)=>lo?x[k]-y[k]:y[k]-x[k]);return s.findIndex(x=>x.tid===tid)+1};
  const tiles=[['ORtg',fx(t.ortg,1),rank('ortg')],['DRtg',fx(t.drtg,1),rank('drtg',1)],['NRtg',(t.nrtg>0?'+':'')+fx(t.nrtg,1),rank('nrtg')],['Pace',fx(t.pace,1),rank('pace')],['eFG%',fx(t.efg,1),rank('efg')],['TOV%',fx(t.tov_pct,1),rank('tov_pct',1)],['ORB%',fx(t.orb_pct,1),rank('orb_pct')],['FT/FGA',fx(t.ftr,1),rank('ftr')],['Opp eFG%',fx(t.opp_efg,1),rank('opp_efg',1)],['SRS',fx(t.srs,2),rank('srs')],['Pyth W-82',fx(t.pyth_82,1),rank('pyth_82')]];
  $('#main').insertAdjacentHTML('beforeend','<div style="height:28px"></div>'+panel('Advanced team stats',`<div class="tiles">${tiles.map(([l,v,r])=>`<div><small>${l}</small><b>${v}</b><small>${ordinal(r)}</small></div>`).join('')}</div>`,'<a href="#adv">League table</a>'))}

/* ---------- DailyDraft ---------- */
const DDS={tab:'props',st:null,pr:null,picks:{},pos:'PG',legs:[],stake:250,sub:'player',msg:'',q:'',res:null};
const money=n=>'$'+Math.round(n).toLocaleString();
async function viewDD(arg){
  if(arg==='lineups')DDS.tab='lineups';else if(arg==='props')DDS.tab='props';
  const [st,pr]=await Promise.all([j('/api/dd/state'),j('/api/dd/props')]);DDS.st=st;DDS.pr=pr;
  if(st.error)return panel('DailyDraft',`<div class="empty">${esc(st.error)}<br>Start a Season in GM Lab to play DailyDraft.</div>`);
  return`<div class="grid"><div class="c12"><div id="ddRoot">${ddHtml()}</div></div></div>`}
function ddHtml(){const st=DDS.st,pr=DDS.pr;
  const head=`<div class="ddh"><div><div class="tag hot">DailyDraft${st.tt?' · True Time':''}</div><h1>Day ${st.day+1}</h1></div><div class="ddf"><div><small>WALLET</small><b>${money(st.wallet)}</b></div><div><small>ENTRIES</small><b>${st.record.entries}</b></div><div><small>CASHES</small><b>${st.record.cashes}</b></div></div></div>
  ${st.tt?`<div class="banner"><b>True Time is on.</b> Once a game tips off its players are locked for lineups and win/first-basket picks. Player props switch from pregame lines to live lines, and everything settles when the night ends.</div>`:''}
  <div class="ctl"><div class="chips"><button class="chip ${DDS.tab==='props'?'on':''}" data-dt="props">Props</button><button class="chip ${DDS.tab==='lineups'?'on':''}" data-dt="lineups">Lineup contest</button></div></div>`;
  return panelRaw(head+(DDS.tab==='props'?ddProps():ddLineups()))}
const panelRaw=h=>`<section class="panel">${h}</section>`;
const lockKey=p=>`${p.opp&&p.home?p.opp+'@'+p.team:p.team+'@'+p.opp}`;
function lockState(p){const L=DDS.st&&DDS.st.locks||{};return L[p.home?`${p.opp}@${p.team}`:`${p.team}@${p.opp}`]||'pre'}
function ddLineups(){const st=DDS.st,SL=st.slots,by={};st.slate.forEach(p=>by[p.pid]=p);
  const sp=SL.reduce((a,s)=>a+(DDS.picks[s]&&by[DDS.picks[s]]?by[DDS.picks[s]].salary:0),0),full=SL.every(s=>DDS.picks[s]);
  const e=st.entry;
  if(e&&!DDS.res)return`<div class="pb"><h3 class="sec">Your lineup is locked in</h3><div class="tw"><table><thead><tr><th class="l">Slot</th><th class="l">Player</th><th>Salary</th></tr></thead><tbody>${SL.map(s=>{const p=by[e.picks[s]];return`<tr><td class="l">${s}</td><td class="l">${p?esc(p.name)+' <span class="muted sm">'+esc(p.team)+'</span>':'–'}</td><td>${p?money(p.salary):''}</td></tr>`}).join('')}</tbody></table></div>
    <p class="muted sm" style="margin-top:12px">${e.scored?`Settled: ${e.result?e.result.score+' fantasy points, finished #'+e.result.rank+(e.result.prize?' and won '+money(e.result.prize):''):''}`:(st.tt?'Settles automatically when the game night ends.':'Settles when the day is simulated.')}</p>
    ${!st.tt&&!e.scored?`<button class="btn" data-dd="play">Simulate the day</button>`:''}</div>${ddHist()}`;
  const list=st.slate.filter(p=>p.pos===DDS.pos&&(!DDS.q||p.name.toLowerCase().includes(DDS.q.toLowerCase()))).sort((a,b)=>b.proj-a.proj).slice(0,40);
  return`<div class="ddgrid"><div><div class="chips" style="margin-bottom:12px">${SL.map(s=>`<button class="chip ${DDS.pos===s?'on':''}" data-dpos="${s}">${s}${DDS.picks[s]?' ✓':''}</button>`).join('')}</div>
  <div class="tw"><table><thead><tr><th class="l">Player</th><th>Salary</th><th>Proj</th><th>Avg</th><th>Last 5</th><th></th></tr></thead><tbody>${list.map(p=>{const ls=lockState({...p,opp:p.opp,home:p.home}),lk=ls!=='pre',sel=DDS.picks[DDS.pos]===p.pid;
    return`<tr class="${lk?'lockd':''}"><td class="l">${esc(p.name)} <span class="muted sm">${esc(p.team)} ${p.home?'vs':'@'} ${esc(p.opp)}</span>${lk?`<span class="lvtag sm"><i></i>${ls==='live'?'LIVE':'FINAL'}</span>`:''}</td><td>${money(p.salary)}</td><td class="hi">${p.proj}</td><td>${p.avg}</td><td class="muted sm">${(p.last5||[]).map(x=>Math.round(x)).join(' ')}</td><td><button class="btn sm" data-dpick="${esc(p.pid)}" ${lk?'disabled':''}>${sel?'Remove':'Add'}</button></td></tr>`}).join('')}</tbody></table></div></div>
  <aside class="ddside"><h3 class="sec">Your lineup</h3>${SL.map(s=>{const p=by[DDS.picks[s]];return`<div class="slot"><b>${s}</b><span>${p?esc(p.name):'<span class="muted">Empty</span>'}</span><em>${p?money(p.salary):''}</em></div>`}).join('')}
  <div class="cap ${sp>st.cap?'over':''}"><span>Salary</span><b>${money(sp)} / ${money(st.cap)}</b></div>
  <button class="btn pri" data-dd="enter" ${full&&sp<=st.cap?'':'disabled'}>Enter contest · ${money(st.fee)} fee</button><div class="muted sm" style="margin-top:8px">Top ${st.prizes.length} of ${st.cpu+1} lineups cash: ${st.prizes.map(money).join(', ')}.</div></aside></div>${ddHist()}`}
function ddHist(){const h=DDS.st.history;if(!h.length)return'';return`<h3 class="sec" style="margin-top:26px">Recent contests</h3><div class="tw"><table><thead><tr><th class="l">Day</th><th>Score</th><th>Rank</th><th>Prize</th><th>Best possible</th></tr></thead><tbody>${h.slice(-6).reverse().map(x=>`<tr><td class="l">${x.day+1}</td><td>${x.score}</td><td>#${x.rank}</td><td>${x.prize?money(x.prize):'–'}</td><td>${x.optimal}</td></tr>`).join('')}</tbody></table></div>`}
const legKey=l=>l.t==='prop'?'p|'+l.pid+'|'+l.stat:l.t==='win'?'w|'+l.home+'|'+l.away:'f|'+l.home+'|'+l.away;
function ddProps(){const D=DDS.pr;if(!D||D.error||!D.board)return'<div class="empty">No props right now. Props run on regular-season days.</div>';
  const B=D.board,q=DDS.q.toLowerCase(),gm=g=>B.games[g];
  const tabs=[['player','Player lines'],['first','First basket'],['win','Game winners']];
  let h=`<div class="ddgrid"><div><div class="chips" style="margin-bottom:12px">${tabs.map(([k,l])=>`<button class="chip ${DDS.sub===k?'on':''}" data-dsub="${k}">${l}</button>`).join('')}<input type="search" id="ddq" placeholder="Search" value="${esc(DDS.q)}" style="margin-left:auto"></div>`;
  const on=l=>DDS.legs.some(z=>legKey(z)===legKey(l)&&z.side===l.side&&z.pick===l.pick);
  if(DDS.sub==='player'){
    h+=`<div class="prgrid">${B.props.filter(x=>!q||(x.name+x.team).toLowerCase().includes(q)).slice(0,90).map(x=>{const lv=x.live;
      const b=(side,d)=>{const l={t:'prop',pid:x.pid,stat:x.stat,side};return`<button class="${on(l)?'on':''}" data-dl='${esc(JSON.stringify({t:'prop',pid:x.pid,stat:x.stat,side,dec:d,name:x.name,team:x.team,opp:x.opp,label:x.label,line:x.line}))}'>${side==='over'?'More':'Less'}<small>${d.toFixed(2)}x</small></button>`};
      return`<div class="pc2"><div class="ph">${bdg(x.team)}<div><b>${esc(x.name)}</b><small>${esc(x.team)} ${esc(x.pos)} · ${x.home?'vs':'@'} ${esc(x.opp)}</small></div>${lv?`<span class="lvtag sm"><i></i>LIVE</span>`:''}</div>
      <div class="pbig"><b>${x.line}</b><span>${esc(x.label)}</span></div><div class="muted sm">${lv?`Now <b>${x.cur}</b> · projects ${x.mean}`:`Proj ${x.mean}`}</div><div class="pbtn">${b('under',x.under)}${b('over',x.over)}</div></div>`}).join('')}</div>`}
  else if(DDS.sub==='first'){
    h+=B.games.map(g=>{const xs=B.first.filter(x=>x.gi===g.gi&&(!q||(x.name+x.team).toLowerCase().includes(q))).sort((a,b)=>b.p-a.p).slice(0,8);
      return`<div class="fg"><h3 class="sec">${esc(g.away)} @ ${esc(g.home)}${g.locked?` <span class="lvtag sm"><i></i>LOCKED</span>`:''}</h3><div class="fgr">${xs.map(x=>{const l={t:'fb',pid:x.pid,home:g.home,away:g.away,side:'',pick:''};return`<button ${g.locked?'disabled':''} class="${DDS.legs.some(z=>legKey(z)===legKey(l)&&z.pid===x.pid)?'on':''}" data-dl='${esc(JSON.stringify({t:'fb',pid:x.pid,home:g.home,away:g.away,dec:x.dec,name:x.name,team:x.team}))}'><span>${esc(x.name)} <small>${esc(x.team)}</small></span><em>${x.dec.toFixed(2)}x</em></button>`}).join('')}</div></div>`}).join('')}
  else{
    h+=B.games.map(g=>{const s=(ab,d,rt)=>{const l={t:'win',home:g.home,away:g.away,pick:ab};return`<button ${g.locked?'disabled':''} class="${on(l)?'on':''}" data-dl='${esc(JSON.stringify({t:'win',home:g.home,away:g.away,pick:ab,dec:d}))}'><span>${esc(ab)} <small>${esc(rt)}</small></span><em>${d.toFixed(2)}x</em></button>`};
      return`<div class="fg"><h3 class="sec">${esc(g.away)} @ ${esc(g.home)}${g.locked?` <span class="lvtag sm"><i></i>LOCKED</span>`:''}</h3><div class="fgr two">${s(g.away,g.dec_away,g.rec_away)}${s(g.home,g.dec_home,g.rec_home)}</div></div>`}).join('')}
  const mult=Math.min(D.limits.mult,DDS.legs.reduce((a,l)=>a*l.dec,1)),pay=Math.round(DDS.stake*mult);
  h+=`</div><aside class="ddside"><h3 class="sec">Your slip <span>${DDS.legs.length}/${D.limits.legs}</span></h3>${DDS.legs.length?DDS.legs.map((l,i)=>`<div class="slot"><b style="min-width:0;flex:1">${esc(l.t==='prop'?l.name+' '+(l.side==='over'?'More':'Less')+' '+l.line:l.t==='win'?l.pick+' to win':l.name+' scores first')}<small class="muted" style="display:block;font-weight:400">${esc(l.t==='prop'?l.label:l.away+' @ '+l.home)}</small></b><em>${l.dec.toFixed(2)}x</em><button class="x" data-drm="${i}">×</button></div>`).join(''):'<div class="muted" style="padding:8px 0">Pick More or Less on a player line, a first basket or a game winner.</div>'}
  <div class="chips" style="margin:12px 0">${[100,250,500,1000,2500].map(v=>`<button class="chip ${DDS.stake===v?'on':''}" data-dst="${v}">${v}</button>`).join('')}</div>
  <div class="cap"><span>Multiplier</span><b>${DDS.legs.length?mult.toFixed(2)+'x':'–'}</b></div><div class="cap"><span>To win</span><b class="pos">${DDS.legs.length?money(pay):'–'}</b></div>
  <button class="btn pri" data-dd="slip" ${DDS.legs.length&&DDS.stake<=D.wallet&&DDS.stake>=D.limits.min?'':'disabled'}>Place slip · ${money(DDS.stake)}</button>
  <div class="muted sm" style="margin-top:8px">${esc(DDS.msg)||'Slips settle when the night ends. A player who does not play is voided.'}</div>
  <h3 class="sec" style="margin-top:22px">My slips <span>${D.record.won}/${D.record.slips} won</span></h3>${D.slips.slice(0,5).map(s=>`<div class="slot"><b style="flex:1">Day ${s.day+1} · ${s.legs.length} pick${s.legs.length>1?'s':''}</b><em class="${s.status==='won'?'pos':s.status==='lost'?'neg':''}">${s.status==='open'?'Open':s.status==='won'?'+'+money(s.payout):s.status==='lost'?'Lost':s.status}</em></div>`).join('')||'<div class="muted sm">None yet.</div>'}</aside></div>`;
  return h}
async function ddReload(){const [st,pr]=await Promise.all([j('/api/dd/state'),j('/api/dd/props')]);if(!st.error)DDS.st=st;if(!pr.error)DDS.pr=pr;ddPaint()}
function ddPaint(){const r=$('#ddRoot');if(!r||!DDS.st)return;const y=window.scrollY,a=document.activeElement,id=a&&a.id,pos=a&&a.selectionStart;r.innerHTML=ddHtml();window.scrollTo(0,y);if(id){const n=document.getElementById(id);if(n){n.focus();try{n.setSelectionRange(pos,pos)}catch(e){}}}}
function startDD(){const r=$('#ddRoot');if(!r)return;
  r.onclick=async e=>{const t=e.target.closest('button');if(!t)return;const d=t.dataset;
    if(d.dt){DDS.tab=d.dt;ddPaint()}else if(d.dsub){DDS.sub=d.dsub;ddPaint()}else if(d.dpos){DDS.pos=d.dpos;DDS.q='';ddPaint()}
    else if(d.dpick){const p=DDS.st.slate.find(x=>String(x.pid)===d.dpick);if(DDS.picks[DDS.pos]===p.pid)delete DDS.picks[DDS.pos];else{for(const s in DDS.picks)if(DDS.picks[s]===p.pid)delete DDS.picks[s];DDS.picks[DDS.pos]=p.pid}ddPaint()}
    else if(d.dl){const l=JSON.parse(d.dl),i=DDS.legs.findIndex(z=>legKey(z)===legKey(l)&&z.side===l.side&&z.pick===l.pick&&z.pid===l.pid);
      if(i>=0)DDS.legs.splice(i,1);else{DDS.legs=DDS.legs.filter(z=>!(z.t==='prop'&&l.t==='prop'&&z.pid===l.pid)&&!(z.t==='win'&&l.t==='win'&&z.home===l.home&&z.away===l.away)&&!(z.t==='fb'&&l.t==='fb'&&z.home===l.home&&z.away===l.away));
        if(DDS.legs.length>=DDS.pr.limits.legs)DDS.msg='A slip holds at most '+DDS.pr.limits.legs+' picks.';else{DDS.legs.push(l);DDS.msg=''}}ddPaint()}
    else if(d.drm!=null){DDS.legs.splice(+d.drm,1);ddPaint()}else if(d.dst){DDS.stake=+d.dst;ddPaint()}
    else if(d.dd==='slip'){t.disabled=true;const x=await j('/api/dd/slip',{legs:DDS.legs.map(l=>({t:l.t,pid:l.pid,stat:l.stat,side:l.side,home:l.home,away:l.away,pick:l.pick})),stake:DDS.stake});
      if(x.error){DDS.msg=x.error;ddPaint();return}DDS.legs=[];DDS.msg='Slip placed. Good luck!';await ddReload()}
    else if(d.dd==='enter'){const x=await j('/api/dd/enter',{picks:DDS.picks});if(x.error){toast(x.error);return}DDS.picks={};await ddReload()}
    else if(d.dd==='play'){t.disabled=true;const x=await j('/api/dd/play',{});if(x.error){toast(x.error);return}toast(`Settled: ${x.score} points, rank #${x.rank}${x.prize?' · won '+money(x.prize):''}`);await X.loadLeague();await ddReload()}};
  r.oninput=e=>{if(e.target.id==='ddq'){DDS.q=e.target.value;ddPaint()}};
  X.every(()=>{if(X.board&&X.board.tt&&!document.activeElement.matches('input')&&!DDS.res)ddReload().catch(()=>{})},6000)}

/* ---------- boot ---------- */
X.boot=async function(){
  $('#live').textContent='Connecting…';
  try{await X.loadLeague(true);
    if(!Q.get('mode')&&!S.games.length){const keep=X.mode;X.mode='gm';try{await X.loadLeague(true);if(!S.games.length&&!(S.events||[]).length){X.mode=keep;await X.loadLeague(true)}}catch(e){X.mode=keep;await X.loadLeague(true)}}}
  catch(e){document.querySelector('#main').innerHTML=`<div class="empty" style="padding:80px 0"><b style="display:block;font:800 22px var(--display);color:var(--ink);margin-bottom:8px">Hardwood Wire can't reach your game</b>Start GM Lab (<code>python server.py</code>) and open this page from the same address, for example <code>http://localhost:8765/hw</code>.</div>`;
    $('#live').textContent='Game offline';setTimeout(()=>location.reload(),5000);return}
  render();poll()};
return X})();
document.addEventListener('DOMContentLoaded',()=>{});
HWX.boot();
