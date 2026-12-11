/* GM Lab - GM Mode front-end */
(function () {
const $g = s => document.querySelector(s), $$g = s => [...document.querySelectorAll(s)];
const H = t => String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const root = () => $g('#v-gm');
// page-scoped lookups: only ever touch the GM view, never other screens that reuse attribute names (data-d, data-s, data-t ...)
const $v = s => root().querySelector(s), $$v = s => [...root().querySelectorAll(s)];
let ST = null, TAB = 'hub', SAVES = null, WZ = null;
const TABS = [['hub', 'Hub'], ['roster', 'Roster'], ['strategy', 'Strategy'], ['season', 'Season'], ['draft', 'Draft'], ['prospects', 'Prospects'], ['fa', 'Free Agents'], ['trade', 'Trades'], ['cap', 'Payroll'], ['league', 'League'], ['franchise', 'Franchise'], ['tools', 'Tools']];
const RKEYS = ['three', 'mid', 'fin', 'ft', 'pass', 'sec', 'stl', 'blk', 'orb', 'drb', 'creat', 'hand', 'spd', 'str', 'vert', 'perd', 'rimp', 'intd', 'help', 'stam', 'dur', 'clutch', 'cons', 'post', 'catch', 'pull', 'dunk', 'drive'];
const RNAME = {three: '3PT', mid: 'Midrange', fin: 'Finishing', ft: 'Free throw', pass: 'Passing', sec: 'Court vision', stl: 'Steals', blk: 'Blocks', orb: 'Off. reb', drb: 'Def. reb', creat: 'Shot creation', hand: 'Handle', spd: 'Speed', str: 'Strength', vert: 'Vertical', perd: 'Perimeter D', rimp: 'Rim protect', intd: 'Interior D', help: 'Help D', stam: 'Stamina', dur: 'Durability', clutch: 'Clutch', cons: 'Consistency', post: 'Post game', catch: 'Catch & shoot', pull: 'Pull-up', dunk: 'Dunking', drive: 'Driving'};
const POS = ['PG', 'SG', 'SF', 'PF', 'C'];
const PHASE = {season: 'Regular season', draft: 'Draft', fa: 'Free agency', complete: 'Career complete'};

const call = async (path, body) => {
  const r = await fetch('/api/gm/' + path, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {}));
  const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error || 'Request failed'); return j;
};
const safe = async (fn) => { try { return await fn() } catch (e) { toast(e.message, 5200); return null } };
const ht = i => Math.floor(i / 12) + "'" + (i % 12) + '"';
const dot = (c, ab) => `<span class="gm-dot" style="--c:${H(c)}">${H(ab || '')}</span>`;
const ovrc = o => o >= 80 ? 'e' : o >= 70 ? 'g' : o >= 60 ? 'o' : o >= 50 ? 'm' : 'l';
const ovrb = o => `<span class="ovr ${ovrc(o)}">${o}</span>`;
const money = v => '$' + (+v || 0).toFixed(1) + 'M';
const canMove = () => ['draft', 'fa'].includes(ST.phase) || (ST.phase === 'season' && ST.season_phase === 'regular');
function payBar(f) {
  const mx = f.apron2 * 1.08, w = v => Math.min(100, v / mx * 100).toFixed(1) + '%';
  const col = f.payroll > f.apron2 ? '#ff4d6a' : f.payroll > f.apron1 ? '#ff8a3d' : f.payroll > f.tax ? '#ffcb47' : f.payroll > f.cap ? '#19d3ff' : '#2ee59d';
  const mark = (v, l) => `<i class="pm" style="left:${w(v)}"><em>${l}<br>${v.toFixed(0)}</em></i>`;
  return `<div class="pbar"><div class="pfill" style="width:${w(f.payroll)};background:${col}"></div>${mark(f.cap, 'Cap')}${mark(f.tax, 'Tax')}${mark(f.apron1, 'Apron 1')}${mark(f.apron2, 'Apron 2')}</div>`;
}
function finCard(f, title) {
  return `<div class="card fin"><h3>${H(title || 'Payroll')}</h3><div class="fin-top"><b>${money(f.payroll)}</b><span class="chip">${H(f.tag)}</span></div>${payBar(f)}
  <div class="kv2 sm" style="margin-top:52px"><span>Cap space</span><b>${f.space > 0 ? money(f.space) : 'none'}</b><span>Dead money</span><b>${money(f.dead)}</b><span>Luxury tax if season ended now</span><b class="${f.tax_bill > 0 ? 'warnline' : ''}">${money(f.tax_bill)}</b><span>Cap / tax line</span><b>${money(f.cap)} / ${money(f.tax)}</b></div></div>`;
}
function fileRead(accept, cb) { const i = document.createElement('input'); i.type = 'file'; i.accept = accept || '.json'; i.onchange = () => { const f = i.files[0]; if (!f) return; const r = new FileReader(); r.onload = () => { try { cb(JSON.parse(r.result), f.name) } catch (e) { toast('That file is not valid JSON.', 5000) } }; r.readAsText(f) }; i.click() }
async function download(path, fallback) {
  const r = await fetch('/api/gm/' + path, {headers: {'X-Mode': 'gm'}}); if (!r.ok) return toast('Export failed', 4000);
  const cd = r.headers.get('Content-Disposition') || ''; const m = /filename="?([^";]+)/.exec(cd); const blob = await r.blob();
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = m ? m[1] : fallback; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); toast('Exported ' + a.download);
}
function modal(title, kicker, body, foot) {
  $$g('.sheet.gm').forEach(s => s.remove());
  const sh = document.createElement('div'); sh.className = 'sheet gm'; document.body.appendChild(sh);
  sh.innerHTML = `<div class="panel gmp"><div class="banner"><div class="k">${H(kicker)}</div><h2>${H(title)}</h2></div><div class="scroll">${body}</div><div class="foot">${foot || '<span class="sp"></span><button class="pri" data-x>Close</button>'}</div></div>`;
  sh.querySelectorAll('[data-x]').forEach(b => b.onclick = () => sh.remove());
  sh.addEventListener('mousedown', e => { if (e.target === sh) sh.remove() });
  return sh;
}
function confirmBox(title, msg, ok, cb, hot) {
  const sh = modal(title, 'CONFIRM', `<p style="font-size:15px;color:#c3d0ea">${msg}</p>`, `<span class="sp"></span><button data-x>Cancel</button><button class="${hot ? 'hot' : 'pri'}" id="gmYes">${H(ok)}</button>`);
  $g('#gmYes').onclick = () => { sh.remove(); cb() };
}

/* ------------------------------------------------------------ entry */
window.gmOpen = async function () {
  ST = null; $g('#subnav').innerHTML = ''; $g('#hudExtra').innerHTML = '';
  document.body.style.setProperty('--tc', '#19d3ff');
  $$g('main>section').forEach(s => s.classList.add('hide')); root().classList.remove('hide'); root().innerHTML = '<div class="gm-load">Loading careers…</div>';
  await safe(async () => { SAVES = await call('saves'); });
  if (!SAVES) return;
  const urlSlot = window.GM_AUTOLOAD; if (urlSlot) { window.GM_AUTOLOAD = null; return loadSlot(urlSlot) }
  careerSelect();
};

function careerSelect() {
  $g('#hudMode').innerHTML = 'GM Mode<small>Career</small>';
  const cards = SAVES.saves.map(s => {
    if (s.empty) return `<div class="slot empty"><div class="sn">SLOT ${s.slot}</div><div class="plus">+</div><h3>Empty</h3><p class="muted">Start a new franchise.</p><button class="pri" data-new="${s.slot}">New Career</button></div>`;
    if (s.broken) return `<div class="slot"><div class="sn">SLOT ${s.slot}</div><h3 class="lose">Unreadable save</h3><button class="danger" data-del="${s.slot}">Delete</button></div>`;
    const pct = Math.round(100 * (s.idx - (s.phase === 'season' ? 1 : 0)) / s.max);
    return `<div class="slot" style="--c:${H(s.color)}"><div class="sn">SLOT ${s.slot}</div><div class="crest">${dot(s.color, s.team)}</div><h3>${H(s.name)}</h3>
      <div class="kv"><span>${H(s.season)}</span><span>${PHASE[s.phase] || s.phase}</span></div>
      <div class="bar"><i style="width:${Math.max(2, pct)}%"></i></div><div class="muted sm">Season ${Math.min(s.idx, s.max)} of ${s.max} · ${s.titles} title${s.titles === 1 ? '' : 's'}</div>
      <div class="muted sm">Saved ${H(s.saved || '')}</div><div class="ctl" style="margin-top:12px"><button class="pri" data-load="${s.slot}">Continue</button><button class="danger" data-del="${s.slot}">Delete</button></div></div>`;
  }).join('');
  root().innerHTML = `<div class="gm-wrap"><div class="gm-title"><div class="k">GM MODE</div><h1>Choose your career</h1><p class="muted">Pick any of the 30 franchises, run it for up to ${SAVES.max_seasons} seasons, draft your own classes, rename anything, relocate. Every career is a private copy of the league; <b>data/league.json is never changed</b>.</p></div><div class="slots">${cards}</div></div>`;
  $$v('[data-new]').forEach(b => b.onclick = () => wizard(+b.dataset.new));
  $$v('[data-load]').forEach(b => b.onclick = () => loadSlot(+b.dataset.load));
  $$v('[data-del]').forEach(b => b.onclick = () => confirmBox('Delete career', 'Permanently delete the career in slot ' + b.dataset.del + '? This cannot be undone.', 'Delete', async () => { await safe(() => call('delete', {slot: +b.dataset.del})); SAVES = await call('saves'); careerSelect() }, true));
}
async function loadSlot(slot) { const s = await safe(() => call('load', {slot})); if (s) { ST = s; enterCareer('hub') } }

/* ------------------------------------------------------------ new career wizard */
function wizard(slot) {
  WZ = {slot, team: null, seasons: 10, seed: '', league: null, lname: null, sort: 'name'};
  $g('#hudMode').innerHTML = 'New Career<small>Slot ' + slot + '</small>';
  drawWizard();
}
function drawWizard() {
  const ts = SAVES.teams.slice(); const key = {name: (a, b) => a.name.localeCompare(b.name), top: (a, b) => b.top - a.top, avg: (a, b) => b.avg8 - a.avg8}[WZ.sort]; ts.sort(key);
  const sel = WZ.team && ts.find(t => t.abbr === WZ.team);
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">NEW CAREER · SLOT ${WZ.slot}</div><h1>Select your franchise</h1></div>
  <div class="wz"><div class="wz-main"><div class="ctl" style="margin-bottom:10px"><span class="muted">Sort</span><div class="seg" id="wzSort">${[['name', 'Name'], ['top', 'Best player'], ['avg', 'Top-8 rating']].map(([k, l]) => `<button data-k="${k}" class="${WZ.sort === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
  <div class="tgrid">${ts.map(t => `<div class="tcard ${WZ.team === t.abbr ? 'on' : ''}" data-t="${t.abbr}" style="--c:${H(t.color)}">${dot(t.color, t.abbr)}<div><b>${H(t.name)}</b><div class="muted sm">${H(t.conf)} · Top ${t.top} · Top-8 ${t.avg8}</div></div></div>`).join('')}</div></div>
  <div class="wz-side card" ${sel ? `style="border-top:3px solid ${H(sel.color)}"` : ''}>
   ${sel ? `<div class="pick">${dot(sel.color, sel.abbr)}<h2>${H(sel.name)}</h2><div class="muted">Core: ${sel.stars.map(H).join(', ')}</div></div>` : '<div class="muted" style="padding:18px 0">Choose a team from the grid.</div>'}
   <label class="fl">Career length <b id="wzLenV">${WZ.seasons}</b> season${WZ.seasons === 1 ? '' : 's'} <span class="muted">(max ${SAVES.max_seasons})</span></label>
   <input type="range" id="wzLen" min="1" max="${SAVES.max_seasons}" value="${WZ.seasons}" style="width:100%"><div class="ctl">${[1, 5, 10, 20, 40, 80].map(n => `<button class="sm" data-len="${n}">${n}</button>`).join('')}</div>
   <label class="fl">Seed <span class="muted">(optional, same seed = same career start)</span></label><input id="wzSeed" placeholder="random" value="${H(WZ.seed)}" style="width:100%">
   <label class="fl">League file</label><div class="ctl"><button id="wzFile">${WZ.lname ? 'Change file' : 'Import a league file'}</button>${WZ.lname ? `<span class="chip">${H(WZ.lname)}</span><button class="sm" id="wzClr">×</button>` : '<span class="muted sm">Default: data/league.json</span>'}</div>
   <div class="ctl" style="margin-top:18px"><button id="wzBack">Back</button><button class="hot" id="wzGo" ${WZ.team ? '' : 'disabled'}>Start career</button></div></div></div></div>`;
  $$v('#wzSort button').forEach(b => b.onclick = () => { WZ.sort = b.dataset.k; drawWizard() });
  $$v('.tcard').forEach(c => c.onclick = () => { WZ.seed = $g('#wzSeed').value; WZ.team = c.dataset.t; drawWizard() });
  $g('#wzLen').oninput = e => { WZ.seasons = +e.target.value; $g('#wzLenV').textContent = WZ.seasons };
  $$v('[data-len]').forEach(b => b.onclick = () => { WZ.seed = $g('#wzSeed').value; WZ.seasons = +b.dataset.len; drawWizard() });
  $g('#wzFile').onclick = () => fileRead('.json', async (d, n) => {
    WZ.seed = $g('#wzSeed').value;
    const t = d.teams || (d.league && d.league.teams); if (!t) return toast('That file does not look like a league.', 5000);
    WZ.league = d.league || d; WZ.lname = n;
    const names = Object.entries(WZ.league.teams).map(([ab, x]) => ({abbr: ab, name: x.name, city: x.city, nick: x.nick, color: x.color, conf: x.conf, top: Math.max(...x.players.map(i => (WZ.league.players[i] || {}).ovr || 0)), avg8: 0, stars: []}));
    SAVES.teams = names; WZ.team = null; drawWizard();
  });
  if ($g('#wzClr')) $g('#wzClr').onclick = async () => { WZ.league = null; WZ.lname = null; WZ.team = null; SAVES = await call('saves'); drawWizard() };
  $g('#wzBack').onclick = async () => { SAVES = await call('saves'); careerSelect() };
  $g('#wzGo').onclick = async () => {
    WZ.seed = $g('#wzSeed').value; $g('#wzGo').disabled = true; $g('#wzGo').textContent = 'Building league…';
    const s = await safe(() => call('new', {slot: WZ.slot, team: WZ.team, seasons: WZ.seasons, seed: WZ.seed || null, league: WZ.league}));
    if (s) { ST = s; enterCareer('hub') } else drawWizard();
  };
}

/* ------------------------------------------------------------ career shell */
async function refresh() { ST = await call('state'); paintHud() }
function paintHud() {
  document.body.style.setProperty('--tc', ST.color);
  $g('#hudMode').innerHTML = H(ST.name) + `<small>${H(ST.season)} · ${PHASE[ST.phase] || ST.phase}</small>`;
  $g('#hudExtra').innerHTML = `<span class="pill" style="border-color:${H(ST.color)}">${dot(ST.color, ST.my)} <span>Season ${Math.min(ST.idx, ST.max)}/${ST.max}</span></span>${ST.fin ? `<span class="pill" title="Payroll: ${H(ST.fin.tag)}">${money(ST.fin.payroll)} <span class="muted">/ cap ${ST.fin.cap.toFixed(0)}</span></span>` : ''}<button class="sm" id="gmQuit">Save &amp; exit</button>`;
  $g('#gmQuit').onclick = async () => { await safe(() => call('quit', {})); toMenuSafe() };
}
function toMenuSafe() { document.body.classList.remove('gm'); window.toMenu() }
function enterCareer(tab) {
  document.body.classList.add('gm'); paintHud();
  $g('#subnav').innerHTML = TABS.map(([k, l]) => `<button data-v="${k}">${l}</button>`).join('');
  $$g('#subnav button').forEach(b => b.onclick = () => gmTab(b.dataset.v));
  gmTab(tab || 'hub');
}
async function gmTab(t) {
  TAB = t; await safe(refresh); if (ST && ST.owner && ST.owner.fired) firedModal();
  $$g('#subnav button').forEach(b => b.classList.toggle('on', b.dataset.v === t));
  $$g('main>section').forEach(s => s.classList.add('hide'));
  if (t === 'season' && ST.comm && ST.comm.lock) { toast('The league is locked out. Manage it in Tools > Commissioner.', 4500); return gmTab('comm') }
  if (t === 'season') { if (ST.phase !== 'season') { toast('The season screen is open during the regular season and playoffs.'); return gmTab('hub') } $g('#v-season').classList.remove('hide'); window.loadSeason(); return }
  root().classList.remove('hide'); root().innerHTML = '<div class="gm-load">Loading…</div>'; window.scrollTo(0, 0);
  const fn = {hub, roster, strategy, draft, prospects, fa, trade, cap: payrollTab, league, franchise, tools, comm: () => window.GMComm()}[t]; await safe(fn);
  if (ST && ST.comm && ST.comm.lock && t !== 'comm') { const w = root().querySelector('.gm-wrap'); if (w) w.insertAdjacentHTML('afterbegin', '<div class="card" style="border-color:#ff4d6a;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap"><div><b style="color:#ff7a8f">LEAGUE LOCKED OUT</b> <span class="muted">Day ' + ST.comm.lock.elapsed + ' of the lockout. No games or transactions until it ends.</span></div><button class="pri" onclick="document.querySelector(\'#subnav button[data-v=tools]\').click()">Open Tools</button></div>') }
}

/* ------------------------------------------------------------ hub */
async function hub() {
  const [hist, rv] = await Promise.all([call('history'), call('roster')]);
  const s = ST, top = rv.players.slice(0, 5);
  let rcard = '', acard = '';
  if (s.phase === 'season' && !s.final) { const A = await api('/api/season/allstar').catch(() => null); if (A && A.ready) { const w = A.cup.rows[0]; acard = `<div class="card rc-card"><div><div class="k" style="color:var(--gold)">ALL-STAR WEEKEND</div><h2>${H(w.name)} win the Cup</h2><div class="muted">${A.game.mvp.name} is All-Star MVP · ${A.selection.filter(x => x.country !== 'USA').length} international All-Stars${A.selection.some(x => x.team === s.my) ? ' · you have ' + A.selection.filter(x => x.team === s.my).length + ' All-Star' + (A.selection.filter(x => x.team === s.my).length > 1 ? 's' : '') : ''}</div></div><div class="ctl"><button class="hot" id="aAsg">Open weekend</button></div></div>`; } }
  if (s.phase === 'season' && !s.final && s.season_phase && s.season_phase !== 'regular') { const R = await api('/api/season/rrecap').catch(() => null); if (R && !R.error) rcard = `<div class="card rc-card"><div><div class="k" style="color:var(--a2)">ROUND RECAP · ${H(R.name.toUpperCase())}${R.status === 'live' ? ' · IN PROGRESS' : ''}</div><h2>${H(R.champion ? R.champion + ' win the title' : R.headline || 'Round in review')}</h2><div class="muted">${R.stats.games} games${R.round ? ' · ' + R.stats.done + '/' + R.stats.series + ' series done' : ''} · ${R.stats.inj} injuries${R.stats.upsets ? ' · ' + R.stats.upsets + ' upset' + (R.stats.upsets === 1 ? '' : 's') : ''}</div></div><div class="ctl"><button class="hot" id="aRecap">Open recap</button></div></div>`; }
  else if (s.phase === 'season' && !s.final) { const R = await api('/api/season/recap').catch(() => null); if (R && !R.error) rcard = `<div class="card rc-card"><div><div class="k" style="color:var(--a2)">WEEKLY RECAP · WEEK ${R.week} OF ${R.weeks_total}</div><h2>${H(R.headline || 'Week in review')}</h2><div class="muted">${R.stats.games} games · ${R.stats.inj} injuries · ${R.stats.trades} trade${R.stats.trades === 1 ? '' : 's'}${R.mine ? ' · you went ' + R.mine.w + '-' + R.mine.l : ''}</div></div><div class="ctl"><button class="hot" id="aRecap">Open recap</button></div></div>`; }
  let act = '';
  if (s.final) act = `<div class="act done"><div class="k">CAREER COMPLETE</div><h2>${s.max} seasons in the books</h2><p>Your run is over. Check the League tab for the full history, or export the league file to start a new career from this world.</p><div class="ctl"><button class="pri" data-go="league">View history</button><button data-go="tools">Export league</button></div></div>`;
  else if (s.phase === 'season') act = s.can_offseason
    ? `<div class="act hotc"><div class="k">SEASON COMPLETE</div><h2>${H(s.season)} is finished</h2><p>Record ${H(s.record || '')}. Advance to the offseason: players age and progress, some retire, and the draft lottery runs.</p><div class="ctl"><button class="hot" id="aOff">Advance to offseason</button><button data-go="season">Review season</button></div></div>`
    : `<div class="act"><div class="k">${H(s.season).toUpperCase()} · ${s.season_phase === 'regular' ? 'REGULAR SEASON' : 'POSTSEASON'}</div><h2>${H(s.record || '0-0')}</h2><p>Day ${s.day} of ${s.days}. Sim the schedule, play your games live, then take the offseason.</p><div class="ctl"><button class="pri" data-go="season">Open season</button><button data-go="roster">Set lineup</button></div></div>`;
  else if (s.phase === 'draft') act = `<div class="act hotc"><div class="k">NBA DRAFT ${H(s.season)}</div><h2>The draft room is open</h2><p>${s.prospects} prospects on the board. Make your picks or sim to your selection.</p><div class="ctl"><button class="hot" data-go="draft">Enter draft room</button><button data-go="prospects">Edit prospects</button></div></div>`;
  else act = `<div class="act"><div class="k">FREE AGENCY</div><h2>Build the roster</h2><p>You have <b>${s.roster}</b> players (need ${s.roster_min}-${s.roster_max}). Sign or waive, edit names, or relocate, then tip off ${H(label2(s))}.</p><div class="ctl"><button class="pri" id="aNext">Start next season</button><button data-go="fa">Free agents</button><button data-go="franchise">Relocate</button></div></div>`;
  const champs = hist.seasons.slice(-6).reverse();
  root().innerHTML = `<div class="gm-wrap wide"><div class="hub-hero" style="--c:${H(s.color)}"><div class="hh-l">${dot(s.color, s.my)}<div><div class="k">${H(PHASE[s.phase] || s.phase).toUpperCase()}</div><h1>${H(s.name)}</h1><div class="muted">${H(s.season)} · Season ${Math.min(s.idx, s.max)} of ${s.max}</div></div></div>
    <div class="hh-r"><div class="stat"><b>${s.titles}</b><span>Titles</span></div><div class="stat"><b>${hist.rec.w}-${hist.rec.l}</b><span>Career record</span></div><div class="stat"><b>${s.talent}</b><span>League talent</span></div><div class="stat"><b>${s.roster}</b><span>Roster</span></div></div></div>
  <div class="row"><div class="col" style="flex:2">${act}
   <div class="card"><h3>Your core</h3><div class="core">${top.map(p => `<div class="pc"><div class="o">${ovrb(p.ovr)}</div><b><a class="pl-link" data-pid="${H(p.id)}">${H(p.name)}</a></b><span class="muted sm">${p.pos} · ${p.age} · POT ${p.pot}</span></div>`).join('')}</div></div>
   <div class="card"><h3>Recent seasons</h3>${champs.length ? `<table><tr><th>Season</th><th>Champion</th><th>Your result</th><th>MVP</th></tr>${champs.map(h => `<tr><td>${H(h.label)}</td><td>${H(h.champ_name || '-')}</td><td>${h.mine.w}-${h.mine.l} · ${H(h.mine.result || '')}</td><td>${H(((h.awards || {}).MVP || [{}])[0].name || '-')}</td></tr>`).join('')}</table>` : '<div class="muted">No completed seasons yet.</div>'}</div></div>
  <div class="col">${ownerCard(s)}${rcard}${acard}<div class="card"><h3>League news</h3><div class="news">${s.log.slice().reverse().map(n => `<div><span class="muted sm">${H(n.t)}</span><br>${H(n.msg)}</div>`).join('') || '<span class="muted">Nothing yet.</span>'}</div></div>
   ${s.fin ? finCard(s.fin) : ''}
   <div class="card"><h3>Franchise</h3><div class="kv2"><span>City</span><b>${H(rv.city)}</b><span>Nickname</span><b>${H(rv.nick)}</b><span>Coach</span><b>${H(rv.coach)}</b><span>Moves</span><b>${s.reloc.length} relocation${s.reloc.length === 1 ? '' : 's'}</b></div></div></div></div></div>`;
  $$v('[data-go]').forEach(b => b.onclick = () => gmTab(b.dataset.go));
  if ($g('#aOwn')) $g('#aOwn').onclick = ownerModal;
  if ($g('#aAsg')) $g('#aAsg').onclick = async () => { await gmTab('season'); window.ASG && ASG.goto() };
  if ($g('#aRecap')) $g('#aRecap').onclick = async () => { await gmTab('season'); window.RCP && RCP.goto(0) };
  if ($g('#aOff')) $g('#aOff').onclick = () => confirmBox('Advance to offseason', 'Finish the season and begin progression, retirements and the draft lottery? You cannot replay this season.', 'Advance', () => safe(async () => { const r = await call('offseason', {}); ST = r.state || ST; offseasonRecap(r) }));
  if ($g('#aNext')) $g('#aNext').onclick = () => safe(async () => { ST = await call('next', {}); toast('Tip-off: ' + ST.season); gmTab('hub') });
}
const label2 = s => { const y = parseInt(s.season) + 1; return y + '-' + String((y + 1) % 100).padStart(2, '0') };
/* ------------------------------------------------------------ season wrap-up screen */
const f1 = v => (+v).toFixed(1);
const lineTxt = r => `${f1(r.pts)} pts · ${f1(r.reb)} reb · ${f1(r.ast)} ast`;
const splitTxt = r => `${f1(r.fg)} / ${f1(r.tp)} / ${f1(r.ft)} <span class="muted">FG/3P/FT</span> · TS ${f1(r.ts)}% · eFG ${f1(r.efg)}%`;
function wrapTable(rows, me, extra) {
  if (!rows || !rows.length) return '<div class="muted">Nobody qualified.</div>';
  const mx = Math.max(...rows.map(r => r.score || 0), 1);
  return `<div style="overflow:auto"><table class="wt"><tr><th>#</th><th>Player</th><th>Tm</th><th>GP</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th><th>FG%</th><th>3P%</th><th>FT%</th><th>TS%</th><th>eFG%</th><th>+/-</th>${extra ? '<th>' + extra + '</th>' : ''}</tr>
  ${rows.map((r, i) => `<tr class="${r.team === me ? 'mine' : ''}"><td class="muted">${i + 1}</td><td><a class="pl-link" data-pid="${H(r.pid)}"><b>${H(r.name)}</b></a> <span class="muted sm">${H(r.pos)}${r.age ? ' · ' + r.age : ''}</span></td><td>${H(r.team)}</td><td>${r.gp}</td><td>${f1(r.min)}</td><td><b>${f1(r.pts)}</b></td><td>${f1(r.reb)}</td><td>${f1(r.ast)}</td><td>${f1(r.stl)}</td><td>${f1(r.blk)}</td><td>${f1(r.tov)}</td><td>${f1(r.fg)}</td><td>${f1(r.tp)}</td><td>${f1(r.ft)}</td><td>${f1(r.ts)}</td><td>${f1(r.efg)}</td><td class="${r.pm > 0 ? 'win' : r.pm < 0 ? 'lose' : ''}">${r.pm > 0 ? '+' : ''}${f1(r.pm)}</td>${extra ? `<td><div class="shr"><i style="width:${Math.round(100 * (r.score || 0) / mx)}%"></i></div></td>` : ''}</tr>`).join('')}</table></div>`;
}
async function wrapScreen(entry, w, cta) {
  const tms = await call('teams'), col = Object.fromEntries(tms.map(t => [t.abbr, t.color])), nm = Object.fromEntries(tms.map(t => [t.abbr, t.name]));
  const me = (w.mine || {}).team, dot2 = ab => `<i class="wd" style="background:${col[ab] || '#456'}"></i>`;
  const aw = w.awards || {}, tmz = w.teams || {}, ld = w.leaders || {}; const fm = w.finals_mvp;
  const awMeta = [['MVP', 'Most Valuable Player'], ['DPOY', 'Defensive Player of the Year'], ['ROY', 'Rookie of the Year'], ['6MOY', 'Sixth Man of the Year']].filter(([k]) => (aw[k] || []).length);
  const winCard = ([k, label]) => { const r = aw[k][0]; return `<div class="wcard" style="--c:${col[r.team] || '#19d3ff'}"><div class="k">${label.toUpperCase()}</div><h3><a class="pl-link" data-pid="${H(r.pid)}">${H(r.name)}</a></h3><div class="muted sm">${dot2(r.team)}${H(nm[r.team] || r.team)} · ${H(r.pos)} · ${r.gp} GP · ${f1(r.min)} MPG</div><div class="big">${lineTxt(r)}</div><div class="sm">${splitTxt(r)}</div><div class="muted sm">${r.stl ? f1(r.stl) + ' stl · ' : ''}${f1(r.blk)} blk · ${f1(r.pm > 0 ? r.pm : r.pm)} +/-</div></div>` };
  const teamStrip = (t, label) => `<div class="wteam"><div class="k">${label}</div><div class="wprow">${t.map(r => `<div class="wp ${r.team === me ? 'mine' : ''}" style="--c:${col[r.team] || '#456'}"><a class="pl-link" data-pid="${H(r.pid)}"><b>${H(r.name)}</b></a><span class="muted sm">${H(r.team)} · ${H(r.pos)}</span><span class="sm">${lineTxt(r)}</span><span class="muted sm">TS ${f1(r.ts)}%</span></div>`).join('')}</div></div>`;
  const tabs = [['ov', 'Overview'], ['aw', 'Awards'], ['all', 'All-League teams'], ['ld', 'Leaders'], ['po', 'Playoffs'], ['my', 'Your team'], ['pr', 'Progression']];
  let cur = 'ov', allSel = 'All-NBA';
  const body = () => {
    if (cur === 'ov') return `<div class="wgrid">${awMeta.map(winCard).join('')}</div>
      ${(tmz['All-NBA'] || [])[0] ? teamStrip(tmz['All-NBA'][0], 'ALL-NBA FIRST TEAM') : ''}
      <div class="row" style="margin-top:14px"><div class="col"><div class="card"><h3>Best records</h3>${(w.teams_rank.best || []).map(t => `<div class="mr"><span>${dot2(t.team)}${H(nm[t.team] || t.team)}</span><b>${t.w}-${t.l}</b></div>`).join('')}</div></div>
      <div class="col"><div class="card"><h3>Best offense</h3>${(w.teams_rank.offense || []).map(t => `<div class="mr"><span>${dot2(t.team)}${H(nm[t.team] || t.team)}</span><b>${t.v} ppg</b></div>`).join('')}<h3 style="margin-top:14px">Best defense</h3>${(w.teams_rank.defense || []).map(t => `<div class="mr"><span>${dot2(t.team)}${H(nm[t.team] || t.team)}</span><b>${t.v} allowed</b></div>`).join('')}</div></div>
      <div class="col"><div class="card"><h3>Scoring, boards, dimes</h3>${['Points', 'Rebounds', 'Assists', 'Blocks'].filter(k => (ld[k] || []).length).map(k => `<div class="mr"><span class="muted sm">${k}</span><span><a class="pl-link" data-pid="${H(ld[k][0].pid)}"><b>${H(ld[k][0].name)}</b></a> <b>${f1(ld[k][0].v)}</b></span></div>`).join('')}<h3 style="margin-top:14px">Efficiency kings</h3>${['True shooting %', '3-point %', 'Free throw %'].filter(k => (ld[k] || []).length).map(k => `<div class="mr"><span class="muted sm">${k}</span><span><a class="pl-link" data-pid="${H(ld[k][0].pid)}"><b>${H(ld[k][0].name)}</b></a> <b>${f1(ld[k][0].v)}</b></span></div>`).join('')}</div></div></div>`;
    if (cur === 'aw') return awMeta.map(([k, label]) => `<div class="card"><h3>${label} <span class="muted sm">winner and top finalists · bar = award score vs winner</span></h3>${wrapTable(aw[k], me, 'Race')}</div>`).join('');
    if (cur === 'all') { const ks = Object.keys(tmz); if (!tmz[allSel]) allSel = ks[0]; const names = ['First Team', 'Second Team', 'Third Team'];
      return `<div class="seg wseg" id="wAll">${ks.map(k => `<button data-k="${k}" class="${k === allSel ? 'on' : ''}">${k}</button>`).join('')}</div>${(tmz[allSel] || []).map((t, i) => `<div class="card"><h3>${allSel} ${names[i]}</h3>${wrapTable(t, me)}</div>`).join('')}` }
    if (cur === 'ld') return `<div class="wlead">${Object.entries(ld).map(([k, rows]) => `<div class="card"><h3>${k}</h3>${rows.map((r, i) => `<div class="mr ${r.team === me ? 'mine' : ''}"><span><span class="muted">${i + 1}.</span> <a class="pl-link" data-pid="${H(r.pid)}"><b>${H(r.name)}</b></a> <span class="muted sm">${H(r.team)}</span></span><b>${f1(r.v)}${/%/.test(k) ? '%' : ''}</b></div>`).join('')}</div>`).join('')}</div>`;
    if (cur === 'po') return `${fm ? `<div class="card"><h3>Finals MVP</h3><div class="mr"><span>${dot2(fm.team)}<a class="pl-link" data-pid="${H(fm.pid)}"><b>${H(fm.name)}</b></a></span><span class="muted sm">Finals: ${f1(fm.finals.pts || 0)} pts · ${f1(fm.finals.reb || 0)} reb · ${f1(fm.finals.ast || 0)} ast · TS ${f1(fm.finals.ts || 0)}% &nbsp; Playoffs: ${f1(fm.playoffs.pts || 0)} / ${f1(fm.playoffs.reb || 0)} / ${f1(fm.playoffs.ast || 0)}</span></div></div>` : ''}
      <div class="wbr">${(w.playoffs || []).map(r => `<div class="card"><h3>${r.name}</h3>${r.series.map(s => { const hwin = s.winner === s.hi; return `<div class="ser"><span class="${hwin ? 'w' : ''}">${dot2(s.hi)}${H(s.hi)} <b>${s.hw}</b></span><span class="${!hwin ? 'w' : ''}">${dot2(s.lo)}${H(s.lo)} <b>${s.lw}</b></span></div>` }).join('')}</div>`).join('')}</div>`;
    if (cur === 'my') { const m = w.mine; return `<div class="row"><div class="col"><div class="card"><h3>Your season</h3><div class="kv2"><span>Record</span><b>${entry.mine.w}-${entry.mine.l}</b><span>Result</span><b>${H(entry.mine.result || '')}</b>${entry.mine.payroll != null ? `<span>Payroll</span><b>${money(entry.mine.payroll)}</b><span>Luxury tax paid</span><b class="${entry.mine.tax > 0 ? 'warnline' : ''}">${money(entry.mine.tax || 0)}</b>` : ''}</div></div></div><div class="col" style="flex:2"><div class="card"><h3>League honors for your players</h3>${m.honors.length ? m.honors.map(h => `<div class="mr"><span>${H(h)}</span></div>`).join('') : '<div class="muted">None this year.</div>'}</div></div></div>
      <div class="card"><h3>Your players</h3>${wrapTable(m.players, me)}</div>` }
    if (cur === 'pr') { const mv = w.movers || []; return mv.length ? `<div class="card"><h3>Biggest rating changes <span class="muted sm">${w.retired || 0} players retired</span></h3><table><tr><th>Player</th><th>Team</th><th>Before</th><th>After</th></tr>${mv.map(x => `<tr><td><a class="pl-link" data-pid="${H(x[0])}"><b>${H(x[1])}</b></a></td><td>${H(x[2] || 'FA')}</td><td>${x[3]}</td><td class="${x[4] > x[3] ? 'win' : 'lose'}">${x[4]} (${x[4] > x[3] ? '+' : ''}${x[4] - x[3]})</td></tr>`).join('')}</table></div>` : '<div class="card muted">Progression is applied when the offseason begins.</div>' }
    return '';
  };
  const champC = col[entry.champ] || '#19d3ff';
  const paint = () => {
    root().innerHTML = `<div class="gm-wrap wide"><div class="whero" style="--c:${champC}"><div><div class="k">${H(entry.label)} · SEASON WRAP-UP</div><h1>${H(entry.champ_name || 'No champion')}</h1><div class="muted">${entry.champ_name ? 'NBA champions' : ''}${fm ? ` · Finals MVP <a class="pl-link" data-pid="${H(fm.pid)}"><b>${H(fm.name)}</b></a> (${f1(fm.finals.pts || 0)} pts, ${f1(fm.finals.reb || 0)} reb, ${f1(fm.finals.ast || 0)} ast)` : ''}</div></div>
      <div class="wme"><div class="k">YOUR SEASON</div><b>${entry.mine.w}-${entry.mine.l}</b><span class="muted">${H(entry.mine.result || '')}</span></div><button class="pri" id="wGo">${H(cta.label)}</button></div>
      <div class="seg wtabs" id="wTabs">${tabs.map(([k, l]) => `<button data-k="${k}" class="${k === cur ? 'on' : ''}">${l}</button>`).join('')}</div><div class="wbody">${body()}</div></div>`;
    $$v('#wTabs button').forEach(b => b.onclick = () => { cur = b.dataset.k; paint() });
    $$v('#wAll button').forEach(b => b.onclick = () => { allSel = b.dataset.k; paint() });
    $v('#wGo').onclick = cta.go;
  };
  paint();
}
async function showWrap(idx, back) { const r = await safe(() => call('wrap?idx=' + idx)); if (r) wrapScreen(r.entry, r.wrap, { label: back || 'Back to history', go: () => gmTab('league') }) }
function offseasonRecap(r) { const e = r.entry; try { paintHud() } catch (x) {} if (!e.wrap) return gmTab(r.final ? 'league' : 'draft'); wrapScreen(e, e.wrap, { label: r.final ? 'See final history' : 'Continue to the draft', go: () => gmTab(r.final ? 'league' : 'draft') }) }


/* ------------------------------------------------------------ roster */
let RT = null;
/* ------------------------------------------------------------ front office: mood, block, extensions, options, owner */
const moodCls = m => m >= 70 ? 'g' : m >= 50 ? 'm' : m >= 35 ? 'o' : 'l';
function moodCell(p) { return p.mood == null ? '' : `<div class="mood ${moodCls(p.mood)}" title="${H(p.mood_label)} (${p.mood})"><i style="width:${p.mood}%"></i></div><span class="sm muted">${H(p.mood_label)}</span>` }
function statusTags(p) {
  let t = '';
  if (p.demand) t += ' <span class="chip r">DEMANDS TRADE · OUT</span>'; else if (p.block) t += ' <span class="chip o">ON BLOCK · DNP</span>';
  if (p.opt) t += ` <span class="chip">${p.opt.type === 'player' ? 'PLAYER' : 'TEAM'} OPTION</span>`;
  if (p.opt_pending) t += ' <span class="chip r">DECIDE OPTION</span>';
  return t;
}
function rosterBtns(p) {
  let b = '';
  if (p.yrs <= 1 && !p.demand && (ST.phase !== 'season' || ST.season_phase === 'regular') && !p.opt_pending) b += `<button class="sm" data-ext="${H(p.id)}">Extend</button>`;
  if (p.demand) b += `<button class="sm hot" data-trd="${H(p.id)}">Trade him</button>`;
  else if (ST.trade_open) b += `<button class="sm ${p.block ? 'pri' : ''}" data-blk="${H(p.id)}" data-on="${p.block ? 0 : 1}">${p.block ? 'Unblock' : 'Block'}</button>`;
  if (p.block && ST.trade_open) b += `<button class="sm" data-bof="${H(p.id)}">Offers</button>`;
  return b;
}
function optCard(rv) {
  const L = rv.players.filter(p => p.opt_pending); if (!L.length) return '';
  return `<div class="card"><h3>Team options to decide</h3><div class="muted sm" style="margin-bottom:6px">Exercise the final year of his deal, or let him walk into free agency with Bird rights. Undecided options are exercised when the season starts.</div>${L.map(p => `<div class="mr"><span><b>${H(p.name)}</b> <span class="muted sm">${p.pos} · ${p.age} · OVR ${p.ovr}</span></span><span><b>${money(p.sal)}</b> <button class="sm pri" data-opt="${H(p.id)}" data-k="1">Exercise</button> <button class="sm danger" data-opt="${H(p.id)}" data-k="0">Decline</button></span></div>`).join('')}</div>`;
}
function wireFront(rv) {
  $$v('[data-ext]').forEach(b => b.onclick = () => extModal(b.dataset.ext));
  $$v('[data-blk]').forEach(b => b.onclick = () => safe(async () => { const r = await call('block/set', {pid: b.dataset.blk, on: b.dataset.on === '1'}); ST = r.state; toast(b.dataset.on === '1' ? 'On the trading block. He will sit until he is dealt, you pull him, or the deadline passes.' : 'Taken off the block.'); roster() }));
  $$v('[data-trd]').forEach(b => b.onclick = () => { TM.give = new Set([b.dataset.trd]); TM.get = new Set(); gmTab('trade') });
  $$v('[data-bof]').forEach(b => b.onclick = () => safe(async () => {
    const r = await call('trade/offers', {give: [b.dataset.bof]});
    const sh = modal('Offers on the block', 'WHAT TEAMS WOULD GIVE', r.offers.length ? r.offers.map((o, i) => `<div class="mr"><span>${dot(o.color, o.team)} <b>${H(o.name)}</b><br><span class="sm muted">would send ${H(o.get_names.join(', '))}</span></span><button class="sm pri" data-o="${i}">Open in trade machine</button></div>`).join('') : '<div class="muted">No team would give back a fair package right now.</div>');
    sh.querySelectorAll('[data-o]').forEach(x => x.onclick = () => { const o = r.offers[+x.dataset.o]; TM.give = new Set([b.dataset.bof]); TM.ab = o.team; TM.get = new Set(o.get); sh.remove(); gmTab('trade') });
  }));
  $$v('[data-opt]').forEach(b => b.onclick = () => safe(async () => { const r = await call('option/decide', {pid: b.dataset.opt, keep: b.dataset.k === '1'}); ST = r.state; toast(r.kept ? 'Option exercised' : 'Option declined: he is a free agent with Bird rights'); roster() }));
}
async function extModal(pid) {
  const x = await safe(() => call('ext?pid=' + encodeURIComponent(pid))); if (!x) return;
  const yp = Math.max(1, Math.min(5, x.yrs_pref || 3));
  const sh = modal('Extend ' + x.name, 'CONTRACT EXTENSION', `<div class="kv2"><span>Age · OVR</span><b>${x.age} · ${x.ovr}</b><span>Current deal</span><b>${money(x.sal)} · ${x.yrs_left} yr left</b><span>Morale</span><b>${H(x.mood_label)} (${x.mood})</b><span>He is asking</span><b>${money(x.ask)} a year</b></div>
    ${x.ok ? `<div class="form" style="margin-top:12px"><label>Salary ($M a year)<input id="exSal" type="number" step="0.1" min="${x.min_sal}" max="${x.max_sal}" value="${x.ask}"></label>
     <label>New years<select id="exYrs">${[1, 2, 3, 4, 5].map(n => `<option ${n === yp ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
     <label>Last-year option<select id="exOpt"><option value="none">None</option><option value="player">Player option (he asks 5% less)</option><option value="team">Team option (he asks 5% more)</option></select></label></div>` : `<p class="muted" style="margin-top:12px">${H(x.why)}</p>`}
    <div id="exMsg" class="sm" style="margin-top:8px"></div>`, x.ok ? `<span class="sp"></span><button data-x>Cancel</button><button class="pri" id="exOk">Offer extension</button>` : undefined);
  if (!x.ok) return;
  $g('#exOk').onclick = async () => {
    try {
      const r = await call('ext/do', {pid, sal: +$g('#exSal').value, yrs: +$g('#exYrs').value, opt: $g('#exOpt').value});
      if (r.ok) { ST = r.state; sh.remove(); toast(x.name + ' signed: ' + r.yrs + ' more year' + (r.yrs > 1 ? 's' : '') + ' at ' + money(r.sal)); if (TAB === 'roster') roster() }
      else { $g('#exMsg').innerHTML = `<span style="color:var(--a2)">${H(r.msg)}</span>`; $g('#exSal').value = r.counter }
    } catch (e) { $g('#exMsg').innerHTML = `<span style="color:var(--r)">${H(e.message)}</span>` }
  };
}
const GRADE_C = {'A+': 'g', A: 'g', B: 'm', C: 'o', D: 'l', F: 'l'};
function ownerCard(s) {
  const o = s.owner; if (!o || !o.goals) return '';
  const g = o.goals, cls = o.sec >= 60 ? 'g' : o.sec >= 40 ? 'o' : 'l';
  return `<div class="card own-card"><div class="k" style="color:var(--gold)">OWNER · ${H(g.label)} GOALS</div><div class="own-top"><div><h2>${H(o.label)}</h2><div class="muted sm">Job security</div></div><b class="own-n ${cls}">${o.sec}</b></div>
   <div class="own-bar ${cls}"><i style="width:${o.sec}%"></i><u style="left:${o.fire_at}%"></u></div>
   <ul class="own-goals"><li>Win <b>${g.wins}+</b> games${o.pace ? ` <span class="muted sm">(on pace for ${o.pace})</span>` : ''}</li><li>${H(g.round_name)}</li><li>${g.tax ? 'Keep the luxury tax under <b>' + money(g.tax) + '</b>' : 'Stay under the luxury tax'}</li></ul>
   <button class="sm" id="aOwn">Owner report</button></div>`;
}
async function ownerModal() {
  const o = await safe(() => call('owner')); if (!o) return;
  const R = o.reviews.slice().reverse();
  modal('Owner report', 'JOB SECURITY ' + o.sec + ' · ' + o.label.toUpperCase(), `<p class="muted sm">Each season the owner grades wins, playoff depth and luxury tax against the goals set for your roster. Fall to ${o.fire_at} or lower after ${o.grace} seasons in a job and you are fired. Titles earn a bonus.</p>
   ${R.length ? `<table><tr><th>Season</th><th>Grade</th><th>Wins</th><th>Playoffs</th><th>Tax</th><th>Change</th><th>Security</th></tr>${R.map(r => `<tr><td>${H(r.label)} <span class="muted sm">${H(r.team)}</span></td><td><span class="ovr ${GRADE_C[r.grade] || 'm'}">${r.grade}</span></td><td>${r.wins} <span class="muted sm">/ ${r.target_wins}</span></td><td>${['Missed', 'R1', 'R2', 'Conf finals', 'Finals', 'Champions'][r.reach]} <span class="muted sm">/ ${['any', 'R1', 'R2', 'CF', 'Finals', 'title'][r.target_round]}</span></td><td>${money(r.tax)}</td><td>${r.delta > 0 ? '+' : ''}${r.delta}</td><td><b>${r.sec}</b></td></tr>`).join('')}</table>` : '<div class="muted">No reviews yet. The first one comes at the end of this season.</div>'}`);
}
function firedModal() {
  const o = ST.owner; if (!o || !o.fired || $g('#firedSheet')) return;
  const r = (o.reviews || []).slice(-1)[0] || {};
  const sh = document.createElement('div'); sh.className = 'sheet gm'; sh.id = 'firedSheet'; document.body.appendChild(sh);
  sh.innerHTML = `<div class="panel gmp"><div class="banner fired"><div class="k">THE OWNER HAS MADE A DECISION</div><h2>You have been fired</h2></div><div class="scroll"><p>After ${H(r.label || 'the season')} (${r.wins}-${82 - r.wins}, grade <b>${H(r.grade || 'F')}</b>) ownership lost confidence: job security ${o.sec}. The league is still yours to run. These teams want a new head of basketball operations:</p>
   ${o.offers.map(f => `<div class="mr"><span>${dot(f.color, f.abbr)} <b>${H(f.name)}</b><br><span class="sm muted">best player ${f.top} OVR · top-8 average ${f.avg8} · payroll ${money(f.payroll)}</span></span><button class="sm pri" data-job="${H(f.abbr)}">Take the job</button></div>`).join('')}</div></div>`;
  sh.querySelectorAll('[data-job]').forEach(b => b.onclick = () => safe(async () => { ST = await call('owner/newjob', {team: b.dataset.job}); sh.remove(); toast('You now run the ' + ST.name); gmTab('hub') }));
}
async function roster() {
  RT = RT || ST.my; const [rv, tm] = await Promise.all([call('roster?abbr=' + RT), call('teams')]);
  const mine = rv.mine, off = ['draft', 'fa'].includes(ST.phase);
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title row-t"><div><div class="k">ROSTER</div><h1 style="color:${H(rv.color)}">${H(rv.name)}</h1><div class="muted">${rv.players.length} players · coach ${H(rv.coach)} · ${mine ? 'your team' : 'view only except names/numbers'}</div></div>
   <div class="ctl"><select id="rtSel">${tm.map(t => `<option value="${t.abbr}" ${t.abbr === RT ? 'selected' : ''}>${H(t.name)}${t.mine ? ' (you)' : ''}</option>`).join('')}</select>${mine ? `<label class="chk"><input type="checkbox" id="rtAuto" ${rv.auto_rot ? 'checked' : ''}> Auto rotation</label>` : ''}</div></div>
   ${mine ? optCard(rv) : ''}${finCard(rv.fin, mine ? 'Your payroll' : rv.name + ' payroll')}${rv.dead && rv.dead.length ? `<div class="card"><h3>Dead money</h3>${rv.dead.map(d => `<div class="mr"><span>${H(d.name)} <span class="muted sm">waived</span></span><b>${money(d.s[0])}${d.s.length > 1 ? ' <span class="muted sm">(' + d.s.length + ' yrs)</span>' : ''}</b></div>`).join('')}</div>` : ''}
   <div class="card" style="overflow:auto"><table class="rt"><tr><th></th><th>#</th><th>Player</th><th>Pos</th><th>Age</th><th>Ht</th><th>OVR</th><th>POT</th><th>Salary</th><th>Thru</th><th>Role</th>${mine ? '<th>Start</th><th>MIN</th><th>Mood</th>' : ''}<th>Last season</th><th></th></tr>
   ${rv.players.map(p => `<tr><td>${p.rookie ? '<span class="chip">R</span>' : ''}</td><td>${H(p.num)}</td><td><a class="pl-link" data-pid="${H(p.id)}"><b>${H(p.name)}</b></a>${p.honors ? ` <span class="chip g">★${p.honors}</span>` : ''}${mine ? statusTags(p) : ''}</td><td>${p.pos}</td><td>${p.age}</td><td>${ht(p.ht)}</td><td>${ovrb(p.ovr)}</td><td class="muted">${p.pot}</td><td><b>${money(p.sal)}</b></td><td class="muted sm">${p.yrs ? (2025 + ST.idx + p.yrs - 1) + '-' + String((2025 + ST.idx + p.yrs) % 100).padStart(2, '0') : '-'}${p.locked ? ' <span class="chip">new</span>' : ''}</td><td class="muted rl" title="${H(p.role || '')}">${H(p.role || '')}</td>
    ${mine ? `<td><input type="checkbox" class="st" data-id="${H(p.id)}" ${p.starter ? 'checked' : ''}></td><td><input class="mn" data-id="${H(p.id)}" value="${p.tmin}" size="3" ${rv.auto_rot ? 'disabled' : ''}></td><td>${moodCell(p)}</td>` : ''}
    <td class="muted sm">${p.last ? `${p.last.pts}/${p.last.reb}/${p.last.ast} in ${p.last.gp} G` : '-'}</td><td class="acts"><button class="sm" data-ed="${H(p.id)}">Edit</button>${mine ? rosterBtns(p) : ''}${mine && canMove() ? `<button class="sm danger" data-wv="${H(p.id)}">Waive</button>` : ''}</td></tr>`).join('')}</table>
   ${mine ? '<div class="ctl" style="margin-top:12px"><button class="pri" id="rtSave">Save lineup</button><span class="muted sm">Pick exactly five starters. With auto rotation off you can set minutes by hand.</span></div>' : ''}</div></div>`;
  $g('#rtSel').onchange = e => { RT = e.target.value; roster() };
  if ($g('#rtAuto')) $g('#rtAuto').onchange = e => safe(async () => { await call('lineup', {auto: e.target.checked}); roster() });
  if ($g('#rtSave')) $g('#rtSave').onclick = () => safe(async () => {
    const starters = $$v('.st:checked').map(x => x.dataset.id); const auto = $g('#rtAuto').checked; const b = {starters, auto};
    if (!auto) { b.tmin = {}; $$v('.mn').forEach(x => b.tmin[x.dataset.id] = +x.value) }
    await call('lineup', b); toast('Lineup saved'); roster();
  });
  $$v('[data-ed]').forEach(b => b.onclick = () => editPlayer(rv.players.find(p => p.id === b.dataset.ed), rv.mine, roster));
  $$v('[data-wv]').forEach(b => b.onclick = () => confirmBox('Waive player', (q => 'Waive ' + H(q.name) + '? His ' + money(q.sal) + (q.yrs > 1 ? ' x ' + q.yrs + ' years' : '') + ' stays on your payroll as dead money.')(rv.players.find(p => p.id === b.dataset.wv)), 'Waive', () => safe(async () => { await call('waive', {pid: b.dataset.wv}); roster() }), true));
  wireFront(rv);
}
function editPlayer(p, mine, done) {
  const sh = modal('Edit ' + p.name, 'PLAYER', `<div class="form">
   <label>Name<input id="epName" value="${H(p.name)}" maxlength="28"></label><label>Number<input id="epNum" value="${H(p.num)}" size="3"></label>
   <label>Position<select id="epPos">${POS.map(x => `<option ${x === p.pos ? 'selected' : ''}>${x}</option>`).join('')}</select></label>
   <label>Height (in)<input id="epHt" type="number" min="60" max="96" value="${p.ht}"></label><label>Weight (lb)<input id="epWt" type="number" min="120" max="400" value="${p.wt}"></label></div>
   <p class="muted sm">Ratings of rostered players are set by the game and move with progression. Prospects have fully editable ratings (Prospects tab).</p>`, `<span class="sp"></span><button data-x>Cancel</button><button class="pri" id="epOk">Save</button>`);
  $g('#epOk').onclick = () => safe(async () => { await call('player/edit', {id: p.id, name: $g('#epName').value, num: $g('#epNum').value, pos: $g('#epPos').value, ht: +$g('#epHt').value, wt: +$g('#epWt').value}); sh.remove(); toast('Saved'); done() });
}

/* ------------------------------------------------------------ draft */
let DSORT = 'scout';
async function draft() {
  const d = await call('draft');
  if (!d.active) {
    root().innerHTML = `<div class="gm-wrap"><div class="gm-title"><div class="k">DRAFT</div><h1>Draft room</h1></div><div class="card empty-state"><h3>The draft opens after the season.</h3><p class="muted">Finish ${H(ST.season)}, advance to the offseason, and the lottery runs. Meanwhile you can scout and edit the incoming class: ${d.prospects.length} prospects.</p><div class="ctl"><button class="pri" data-go="prospects">Open prospect editor</button></div></div></div>`;
    return $v('[data-go]').onclick = () => gmTab('prospects');
  }
  const mineOnClock = d.clock === d.my, pk = d.picks, last = pk.slice(-12).reverse();
  const ps = d.prospects.slice().sort(DSORT === 'ovr' ? (a, b) => b.ovr - a.ovr : DSORT === 'pot' ? (a, b) => b.pot - a.pot : (a, b) => (b.ovr * .55 + b.pot * .45) - (a.ovr * .55 + a.pot * .45));
  const myPicks = d.order.map((t, i) => [t, i + 1]).filter(([t, n]) => t === d.my && n > d.pos).map(x => '#' + x[1]);
  root().innerHTML = `<div class="gm-wrap wide"><div class="draft-top ${mineOnClock ? 'mine' : ''}"><div class="dt-l"><div class="k">NBA DRAFT ${H(d.label)}</div><h1>${d.done ? 'Draft complete' : `Pick ${d.pos + 1} · ${H(d.names[d.clock])}`}</h1>
    <div class="muted">${d.done ? '60 picks made. Fill out your roster in free agency.' : (mineOnClock ? 'YOU ARE ON THE CLOCK' : 'Your picks left: ' + (myPicks.join(', ') || 'none'))}</div></div>
    <div class="ctl">${!d.done ? `<button class="pri" id="dtMine">Sim to my pick</button><button id="dtAll">Sim entire draft</button>` : '<button class="hot" data-go="fa">To free agency</button>'}</div></div>
   <div class="row"><div class="col" style="flex:3"><div class="card" style="overflow:auto;max-height:68vh"><div class="ctl" style="margin-bottom:8px"><h3 style="margin:0">Big board</h3><span class="chip g" title="Each point sharpens one prospect's ratings range. They reset every draft class.">Scouting points: ${d.scout_pts}</span><span class="sp"></span><span class="muted sm">Sort</span><div class="seg" id="dtSort">${[['scout', 'Scout grade'], ['ovr', 'OVR'], ['pot', 'POT']].map(([k, l]) => `<button data-k="${k}" class="${DSORT === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
    <table><tr><th>#</th><th>Prospect</th><th>Pos</th><th>Age</th><th>Ht</th><th>OVR</th><th>POT</th><th>Archetype</th><th>Scouting</th><th></th></tr>${ps.slice(0, 60).map((p, i) => `<tr><td class="muted">${i + 1}</td><td><a class="pl-link" data-pid="${H(p.id)}"><b>${H(p.name)}</b></a><div class="muted sm">${H(p.origin || '')}</div></td><td>${p.pos}</td><td>${p.age}</td><td>${ht(p.ht)}</td><td>${ovrb(p.ovr)}<div class="muted sm">${p.ovr_r[0]}-${p.ovr_r[1]}</div></td><td class="muted">${p.pot}<div class="sm">${p.pot_r[0]}-${p.pot_r[1]}</div></td><td class="muted sm">${H(p.role || '')}</td><td><span class="scl">${'●'.repeat(p.lvl)}${'○'.repeat(3 - p.lvl)}</span> ${p.lvl < 3 && d.scout_pts > 0 ? `<button class="sm" data-sc="${H(p.id)}">Scout</button>` : ''}</td><td>${mineOnClock ? `<button class="sm hot" data-pk="${H(p.id)}">Draft</button>` : ''}</td></tr>`).join('')}</table></div></div>
   <div class="col"><div class="card"><h3>Lottery</h3><div class="muted sm">Top 4 picks</div>${d.lottery.top4.map((t, i) => `<div class="lot">${i + 1}. <b>${H(d.names[t])}</b></div>`).join('')}</div>
   <div class="card"><h3>Pick ticker</h3>${last.length ? last.map(x => `<div class="tick ${x.team === d.my ? 'me' : ''}"><span class="n">${x.n}</span><div><b>${H(x.name)}</b> <span class="muted sm">${x.pos} · ${x.ovr}/${x.pot}</span><div class="muted sm">${H(d.names[x.team])}</div></div></div>`).join('') : '<div class="muted">No picks yet.</div>'}</div></div></div></div>`;
  $$v('[data-sc]').forEach(b => b.onclick = () => safe(async () => { const bx = $g('#v-gm .card[style*="max-height"]'), y = bx ? bx.scrollTop : 0; await call('scout', {pid: b.dataset.sc}); await draft(); const b2 = $g('#v-gm .card[style*="max-height"]'); if (b2) b2.scrollTop = y; }));
  $$v('#dtSort button').forEach(b => b.onclick = () => { DSORT = b.dataset.k; draft() });
  $$v('[data-pk]').forEach(b => b.onclick = () => safe(async () => { const r = await call('draft/pick', {pid: b.dataset.pk}); toast('Drafted ' + r.pick.name + ' (#' + r.pick.n + ')'); draft() }));
  if ($g('#dtMine')) $g('#dtMine').onclick = () => safe(async () => { await call('draft/sim', {to: 'mine'}); draft() });
  if ($g('#dtAll')) $g('#dtAll').onclick = () => confirmBox('Sim entire draft', 'Auto-draft for every remaining pick including yours?', 'Sim all', () => safe(async () => { await call('draft/sim', {to: 'end'}); draft() }));
  if ($v('[data-go]')) $v('[data-go]').onclick = () => gmTab('fa');
}

/* ------------------------------------------------------------ prospects */
async function prospects() {
  const d = await call('prospects'); const ps = d.prospects.slice().sort((a, b) => (b.ovr * .55 + b.pot * .45) - (a.ovr * .55 + a.pot * .45));
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title row-t"><div><div class="k">PROSPECTS · ${H(d.label)} CLASS</div><h1>Prospect editor</h1><div class="muted">${ps.length} prospects. Click a name to edit everything: name, age, size, OVR, POT and all 28 ratings.</div></div>
   <div class="ctl"><button id="prAdd" class="pri">+ Add prospect</button><button id="prRegen">Regenerate class</button><button id="prExp">Export</button><button id="prImp">Import</button></div></div>
   <div class="card" style="overflow:auto"><table class="rt"><tr><th>#</th><th>Name</th><th>Pos</th><th>Age</th><th>Ht</th><th>Wt</th><th>OVR</th><th>POT</th><th>Archetype</th><th>From</th><th></th></tr>
   ${ps.map((p, i) => `<tr><td class="muted">${i + 1}</td><td><a data-e="${H(p.id)}" class="pl-edit"><b>${H(p.name)}</b></a></td><td>${p.pos}</td><td>${p.age}</td><td>${ht(p.ht)}</td><td>${p.wt}</td><td>${ovrb(p.ovr)}</td><td class="muted">${p.pot}</td><td class="muted sm">${H(p.role || '')}</td><td class="muted sm">${H(p.origin || '')}</td><td class="acts"><button class="sm" data-e="${H(p.id)}">Edit</button><button class="sm danger" data-d="${H(p.id)}">×</button></td></tr>`).join('')}</table></div></div>`;
  $$v('[data-e]').forEach(b => b.onclick = () => editProspect(ps.find(p => p.id === b.dataset.e)));
  $$v('[data-d]').forEach(b => b.onclick = () => safe(async () => { await call('prospect/delete', {id: b.dataset.d}); prospects() }));
  $g('#prAdd').onclick = () => safe(async () => { const r = await call('prospect/add', {}); const d2 = await call('prospects'); await prospects(); editProspect(d2.prospects.find(p => p.id === r.id)) });
  $g('#prRegen').onclick = () => confirmBox('Regenerate class', 'Replace the whole class with new randomly generated prospects? Your edits to this class will be lost.', 'Regenerate', () => safe(async () => { await call('prospect/regen', {}); prospects() }), true);
  $g('#prExp').onclick = () => download('export/prospects', 'gmlab-prospects.json');
  $g('#prImp').onclick = () => fileRead('.json', d => safe(async () => { const r = await call('import/prospects', {data: d}); toast('Imported ' + r.count + ' prospects'); prospects() }));
}
function editProspect(p) {
  if (!p) return;
  const sh = modal('Edit prospect', 'PROSPECT EDITOR', `<div class="form">
   <label>Name<input id="pName" value="${H(p.name)}" maxlength="28"></label><label>Position<select id="pPos">${POS.map(x => `<option ${x === p.pos ? 'selected' : ''}>${x}</option>`).join('')}</select></label><label>Age<input id="pAge" type="number" min="17" max="30" value="${p.age}"></label>
   <label>Height (in)<input id="pHt" type="number" min="60" max="96" value="${p.ht}"></label><label>Weight<input id="pWt" type="number" min="120" max="400" value="${p.wt}"></label><label>From<input id="pOr" value="${H(p.origin || '')}" maxlength="28"></label>
   <label>OVR <b id="pOv">${p.ovr}</b><input id="pOvr" type="range" min="30" max="99" value="${p.ovr}"></label><label>POT <b id="pPv">${p.pot}</b><input id="pPot" type="range" min="30" max="99" value="${p.pot}"></label></div>
   <p class="muted sm">Moving OVR shifts every rating proportionally. Editing individual ratings below recalculates OVR (rating changes win over the OVR slider when both are touched).</p>
   <div class="sec">Ratings</div><div class="rg">${RKEYS.filter(k => k in p.ratings).map(k => `<label><span>${RNAME[k] || k}</span><b data-v="${k}">${p.ratings[k]}</b><input type="range" min="25" max="99" data-k="${k}" value="${p.ratings[k]}"></label>`).join('')}</div>`,
   `<span class="sp"></span><button data-x>Cancel</button><button class="pri" id="pOk">Save prospect</button>`);
  $g('#pOvr').oninput = e => $g('#pOv').textContent = e.target.value; $g('#pPot').oninput = e => $g('#pPv').textContent = e.target.value;
  let touched = false; $$g('.rg input').forEach(i => i.oninput = () => { touched = true; sh.querySelector(`[data-v="${i.dataset.k}"]`).textContent = i.value });
  $g('#pOk').onclick = () => safe(async () => {
    const b = {id: p.id, name: $g('#pName').value, pos: $g('#pPos').value, age: +$g('#pAge').value, ht: +$g('#pHt').value, wt: +$g('#pWt').value, origin: $g('#pOr').value};
    if (touched) { b.ratings = {}; $$g('.rg input').forEach(i => { if (+i.value !== p.ratings[i.dataset.k]) b.ratings[i.dataset.k] = +i.value }) } else if (+$g('#pOvr').value !== p.ovr) b.ovr = +$g('#pOvr').value;
    b.pot = +$g('#pPot').value; await call('player/edit', b); sh.remove(); toast('Prospect saved'); prospects();
  });
}

/* ------------------------------------------------------------ free agents */
async function fa() {
  const d = await call('fa'), open = canMove();
  const rows = d.fa.slice(0, 90).map(p => {
    const mx = p.bird ? 5 : 4, yo = Array.from({length: mx}, (_, i) => `<option value="${i + 1}" ${i + 1 === Math.min(p.yrs, mx) ? 'selected' : ''}>${i + 1} yr${i ? 's' : ''}</option>`).join('');
    const badge = p.bird ? '<span class="chip g">Bird rights</span>' : p.how === 'min' ? '<span class="chip">Minimum</span>' : p.how === 'mle' ? '<span class="chip">MLE</span>' : p.how === 'cap' ? '<span class="chip">Cap space</span>' : '<span class="chip off">Cannot afford</span>';
    return `<tr><td><a class="pl-link" data-pid="${H(p.id)}"><b>${H(p.name)}</b></a></td><td>${p.pos}</td><td>${p.age}</td><td>${ovrb(p.ovr)}</td><td class="muted">${p.pot}</td><td><b>${money(p.ask)}</b></td><td><select data-y="${H(p.id)}" class="sm">${yo}</select></td><td title="${H(p.note || '')}">${badge}</td><td><button class="sm pri" data-s="${H(p.id)}" ${open && p.how && d.roster < d.max ? '' : 'disabled'}>Sign</button></td></tr>`;
  }).join('');
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title row-t"><div><div class="k">FREE AGENCY${d.phase === 'fa' ? ' · WEEK ' + d.week + ' OF 4' : ''}</div><h1>Free agents</h1><div class="muted">Roster ${d.roster}/${d.max} (minimum ${d.min} to start a season). ${d.roster > d.max ? `<span class="warnline">Waive ${d.roster - d.max} before the season.</span>` : d.roster < d.min ? `<span class="warnline">Sign ${d.min - d.roster} more.</span>` : ''} Mid-level exception: <b>${d.mle_used ? 'used' : 'available'}</b>. ${d.phase === 'draft' ? 'Open market starts after the draft; re-sign your own players now.' : ''}</div></div>
   <div class="ctl">${d.phase === 'fa' && d.week < 4 ? '<button class="hot" id="faAdv">Advance one week</button>' : ''}</div></div>
   <div class="row"><div class="col" style="flex:3"><div class="card" style="overflow:auto;max-height:70vh"><h3>Available (${d.fa.length})</h3><div class="muted sm" style="margin-bottom:8px">Asking prices cool off each week a player stays unsigned. CPU teams with cap room sign the best players as weeks pass.</div><table><tr><th>Player</th><th>Pos</th><th>Age</th><th>OVR</th><th>POT</th><th>Asking</th><th>Years</th><th>Route</th><th></th></tr>${rows}</table></div></div>
   <div class="col">${finCard(d.fin)}<div class="card"><h3>Your roster</h3>${d.mine.map(p => `<div class="mr"><span>${ovrb(p.ovr)} <b>${H(p.name)}</b> <span class="muted sm">${money(p.sal)} · ${p.yrs}y</span></span><button class="sm danger" data-w="${H(p.id)}" ${open ? '' : 'disabled'}>Waive</button></div>`).join('')}</div></div></div></div>`;
  $$v('[data-s]').forEach(b => b.onclick = () => safe(async () => { const r = await call('sign', {pid: b.dataset.s, yrs: +$v(`[data-y="${b.dataset.s}"]`).value}); toast('Signed ' + r.name); await refresh(); fa() }));
  $$v('[data-w]').forEach(b => b.onclick = () => safe(async () => { const r = await call('waive', {pid: b.dataset.w}); toast('Waived ' + r.name + ' (salary stays on the books)'); await refresh(); fa() }));
  if ($v('#faAdv')) $v('#faAdv').onclick = () => safe(async () => { await call('fa/advance', {}); toast('A week of free agency passes'); await refresh(); fa() });
}

/* ------------------------------------------------------------ trade machine */
let TM = {ab: null, give: new Set(), get: new Set(), ev: null, tm: 0};
const asRow = (a, side, on) => a.val === undefined ? '' : `<div class="as ${on ? 'on' : ''} ${a.locked ? 'lk' : ''}" data-side="${side}" data-a="${H(a.id)}">
  <span class="ck">${on ? '✓' : ''}</span><div class="ai"><b>${a.pid || a.pos ? `<a class="pl-link" data-pid="${H(a.id)}">${H(a.name)}</a>` : H(a.name || (a.year + ' R' + a.rd + ' pick'))}</b><span class="muted sm">${a.pos ? a.pos + ' · ' + a.age + 'y · ' + money(a.sal) + ' thru ' + a.yrs + 'y' : (a.own_orig ? 'own' : H(a.orig_name || a.orig)) + ' · proj. #' + a.slot}</span></div>${a.ovr ? ovrb(a.ovr) : ''}<span class="av">${a.val}</span></div>`;
async function trade() {
  const [tms, mine] = await Promise.all([call('teams'), call('trade/assets')]);
  if (!TM.ab || TM.ab === ST.my) TM.ab = tms.find(t => !t.mine).abbr;
  const [theirs, log] = await Promise.all([call('trade/assets?abbr=' + TM.ab), call('trade/log')]);
  TM.mine = mine; TM.theirs = theirs;
  const lst = (as, side, set) => as.players.concat(as.picks).map(a => asRow(a, side, set.has(a.id))).join('');
  const closed = !ST.trade_open;
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title row-t"><div><div class="k">TRADE MACHINE</div><h1>Trades</h1><div class="muted">${closed ? `<span class="warnline">${H(ST.trade_note || 'Trading is closed.')}</span>` : H(ST.trade_note || 'Trading is open.')} The AI judges asset value, contract surplus, team direction (rebuilding teams love youth and picks; contenders want current wins), and luxury tax. Salary matching applies over the cap.</div></div>
   <div class="ctl"><select id="tmSel">${tms.filter(t => !t.mine).map(t => `<option value="${t.abbr}" ${t.abbr === TM.ab ? 'selected' : ''}>${H(t.name)}</option>`).join('')}</select><button id="tmBlock">Trading block</button></div></div>
   <div class="tm"><div class="card tmc"><h3 style="color:${H(mine.color)}">You send · ${H(mine.name)}</h3><div class="muted sm">${money(mine.fin.payroll)} payroll · ${mine.roster} players</div><div class="tml">${lst(mine, 'give', TM.give)}</div></div>
   <div class="tmid card"><div id="tmSum" class="tms"></div></div>
   <div class="card tmc"><h3 style="color:${H(theirs.color)}">You receive · ${H(theirs.name)} <span class="chip">${H(theirs.mode)}</span></h3><div class="muted sm">${money(theirs.fin.payroll)} payroll · ${theirs.roster} players</div><div class="tml">${lst(theirs, 'get', TM.get)}</div></div></div>
   <div class="card"><h3>Trade history</h3>${log.trades.length ? log.trades.map(t => `<div class="mr"><span><b>${H(t.team_name)}</b> <span class="muted sm">${H(t.season)}</span><br><span class="sm">Sent: ${H(t.gave.join(', ') || 'nothing')} · Got: ${H(t.got.join(', ') || 'nothing')}</span></span></div>`).join('') : '<div class="muted">No trades yet.</div>'}</div></div>`;
  $v('#tmSel').onchange = e => { TM.ab = e.target.value; TM.give.clear(); TM.get.clear(); TM.ev = null; trade() };
  $$v('.as').forEach(el => el.onclick = () => { if (el.classList.contains('lk')) return toast('Just signed: cannot be traded until the season starts.'); const set = el.dataset.side === 'give' ? TM.give : TM.get, id = el.dataset.a; set.has(id) ? set.delete(id) : set.add(id); el.classList.toggle('on'); el.querySelector('.ck').textContent = set.has(id) ? '✓' : ''; tmEval() });
  $v('#tmBlock').onclick = tmBlock; tmEval();
}
function tmEval() { clearTimeout(TM.tm); TM.tm = setTimeout(async () => { const r = await safe(() => call('trade/eval', {abbr: TM.ab, give: [...TM.give], get: [...TM.get]})); if (r && $v('#tmSum')) { TM.ev = r; tmSum(r) } }, 120) }
function tmSum(r) {
  const el = $v('#tmSum'), me = r.pay[ST.my], th = r.pay[TM.ab]; const ev = r.eval;
  const sel = (set, as) => as.players.concat(as.picks).filter(a => set.has(a.id));
  const sal = list => list.reduce((x, a) => x + (a.sal || 0), 0);
  const out = sal(sel(TM.give, TM.mine)), inn = sal(sel(TM.get, TM.theirs));
  const V = {accept: ['They accept', 'ok'], close: ['Close: they want a bit more', 'mid'], reject: ['They turn it down', 'bad'], invalid: ['Not allowed', 'bad']}[r.verdict];
  const pct = ev ? Math.max(0, Math.min(100, 50 + (ev.gain - ev.need) * 3)) : 50;
  const pl = (ab, q) => `<div class="kv sm"><span>${H(ab)}</span><span>${money(q.before)} → <b class="${q.after > q.tax ? 'warnline' : ''}">${money(q.after)}</b></span></div>`;
  el.innerHTML = `<div class="verdict ${V[1]}">${V[0]}</div>${ev ? `<div class="vm"><b style="left:${pct}%"></b></div><div class="muted sm" style="text-align:center">AI gets ${ev.ai_receives} · gives ${ev.ai_gives} (value)</div>` : ''}
   ${r.problems.length ? `<ul class="prob">${r.problems.map(p => `<li>${H(p)}</li>`).join('')}</ul>` : ''}
   <div style="margin:10px 0">${pl(ST.my, me)}${pl(TM.ab, th)}</div><div class="muted sm">Salary out ${money(out)} · in ${money(inn)}</div>
   <div class="ctl col-c"><button id="tmBal">Ask AI to balance</button><button class="pri" id="tmGo" ${r.verdict === 'accept' && ST.trade_open ? '' : 'disabled'}>Propose trade</button><button id="tmClr" class="sm">Clear</button></div>`;
  $v('#tmBal').onclick = () => safe(async () => { const b = await call('trade/balance', {abbr: TM.ab, give: [...TM.give], get: [...TM.get]}); TM.give = new Set(b.give); TM.get = new Set(b.get); (b.notes || []).length && toast(b.notes.join(' '), 6000); await trade() });
  $v('#tmClr').onclick = () => { TM.give.clear(); TM.get.clear(); trade() };
  $v('#tmGo').onclick = () => confirmBox('Propose trade', 'Send the assets on the left and receive the ones on the right? Contracts transfer with the players.', 'Trade', () => safe(async () => { const r = await call('trade/do', {abbr: TM.ab, give: [...TM.give], get: [...TM.get]}); ST = r.state; paintHud(); TM.give.clear(); TM.get.clear(); toast('Trade complete'); trade() }));
}
async function tmBlock() {
  if (!TM.give.size) return toast('Select what you want to shop on the left first.');
  const r = await safe(() => call('trade/offers', {give: [...TM.give]})); if (!r) return;
  const sh = modal('Trading block', 'OFFERS FOR YOUR ASSETS', r.offers.length ? r.offers.map((o, i) => `<div class="mr"><span>${dot(o.color, o.team)} <b>${H(o.name)}</b><br><span class="sm muted">would send ${H(o.get_names.join(', '))}</span></span><button class="sm pri" data-o="${i}">Load</button></div>`).join('') : '<div class="muted">No team would give back a fair package for that.</div>');
  sh.querySelectorAll('[data-o]').forEach(b => b.onclick = () => { const o = r.offers[+b.dataset.o]; TM.ab = o.team; TM.get = new Set(o.get); sh.remove(); trade() });
}

/* ------------------------------------------------------------ payroll */
async function payrollTab() {
  const [d, rv] = await Promise.all([call('payrolls'), call('roster')]);
  const ln = d.lines, yrs = [0, 1, 2, 3].map(i => rv.players.reduce((x, p) => x + (p.s[i] || 0), 0) + (rv.dead || []).reduce((x, q) => x + (q.s[i] || 0), 0));
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">PAYROLL</div><h1>League finances</h1></div><div class="row"><div class="col" style="flex:3"><div class="card" style="overflow:auto"><h3>Team payrolls</h3><table><tr><th>Team</th><th>Players</th><th>Payroll</th><th>Status</th><th>Tax bill</th><th>Dead</th></tr>
   ${d.teams.map(t => `<tr ${t.mine ? 'style="background:rgba(25,211,255,.1)"' : ''}><td>${dot(t.color, t.abbr)} <b>${H(t.name)}</b></td><td>${t.n}</td><td><b>${money(t.payroll)}</b></td><td class="muted sm">${H(t.tag)}</td><td class="${t.tax_bill > 0 ? 'warnline' : 'muted'}">${t.tax_bill > 0 ? money(t.tax_bill) : '-'}</td><td class="muted">${t.dead ? money(t.dead) : '-'}</td></tr>`).join('')}</table></div></div>
   <div class="col">${finCard(rv.fin)}<div class="card"><h3>League lines</h3><div class="kv2 sm"><span>Salary cap</span><b>${money(ln.cap)}</b><span>Minimum payroll</span><b>${money(ln.floor)}</b><span>Luxury tax</span><b>${money(ln.tax)}</b><span>First apron</span><b>${money(ln.apron1)}</b><span>Second apron</span><b>${money(ln.apron2)}</b><span>Max contract</span><b>${money(ln.max)}</b><span>Minimum contract</span><b>${money(ln.min)}</b><span>Mid-level exception</span><b>${money(ln.mle)}</b></div><div class="muted sm" style="margin-top:8px">Tax is $1.50 per $1 over the line, charged at season's end. Over the second apron you cannot sign or take back salary.</div></div>
   <div class="card"><h3>Your commitments</h3>${yrs.map((v, i) => `<div class="mr"><span>${2025 + ST.idx + i}-${String((2026 + ST.idx + i) % 100).padStart(2, '0')}</span><b>${money(v)}</b></div>`).join('')}</div></div></div></div>`;
}

/* ------------------------------------------------------------ league / history */
async function league() {
  const h = await call('history'), tm = await call('teams'); const titles = Object.entries(h.titles).sort((a, b) => b[1] - a[1]); const nm = Object.fromEntries(tm.map(t => [t.abbr, t.name]));
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">LEAGUE</div><h1>History</h1></div><div class="row"><div class="col" style="flex:3"><div class="card" style="overflow:auto"><h3>Season by season</h3>${h.seasons.length ? `<table><tr><th>Season</th><th>Champion</th><th>Finals MVP</th><th>MVP</th><th>ROY</th><th>You</th><th></th></tr>${h.seasons.slice().reverse().map(s => `<tr><td>${H(s.label)}</td><td><b>${H(s.champ_name || '-')}</b></td><td>${H(s.finals_mvp || '-')}</td><td>${H(((s.awards || {}).MVP || [{}])[0].name || '-')}</td><td>${H(((s.awards || {}).ROY || [{}])[0].name || '-')}</td><td>${s.mine.w}-${s.mine.l} <span class="muted sm">${H(s.mine.result || '')}</span></td><td>${s.has_wrap ? `<button class="sm" data-wrap="${s.idx}">Wrap-up</button>` : ''}</td></tr>`).join('')}</table>` : '<div class="muted">The first season has not been completed yet.</div>'}</div></div>
   <div class="col"><div class="card"><h3>Championships</h3>${titles.length ? titles.map(([a, n]) => `<div class="mr"><span>${H(nm[a] || a)}</span><b>${n}</b></div>`).join('') : '<div class="muted">None yet.</div>'}</div>
   <div class="card"><h3>Retired stars</h3>${h.retired.length ? h.retired.slice().reverse().slice(0, 14).map(r => `<div class="mr"><span><b>${H(r.name)}</b> <span class="muted sm">${r.ovr} OVR · ${H(r.team || '')}</span></span><span class="muted sm">${H(r.year)}</span></div>`).join('') : '<div class="muted">No notable retirements yet.</div>'}</div>
   ${h.reloc.length ? `<div class="card"><h3>Franchise moves</h3>${h.reloc.map(r => `<div class="mr"><span>${H(r.from || r.old || '')} → <b>${H(r.to || r.city || '')}</b></span><span class="muted sm">${H(r.season || '')}</span></div>`).join('')}</div>` : ''}</div></div></div>`;
  $$v('[data-wrap]').forEach(b => b.onclick = () => showWrap(+b.dataset.wrap));
}

/* ------------------------------------------------------------ franchise (rebrand + relocation) */
async function franchise() {
  const [tm, rel] = await Promise.all([call('teams'), call('reloc')]); const me = rel.current;
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">FRANCHISE</div><h1>Franchise office</h1></div><div class="row">
  <div class="col"><div class="card"><h3>Rebrand a team</h3><p class="muted sm">Change nickname, color or coach of any team. City changes only happen through relocation.</p>
   <div class="form"><label>Team<select id="frT">${tm.map(t => `<option value="${t.abbr}" ${t.mine ? 'selected' : ''}>${H(t.name)}</option>`).join('')}</select></label><label>Nickname<input id="frN" maxlength="28"></label><label>Head coach<input id="frC" maxlength="28"></label><label>Color<input id="frCol" type="color"></label></div>
   <div class="ctl" style="margin-top:10px"><button class="pri" id="frOk">Apply rebrand</button></div></div></div>
  <div class="col" style="flex:2"><div class="card reloc"><h3>Relocate ${H(me.city)} ${H(me.nick)}</h3>
   ${rel.allowed ? `<p class="muted sm">Pick a new market. We suggest a division by geography; you decide. Your franchise history, players and records move with you.</p>
   <div class="mk">${rel.markets.map((m, i) => `<div class="mkc" data-m="${i}" style="--c:${H(m.color)}">${dot(m.color, m.abbr)}<div><b>${H(m.city)}</b><div class="muted sm">${H(m.nick)} · suggests ${H(m.suggest)}</div></div></div>`).join('')}<div class="mkc" data-m="custom" style="--c:#8392b0">${dot('#8392b0', '+')}<div><b>Custom city</b><div class="muted sm">Choose everything</div></div></div></div>
   <div id="rlForm"></div>` : `<div class="lock"><div class="ico">🔒</div><div><b>Relocation is closed.</b><div class="muted">Franchises can only move in the offseason (draft or free agency). ${H(PHASE[rel.phase] || rel.phase)} right now.</div></div></div>`}</div></div></div></div>`;
  const fillTeam = () => { const t = tm.find(x => x.abbr === $g('#frT').value); $g('#frN').value = t.name.split(' ').slice(-1)[0]; $g('#frCol').value = t.color; };
  const loadT = async () => { const r = await call('roster?abbr=' + $g('#frT').value); $g('#frN').value = r.nick; $g('#frC').value = r.coach; $g('#frCol').value = r.color };
  $g('#frT').onchange = loadT; loadT();
  $g('#frOk').onclick = () => safe(async () => { await call('team/edit', {abbr: $g('#frT').value, nick: $g('#frN').value, coach: $g('#frC').value, color: $g('#frCol').value}); toast('Rebrand applied'); await refresh(); franchise() });
  $$v('.mkc').forEach(c => c.onclick = () => { $$v('.mkc').forEach(x => x.classList.remove('on')); c.classList.add('on'); relForm(c.dataset.m === 'custom' ? null : rel.markets[+c.dataset.m], rel) });
}
function relForm(m, rel) {
  const divs = Object.keys(rel.divs); const m2 = m || {city: '', nick: '', abbr: '', color: '#19d3ff', suggest: divs[0]};
  $g('#rlForm').innerHTML = `<div class="form"><label>City<input id="rlC" value="${H(m2.city)}" maxlength="28"></label><label>Nickname<input id="rlN" value="${H(m2.nick || rel.current.nick)}" maxlength="28"></label><label>Abbreviation<input id="rlA" value="${H(m2.abbr)}" maxlength="4" size="4"></label>
   <label>Color<input id="rlCol" type="color" value="${H(m2.color)}"></label><label>Division<select id="rlD">${divs.map(d => `<option ${d === m2.suggest ? 'selected' : ''}>${H(d)}</option>`).join('')}</select></label></div>
   ${m ? '' : '<div class="form"><label>Latitude<input id="rlLa" type="number" step="0.1" placeholder="optional"></label><label>Longitude<input id="rlLo" type="number" step="0.1" placeholder="optional"></label></div>'}
   <div class="ctl" style="margin-top:12px"><button class="hot" id="rlGo">Relocate franchise</button><span class="muted sm">Moving into a full division swaps a team so every division keeps five.</span></div>`;
  $g('#rlGo').onclick = () => confirmBox('Relocate franchise', `Move to ${H($g('#rlC').value)} as the ${H($g('#rlN').value)}? This is permanent for this career.`, 'Relocate', () => safe(async () => {
    const b = {city: $g('#rlC').value, nick: $g('#rlN').value, abbr: $g('#rlA').value.toUpperCase(), color: $g('#rlCol').value, division: $g('#rlD').value};
    if ($g('#rlLa') && $g('#rlLa').value) { b.lat = +$g('#rlLa').value; b.lon = +$g('#rlLo').value }
    const r = await call('relocate', b); ST = r.state; paintHud(); toast('Welcome to ' + ST.name); franchise();
  }), true);
}

/* ------------------------------------------------------------ tools */
async function tools() {
  const tm = await call('teams');
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">TOOLS</div><h1>Import &amp; export</h1><p class="muted">Share rosters and draft classes as small JSON files, or export the whole league as a file you can start a new career from.</p></div>
  <div class="card cm-entry" style="margin-bottom:14px;border-color:#ffcb47"><div class="row-t" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap"><div><h3 style="margin:0">Commissioner Mode</h3><div class="muted sm">Lockouts, suspensions, trading block for any team, team game plans, spectator sandbox.</div></div><div class="ctl"><button class="pri" id="tlCm">Open Commissioner</button><button id="tlBug">Report a bug</button></div></div></div>
  <div class="row"><div class="col"><div class="card"><h3>Rosters</h3><label class="fl">Team</label><select id="tlT" style="width:100%">${tm.map(t => `<option value="${t.abbr}" ${t.mine ? 'selected' : ''}>${H(t.name)}</option>`).join('')}</select>
   <div class="ctl" style="margin-top:10px"><button class="pri" id="tlEx">Export roster</button></div>
   <label class="fl">Import into this team</label><div class="ctl"><select id="tlM"><option value="replace">Replace roster</option><option value="add">Add to roster</option></select><button id="tlIm">Choose file…</button></div></div></div>
  <div class="col"><div class="card"><h3>Draft class</h3><p class="muted sm">Share custom prospect classes.</p><div class="ctl"><button class="pri" id="tlPe">Export prospects</button><button id="tlPi">Import prospects</button></div></div>
  <div class="card"><h3>Whole league</h3><p class="muted sm">Exports every team and player in this career. In the New Career screen choose <b>Import a league file</b> to start from it.</p><div class="ctl"><button class="pri" id="tlLe">Export league</button></div></div></div></div></div>`;
  $g('#tlCm').onclick = () => gmTab('comm'); $g('#tlBug').onclick = () => window.reportBug();
  $g('#tlEx').onclick = () => download('export/roster?abbr=' + $g('#tlT').value, 'gmlab-roster.json');
  $g('#tlIm').onclick = () => fileRead('.json', d => safe(async () => { const r = await call('import/roster', {abbr: $g('#tlT').value, data: d, mode: $g('#tlM').value}); toast('Imported ' + r.count + ' players'); }));
  $g('#tlPe').onclick = () => download('export/prospects', 'gmlab-prospects.json');
  $g('#tlPi').onclick = () => fileRead('.json', d => safe(async () => { const r = await call('import/prospects', {data: d}); toast('Imported ' + r.count + ' prospects') }));
  $g('#tlLe').onclick = () => download('export/league', 'gmlab-league.json');
}

/* GM Mode > Strategy: scoring options (usage) and rotation timeline */
let STR = null, TLG = null;
async function strategy() {
  STR = await call('strategy'); TLG = STR.timeline.grid.map(b => b.slice());
  paintStrategy();
}
function paintStrategy() {
  const U = STR.usage, P = STR.players, nm = id => (P.find(p => p.id === id) || {}).name || '-';
  const roster = P.filter(p => !String(p.status).startsWith('out'));
  const opt = k => U.mode === 'manual' ? (U.opts[k] || '') : (U.auto[k] || '');
  const sel = k => `<label class="so"><span class="k">OPTION ${k + 1}</span><select data-opt="${k}" ${U.mode === 'auto' ? 'disabled' : ''}>${k > 0 ? '<option value="">None</option>' : ''}${roster.map(p => `<option value="${H(p.id)}" ${opt(k) === p.id ? 'selected' : ''}>${H(p.name)} · ${p.pos} · ${p.ovr}</option>`).join('')}</select></label>`;
  const adapt = p => p.adapt == null ? '' : `<span class="stbar ${p.adapt >= 90 ? 'g' : p.adapt >= 60 ? 'o' : 'r'}" title="${p.jump > 0 ? '+' + p.jump + '% more shots than he is used to' : 'at his normal volume'}"><i style="width:${p.adapt}%"></i></span><span class="muted sm"> ${p.adapt}%</span>`;
  const rows = U.players.filter(p => p.tgt != null).map(p => `<tr class="${p.opt ? 'opt' : ''}"><td>${p.opt ? `<span class="chip g">OPTION ${p.opt}</span>` : '<span class="muted sm">role</span>'}</td><td><b>${H(p.name)}</b> <span class="muted sm">${p.pos}</span></td><td>${ovrb(p.ovr)}</td><td>${p.tmin}</td><td>${p.base}<div class="muted sm">${H(p.src)}</div></td><td>${p.usual}</td><td><b>${p.tgt}</b></td><td><b>${p.fga}</b></td><td>${adapt(p)}</td></tr>`).join('');
  const blocks = Array.from({length: 16}, (_, b) => b), cnt = b => TLG[b] ? TLG[b].length : 0;
  const mins = id => TLG.reduce((s, blk) => s + (blk.includes(id) ? 3 : 0), 0);
  const tlOn = STR.timeline.on;
  root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">STRATEGY</div><h1>Usage &amp; Rotation</h1><div class="muted">Decide who takes the shots and who is on the floor when. Both are saved with your team and used in every game you play or sim.</div></div>
   <div class="card"><div class="row-t"><div><h3 style="margin:0">Scoring options</h3><div class="muted sm" style="max-width:760px">Your first, second and third options carry the shot volume of the team's three biggest shooters. <b>Auto</b> follows what each player averaged on his past team or last season (never his ratings). A player pushed into a bigger role than he is used to shoots worse and turns it over more at first, then gets comfortable over about 25 to 30 games. Thin supporting casts push extra shots onto their best scorers.</div></div>
    <div class="seg"><button data-um="auto" class="${U.mode === 'auto' ? 'on' : ''}">Auto</button><button data-um="manual" class="${U.mode === 'manual' ? 'on' : ''}">Manual</button></div></div>
    <div class="sogrid">${sel(0)}${sel(1)}${sel(2)}</div>
    ${U.mode === 'manual' ? '<div class="ctl" style="margin-top:8px"><button class="pri" id="uSave">Save scoring options</button><span class="muted sm">Option 1 gets the biggest slot. Anyone not named stops being a volume shooter.</span></div>' : `<div class="muted sm" style="margin-top:8px">Auto picked ${U.auto.map(nm).map(H).join(', ')}. Switch to Manual to choose your own.</div>`}
    <div style="overflow:auto;margin-top:12px"><table class="rt"><tr><th>Role</th><th>Player</th><th>OVR</th><th>MIN</th><th>Past FGA/36</th><th>Used to</th><th>Target</th><th>FGA/G</th><th>Comfort</th></tr>${rows}</table></div></div>
   <div class="card"><div class="row-t"><div><h3 style="margin:0">Rotation timeline</h3><div class="muted sm" style="max-width:760px">Each column is 3 minutes of game time (four per quarter) and needs exactly five players. Minutes and the timeline stay linked: type minutes and press Generate, or click cells and the minutes update. Players are subbed at the next dead ball. Garbage time and overtime fall back to the coach.</div></div>
    <div class="ctl"><span class="chip ${tlOn ? 'g' : ''}">${tlOn ? 'TIMELINE ON' : STR.auto_rot ? 'AUTO ROTATION' : 'MINUTES ONLY'}</span></div></div>
    <div style="overflow:auto;margin-top:10px"><table class="tlg"><tr><th></th>${blocks.map(b => `<th class="${b % 4 === 0 ? 'q' : ''}">${b % 4 === 0 ? 'Q' + (b / 4 + 1) : ''}<div class="muted sm">${b * 3}'</div></th>`).join('')}<th>MIN</th><th>Set</th></tr>
     ${roster.map(p => `<tr><td class="pn"><b>${H(p.name)}</b> <span class="muted sm">${p.pos}</span></td>${blocks.map(b => `<td class="c ${b % 4 === 0 ? 'q' : ''} ${(TLG[b] || []).includes(p.id) ? 'on' : ''}" data-b="${b}" data-id="${H(p.id)}"></td>`).join('')}<td class="mn2"><b>${mins(p.id)}</b></td><td><input class="tm" data-id="${H(p.id)}" size="3" value="${p.tmin}"></td></tr>`).join('')}
     <tr class="cnt"><td class="muted sm">On the floor</td>${blocks.map(b => `<td class="${cnt(b) === 5 ? 'okc' : 'badc'}">${cnt(b)}</td>`).join('')}<td></td><td></td></tr></table></div>
    <div class="ctl" style="margin-top:10px;flex-wrap:wrap"><button id="tGen">Generate from minutes</button><button class="pri" id="tSave" ${blocks.every(b => cnt(b) === 5) ? '' : 'disabled'}>Save timeline</button><button id="tOff" ${tlOn ? '' : 'disabled'}>Turn timeline off</button><span class="muted sm" id="tMsg">${blocks.every(b => cnt(b) === 5) ? '' : 'Every column needs five players.'}</span></div></div></div>`;
  $$v('[data-um]').forEach(b => b.onclick = () => safe(async () => {
    if (b.dataset.um === 'auto') { const r = await call('usage', {mode: 'auto'}); STR.usage = r.strategy.usage; toast('Scoring options on Auto') }
    else { const r = await call('usage', {mode: 'manual', opts: U.auto.slice(0, 3)}); STR.usage = r.strategy.usage; toast('Manual scoring options on, starting from the Auto picks') }
    paintStrategy();
  }));
  if ($v('#uSave')) $v('#uSave').onclick = () => safe(async () => {
    const opts = $$v('[data-opt]').map(s => s.value).filter(Boolean); const r = await call('usage', {mode: 'manual', opts}); STR.usage = r.strategy.usage; toast('Scoring options saved'); paintStrategy();
  });
  $$v('.tlg td.c').forEach(td => td.onclick = () => {
    const b = +td.dataset.b, id = td.dataset.id; TLG[b] = TLG[b] || []; const i = TLG[b].indexOf(id);
    if (i >= 0) TLG[b].splice(i, 1); else if (TLG[b].length < 5) TLG[b].push(id); else { toast('That column already has five players. Remove one first.'); return }
    STR.players.forEach(p => { p.tmin = mins(p.id) }); paintStrategy();
  });
  $v('#tGen').onclick = () => safe(async () => {
    const tmin = {}; $$v('.tm').forEach(x => tmin[x.dataset.id] = +x.value);
    await call('lineup', {starters: STR.starters, tmin}); const r = await call('timeline', {regenerate: true}); STR = await call('strategy'); TLG = STR.timeline.grid.map(b => b.slice()); toast('Timeline built from your minutes'); paintStrategy();
  });
  $v('#tSave').onclick = () => safe(async () => { await call('timeline', {grid: TLG}); STR = await call('strategy'); TLG = STR.timeline.grid.map(b => b.slice()); toast('Rotation timeline saved'); paintStrategy() });
  $v('#tOff').onclick = () => safe(async () => { await call('timeline', {on: false}); STR = await call('strategy'); TLG = []; toast('Timeline off. Minutes still apply.'); paintStrategy() });
}

})();

/* ------------------------------------------------------------ Commissioner Mode + bug reports */
(function () {
  const st = document.createElement('style');
  st.textContent = `.cm-hero{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}
  .cm-lock{border:1px solid #ff4d6a;background:linear-gradient(120deg,rgba(255,77,106,.16),rgba(255,77,106,.04));border-radius:12px;padding:16px 18px;margin-bottom:14px}
  .cm-lock h2{margin:2px 0 6px;color:#ff7a8f;letter-spacing:.04em}.cm-big{font-size:42px;font-weight:800;line-height:1}
  .cm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
  .cm-sl{display:grid;grid-template-columns:110px 1fr 54px;gap:8px;align-items:center;margin:5px 0;font-size:13px}.cm-sl input{width:100%}
  .cm-pl{max-height:300px;overflow:auto}.cm-pl table{font-size:13px}.cm-sw{display:flex;gap:10px;align-items:center;margin:8px 0}
  .cm-log{max-height:220px;overflow:auto;font-size:13px}.cm-log div{padding:4px 0;border-bottom:1px solid rgba(255,255,255,.07)}
  button.dng{border-color:#ff4d6a;color:#ff7a8f}button.dng:hover{background:rgba(255,77,106,.18)}
  #bugfab{position:fixed;left:12px;bottom:12px;z-index:60;font-size:12px;opacity:.55;padding:6px 10px;border-radius:20px}#bugfab:hover{opacity:1}
  .cm-tm{display:grid;grid-template-columns:1fr 1fr;gap:12px}.cm-tm select[multiple]{height:190px;width:100%}`;
  document.head.appendChild(st);

  // ---- error collector for bug reports
  const ERR = [];
  const keep = m => { ERR.push({t: new Date().toISOString(), m: String(m).slice(0, 600)}); if (ERR.length > 40) ERR.shift() };
  window.addEventListener('error', e => keep((e.message || 'error') + ' @' + (e.filename || '').split('/').pop() + ':' + e.lineno));
  window.addEventListener('unhandledrejection', e => keep('promise: ' + (e.reason && e.reason.message || e.reason)));
  const oe = console.error; console.error = function () { try { keep('console: ' + [...arguments].join(' ')) } catch (_) {} return oe.apply(console, arguments) };

  window.reportBug = function () {
    const m = document.createElement('div'); m.className = 'modal-bg'; m.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:300;display:flex;align-items:center;justify-content:center;padding:16px';
    m.innerHTML = `<div class="card" style="max-width:520px;width:100%"><div class="k">REPORT A BUG</div><h3 style="margin:2px 0 8px">What went wrong?</h3>
     <textarea id="bgD" rows="5" style="width:100%" placeholder="What were you doing, what did you expect, what happened instead?"></textarea>
     <label style="display:flex;gap:8px;margin:10px 0;font-size:13px"><input type="checkbox" id="bgS" checked> Include my GM save so the problem can be reproduced</label>
     <p class="muted sm">This downloads one .zip with your description, the last requests, any errors and (optionally) the save. Nothing is uploaded anywhere. Send the zip to whoever maintains the game.</p>
     <div class="ctl"><button class="pri" id="bgG">Download report</button><button id="bgX">Cancel</button></div></div>`;
    document.body.appendChild(m); m.querySelector('#bgX').onclick = () => m.remove();
    m.querySelector('#bgG').onclick = async () => {
      try {
        const gm = !!(document.querySelector('#v-gm') && !document.querySelector('#v-gm').classList.contains('hide')) || !!window.__gmOpen;
        const r = await fetch('/api/bugreport', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({desc: m.querySelector('#bgD').value, include_save: m.querySelector('#bgS').checked, errors: ERR, ua: navigator.userAgent, version: (window.VERSION || (typeof VERSION !== 'undefined' ? VERSION : '')), screen: location.hash || document.title, mode: gm ? 'gm' : 'main'})});
        const b = await r.blob(); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'gmlab-bugreport.zip'; document.body.appendChild(a); a.click(); a.remove(); m.remove(); toast('Bug report downloaded');
      } catch (e) { toast('Could not build the report: ' + e.message, 5000) }
    };
  };
  const fab = document.createElement('button'); fab.id = 'bugfab'; fab.textContent = 'Report a bug'; fab.onclick = () => window.reportBug(); document.body.appendChild(fab);

  // ---- commissioner screen
  const $g = s => document.querySelector(s), root = () => $g('#v-gm');
  const H = t => String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const call = async (path, body) => { const r = await fetch('/api/gm/' + path, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {})); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error || 'Request failed'); return j };
  const safe = async fn => { try { return await fn() } catch (e) { toast(e.message, 5200); return null } };
  let CM = null, TEAMS = [], SEL = 'BOS', TV = null, TR = {a: null, b: null, A: null, B: null};
  const sim = async days => { const r = await fetch('/api/season/advance', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({days})}); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error || 'Could not sim'); };
  window.GMComm = async function () {
    const rt = root(); rt.classList.remove('hide');
    const [tm, cm] = await Promise.all([call('teams'), call('comm/state', {})]); TEAMS = tm; CM = cm;
    const me = tm.find(t => t.mine); if (!TR.a) { TR.a = me.abbr; TR.b = tm.find(t => !t.mine).abbr }
    if (!tm.find(t => t.abbr === SEL)) SEL = tm[0].abbr;
    TV = await call('comm/team', {abbr: SEL}); TR.A = await call('comm/team', {abbr: TR.a}); TR.B = await call('comm/team', {abbr: TR.b});
    paint();
  };
  const lockBox = () => {
    const l = CM.lock;
    if (l) return `<div class="cm-lock"><div class="k">LEAGUE OFFICE</div><h2>LOCKOUT · DAY ${l.elapsed}</h2><div class="muted">${H(l.reason)}<br>Frozen at day ${l.day} of ${CM.days}. No games, no trades, no signings. Injured players heal while nobody plays.</div>
      <div class="ctl" style="margin:12px 0;flex-wrap:wrap"><span class="muted sm">Simulate time:</span><button data-ld="7">+1 week</button><button data-ld="14">+2 weeks</button><button data-ld="30">+1 month</button><button data-ld="90">+3 months</button></div>
      <div class="ctl" style="flex-wrap:wrap"><button class="pri" id="cmEndC">End lockout: resume the season where it stopped</button><button class="dng" id="cmEndP">End lockout: skip to the play-in / playoffs</button></div>
      <p class="muted sm" style="margin-top:8px">Resuming plays the remaining ${CM.days - CM.day} schedule days; calendar dates shift forward by ${l.elapsed} days. Skipping cancels the rest of the regular season and seeds the play-in from the standings as they stand.</p></div>`;
    return `<div class="card"><div class="cm-hero"><div><h3 style="margin:0">Lockout</h3><div class="muted sm" style="max-width:560px">Shut the league down. All games stop, you can simulate months of nothing, then bring the season back from where it stopped or jump straight to the play-in.</div></div>
      <div class="ctl"><input id="cmWhy" placeholder="Reason (optional)" style="width:230px"><button class="dng" id="cmLock" ${CM.can_lock ? '' : 'disabled'}>Call a lockout</button></div></div>${CM.can_lock ? '' : '<div class="muted sm" style="margin-top:6px">Available during the regular season.</div>'}</div>`;
  };
  const slider = (k, v, r, lab) => `<div class="cm-sl"><span>${lab}</span><input type="range" data-id="${k}" min="${r[0]}" max="${r[1]}" step="${(r[1] - r[0]) / 100}" value="${v}"><b>${(+v).toFixed(2)}</b></div>`;
  const LAB = {pace: 'Pace', three: '3PT rate', pnr: 'Pick & roll', iso: 'Isolation', post: 'Post-ups', dho: 'Hand-offs', trans: 'Transition', zone: 'Zone', help: 'Help D', dreb: 'Def. glass', oreb: 'Off. glass'};
  function paint() {
    const T = TV, locked = !!CM.lock, tOpts = (sel) => TEAMS.map(t => `<option value="${t.abbr}" ${t.abbr === sel ? 'selected' : ''}>${H(t.name)}</option>`).join('');
    const pr = (p, tid) => `<tr><td><b>${H(p.name)}</b> <span class="muted sm">${p.pos} ${p.ovr}</span>${p.susp ? ` <span class="chip r">SUSP ${p.susp}</span>` : ''}${p.cblock ? ' <span class="chip o">BLOCK</span>' : ''}</td>
      <td class="acts"><button data-bl="${H(p.id)}" data-on="${p.cblock ? 0 : 1}">${p.cblock ? 'Off block' : 'Block'}</button><button data-su="${H(p.id)}">Suspend</button><button data-ij="${H(p.id)}">Injure…</button></td></tr>`;
    root().innerHTML = `<div class="gm-wrap wide"><div class="gm-title"><div class="k">TOOLS</div><h1>Commissioner</h1><p class="muted">The league office. Lock the league out, hand out suspensions, shop any player, rewrite any team's game plan, or switch to spectator and watch the league unfold. Everything is saved with this career.</p></div>
    ${lockBox()}
    <div class="cm-grid" style="margin-top:14px">
     <div class="card"><h3>Sandbox</h3>
      <div class="cm-sw"><label><input type="checkbox" id="cmSpec" ${CM.spectate ? 'checked' : ''}> <b>Spectator mode</b></label></div><div class="muted sm">Your team is run by the AI: its roster is kept filled and rotation rebuilt weekly, it can be traded like any other team, and the owner cannot fire you.</div>
      <div class="cm-sw"><label><input type="checkbox" id="cmInc" ${CM.incidents ? 'checked' : ''}> <b>Random league incidents</b></label></div><div class="muted sm">Now and then a player is suspended for a fight, a flagrant or a drug-policy violation.</div>
      <div class="ctl" style="margin-top:12px;flex-wrap:wrap"><span class="muted sm">Watch it unfold:</span><button data-sim="7" ${locked ? 'disabled' : ''}>+1 week</button><button data-sim="30" ${locked ? 'disabled' : ''}>+1 month</button><button data-sim="end" ${locked ? 'disabled' : ''}>To end of season</button></div>
      <div class="ctl" style="margin-top:10px"><input id="cmAn" placeholder="Announcement for the news feed" style="flex:1"><button id="cmAnB">Post</button></div></div>
     <div class="card"><h3>Suspensions</h3>${CM.suspensions.length ? `<table class="rt"><tr><th>Player</th><th>Team</th><th>Games</th><th>Reason</th><th></th></tr>${CM.suspensions.map(s => `<tr><td><b>${H(s.name)}</b></td><td>${s.team}</td><td>${s.n}</td><td class="muted sm">${H(s.why)}</td><td><button data-un="${H(s.id)}">Reinstate</button></td></tr>`).join('')}</table>` : '<div class="muted sm">Nobody is suspended. Pick a team below and suspend a player. Games only count down when his team plays.</div>'}
      <h3 style="margin-top:14px">Injured players</h3>${CM.hurt.length ? `<div class="cm-log">${CM.hurt.map(h => `<div>${H(h.name)} <span class="muted sm">${h.team} · ${h.n} games</span> <a data-heal="${H(h.id)}" style="cursor:pointer" class="muted">heal</a></div>`).join('')}</div>` : '<div class="muted sm">Nobody is hurt.</div>'}
      <h3 style="margin-top:14px">Trading block (all teams)</h3>${CM.blocks.length ? CM.blocks.map(b => `<span class="chip o" style="margin:2px">${H(b.name)} · ${b.team} <a data-ub="${H(b.id)}" style="cursor:pointer">✕</a></span>`).join('') : '<div class="muted sm">Empty. Blocked players are shopped by the AI first, sit out until the deadline and are cleared when it passes.</div>'}</div>
     <div class="card" style="grid-column:1/-1"><div class="row-t" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap"><h3 style="margin:0">Team office</h3><select id="cmTeam">${tOpts(SEL)}</select></div>
      <div class="cm-grid" style="margin-top:10px"><div><div class="k">GAME PLAN</div>${Object.keys(T.ranges).map(k => slider(k, T.identity[k], T.ranges[k], LAB[k] || k)).join('')}
        <div class="cm-sl"><span>Defense</span><select id="cmSch">${T.schemes.map(s => `<option ${T.identity.scheme === s ? 'selected' : ''}>${s}</option>`).join('')}</select><span></span></div>
        <div class="cm-sl"><span>Rotation depth</span><input type="range" data-cfg="depth" min="7" max="12" step="1" value="${T.coach_cfg.depth}"><b>${T.coach_cfg.depth}</b></div>
        <div class="cm-sl"><span>Starter cap (min)</span><input type="range" data-cfg="starter_cap" min="28" max="42" step="1" value="${T.coach_cfg.starter_cap}"><b>${T.coach_cfg.starter_cap}</b></div>
        <div class="cm-sw"><label><input type="checkbox" data-cfgb="hack" ${T.coach_cfg.hack ? 'checked' : ''}> Hack-a-Shaq</label><label><input type="checkbox" data-cfgb="clutch_pull" ${T.coach_cfg.clutch_pull ? 'checked' : ''}> Pull starters in blowouts</label></div>
        <div class="ctl"><button class="pri" id="cmSave">Save game plan</button><button id="cmAuto">Rebuild rotation (auto)</button></div></div>
       <div><div class="k">ROSTER</div><div class="cm-pl"><table class="rt"><tr><th>Player</th><th></th></tr>${T.players.map(p => pr(p)).join('')}</table></div></div></div></div>
     <div class="card" style="grid-column:1/-1"><h3>Order a trade</h3><div class="muted sm">No cap or value checks. The commissioner can make anything happen; rosters are patched by the AI afterwards.${CM.lock ? '' : ''}</div>
      <div class="cm-tm" style="margin-top:10px"><div><select id="trA" style="width:100%">${tOpts(TR.a)}</select><select id="trAp" multiple>${TR.A.players.map(p => `<option value="${H(p.id)}">${H(p.name)} (${p.ovr})</option>`).join('')}</select></div>
       <div><select id="trB" style="width:100%">${tOpts(TR.b)}</select><select id="trBp" multiple>${TR.B.players.map(p => `<option value="${H(p.id)}">${H(p.name)} (${p.ovr})</option>`).join('')}</select></div></div>
      <div class="ctl" style="margin-top:10px"><button class="pri" id="trGo">Execute trade</button><span class="muted sm">Hold Ctrl or Cmd to pick several players.</span></div></div>
     <div class="card"><h3>League office log</h3><div class="cm-log">${CM.log.length ? CM.log.map(l => `<div>${H(l.msg)}</div>`).join('') : '<div class="muted sm">Nothing yet.</div>'}</div></div>
     <div class="card"><h3>Something broke?</h3><p class="muted sm">Bundles your save, the latest errors and a short description into one .zip, so the problem can be reproduced quickly.</p><div class="ctl"><button class="pri" id="cmBug">Report a bug</button></div></div>
    </div></div>`;
    wire();
  }

  function injuryModal(pid) {
    const P = TV.players.find(p => p.id === pid) || {name: 'Player'}, C = CM.injuries, m = document.createElement('div');
    m.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:300;display:flex;align-items:center;justify-content:center;padding:16px';
    const grp = (l, a) => `<optgroup label="${l}">${a.map(x => `<option>${H(x)}</option>`).join('')}</optgroup>`;
    m.innerHTML = `<div class="card" style="max-width:520px;width:100%"><div class="k">INJURY</div><h3 style="margin:2px 0 10px">${H(P.name)}</h3>
      <label class="fl">Injury</label><select id="ijT" style="width:100%">${grp('Minor', C.minor)}${grp('Moderate', C.moderate)}${grp('Serious', C.serious)}<option value="__c">Custom…</option></select>
      <input id="ijC" placeholder="Name your own injury" style="width:100%;margin-top:6px;display:none">
      <label class="fl" style="margin-top:10px">Out for (games)</label><div class="ctl" style="flex-wrap:wrap">${C.presets.map(p => `<button data-pg="${p[1]}">${p[0]}</button>`).join('')}</div>
      <input id="ijG" type="number" min="0" max="400" value="10" style="width:120px;margin-top:8px"> <span class="muted sm">0 heals him. Regular season is 82 games.</span>
      <label class="fl" style="margin-top:10px">Severity</label><select id="ijS"><option value="">Automatic</option><option>minor</option><option>moderate</option><option>serious</option></select>
      <div class="ctl" style="margin-top:14px"><button class="pri" id="ijOk">Apply injury</button><button id="ijX">Cancel</button></div></div>`;
    document.body.appendChild(m); const q2 = s => m.querySelector(s);
    q2('#ijT').onchange = e => { q2('#ijC').style.display = e.target.value === '__c' ? '' : 'none' };
    m.querySelectorAll('[data-pg]').forEach(b => b.onclick = () => { q2('#ijG').value = b.dataset.pg });
    q2('#ijX').onclick = () => m.remove();
    q2('#ijOk').onclick = () => { const t = q2('#ijT').value === '__c' ? q2('#ijC').value : q2('#ijT').value; m.remove(); act('comm/injure', {pid, games: +q2('#ijG').value, injury: t, severity: q2('#ijS').value}, 'Injury applied') };
  }
  const q = s => root().querySelector(s), qa = s => [...root().querySelectorAll(s)];
  const act = (path, body, msg) => safe(async () => { await call(path, body); if (msg) toast(msg); await window.GMComm(); });
  function wire() {
    if (q('#cmLock')) q('#cmLock').onclick = () => confirm('Lock out the league? All games stop until you end it.') && act('comm/lock/start', {reason: q('#cmWhy').value}, 'The league is locked out');
    qa('[data-ld]').forEach(b => b.onclick = () => act('comm/lock/advance', {days: +b.dataset.ld}, 'Time passes…'));
    if (q('#cmEndC')) q('#cmEndC').onclick = () => act('comm/lock/end', {mode: 'continue'}, 'The season resumes');
    if (q('#cmEndP')) q('#cmEndP').onclick = () => confirm('Cancel the rest of the regular season and go to the play-in?') && act('comm/lock/end', {mode: 'playoffs'}, 'On to the postseason');
    q('#cmSpec').onchange = e => act('comm/toggle', {key: 'spectate', on: e.target.checked});
    q('#cmInc').onchange = e => act('comm/toggle', {key: 'incidents', on: e.target.checked});
    qa('[data-sim]').forEach(b => b.onclick = () => safe(async () => { b.disabled = true; toast('Simulating…'); await sim(b.dataset.sim === 'end' ? 'end' : +b.dataset.sim); await window.GMComm(); }));
    q('#cmAnB').onclick = () => q('#cmAn').value && act('comm/announce', {text: q('#cmAn').value}, 'Posted');
    q('#cmTeam').onchange = e => { SEL = e.target.value; window.GMComm() };
    qa('[data-un]').forEach(b => b.onclick = () => act('comm/unsuspend', {pid: b.dataset.un}));
    qa('[data-ub]').forEach(b => b.onclick = () => act('comm/block', {pid: b.dataset.ub, on: false}));
    qa('[data-bl]').forEach(b => b.onclick = () => act('comm/block', {pid: b.dataset.bl, on: b.dataset.on === '1'}));
    qa('[data-su]').forEach(b => b.onclick = () => { const n = prompt('Suspend for how many games?', '5'); if (n) { const w = prompt('Reason', 'Conduct detrimental to the league') || ''; act('comm/suspend', {pid: b.dataset.su, games: +n, why: w}, 'Suspended') } });
    qa('[data-ij]').forEach(b => b.onclick = () => injuryModal(b.dataset.ij));
    qa('[data-heal]').forEach(b => b.onclick = () => act('comm/injure', {pid: b.dataset.heal, games: 0}, 'Healed'));
    qa('input[data-id]').forEach(i => i.oninput = () => { i.nextElementSibling.textContent = (+i.value).toFixed(2) });
    qa('input[data-cfg]').forEach(i => i.oninput = () => { i.nextElementSibling.textContent = i.value });
    q('#cmSave').onclick = () => { const identity = {scheme: q('#cmSch').value}; qa('input[data-id]').forEach(i => identity[i.dataset.id] = +i.value); const coach_cfg = {}; qa('input[data-cfg]').forEach(i => coach_cfg[i.dataset.cfg] = +i.value); qa('input[data-cfgb]').forEach(i => coach_cfg[i.dataset.cfgb] = i.checked); act('comm/team/set', {abbr: SEL, identity, coach_cfg}, 'Game plan saved') };
    q('#cmAuto').onclick = () => act('comm/team/set', {abbr: SEL, auto: true}, 'Rotation rebuilt');
    q('#trA').onchange = e => { TR.a = e.target.value; window.GMComm() }; q('#trB').onchange = e => { TR.b = e.target.value; window.GMComm() };
    q('#trGo').onclick = () => { const g = [...q('#trAp').selectedOptions].map(o => o.value), r = [...q('#trBp').selectedOptions].map(o => o.value); act('comm/trade', {a: TR.a, b: TR.b, give: g, get: r}, 'Trade executed') };
    q('#cmBug').onclick = () => window.reportBug();
  }
  window.addEventListener('gm:tools-ready', () => {});
})();
