/* Postseason as a daily schedule (Season + GM Mode): every play-in / playoff game, day by day, with box scores. */
const PST = (() => {
  let D = null, sel = null, view = 'sched', flt = 'all';
  const tm = t => (typeof TEAMS !== 'undefined' && TEAMS.find(x => x.abbr === t)) || {abbr: t, name: t, color: '#7c8aa8'};
  const col = t => tm(t).color || '#7c8aa8', nm = t => tm(t).name || t;
  const dot = t => `<span class="pdot" style="--c:${esc(col(t))}">${esc(t)}</span>`;
  const RNN = {1: 'First Round', 2: 'Conf. Semifinals', 3: 'Conf. Finals', 4: 'NBA Finals'};
  const ctx = g => g.kind === 'playin' ? `${g.conf} play-in · ${g.label}` : g.kind === 'series' ? `${g.round === 4 ? 'NBA Finals' : g.conf + ' ' + RNN[g.round]} · ${g.label}` : '';
  const mine = g => g.home === SS.my || g.away === SS.my;

  function gameCard(g) {
    const hw = g.hs > g.as_, ser = g.series, cl = ser && ser.clinch;
    const row = (t, s, w) => `<div class="pt ${w ? 'w' : ''}">${dot(t)}<span class="pn">${esc(nm(t))}</span><b class="ps">${s}</b></div>`;
    return `<div class="pg ${mine(g) ? 'mine' : ''} ${cl ? 'clinch' : ''}" data-box="${g.day}|${esc(g.home)}|${esc(g.away)}" style="--ca:${esc(col(g.away))};--ch:${esc(col(g.home))}">
      <div class="pgh"><span>${esc(ctx(g))}</span>${g.ot ? '<span class="pot">OT</span>' : '<span class="pfin">FINAL</span>'}</div>
      ${row(g.away, g.as_, !hw)}${row(g.home, g.hs, hw)}
      <div class="pgf">${ser ? `<span class="psr ${cl ? 'cl' : ''}">${esc(ser.text)}</span>` : g.kind === 'playin' ? `<span class="psr">${esc(g.winner)} advance</span>` : '<span></span>'}<span class="pbx">Box score ›</span></div></div>`;
  }
  function upCard(g) {
    return `<div class="pg up"><div class="pgh"><span>${esc(g.kind === 'playin' ? g.conf + ' play-in · ' + g.label : (g.round === 4 ? 'NBA Finals' : g.conf + ' ' + RNN[g.round]) + ' · ' + g.label)}</span><span class="ptip">NEXT</span></div>
      <div class="pt">${dot(g.away)}<span class="pn">${esc(nm(g.away))}</span></div><div class="pt">${dot(g.home)}<span class="pn">${esc(nm(g.home))}</span></div>
      <div class="pgf"><span class="psr">${esc(g.series || 'Single game')}</span><span class="pbx"><button class="pri pgo" data-go="${esc(g.home)}|${esc(g.away)}">${window.SS && window.SS.tt ? '\uD83D\uDC41 Watch live' : '\u25B6 Play live'}</button></span></div></div>`;
  }
  function pass(g) {
    if (flt === 'mine') return mine(g);
    if (flt === 'clinch') return g.series && g.series.clinch || (g.kind === 'playin');
    if (flt === 'close') return Math.abs(g.hs - g.as_) <= 5 || g.ot;
    return true;
  }
  function paint(root) {
    const days = D.days, active = D.phase === 'playin' || D.phase === 'playoffs';
    if (sel === null || (sel !== 'next' && !days.find(d => d.day === sel))) sel = days.length ? days[days.length - 1].day : 'next';
    const cur = sel === 'next' ? null : days.find(d => d.day === sel);
    const champ = SS.champion ? tm(SS.champion) : null, fm = SS.finals_mvp;
    const total = days.reduce((a, d) => a + d.games.length, 0), my = days.reduce((a, d) => a + d.games.filter(mine).length, 0);
    let h = '';
    if (champ) h += `<div class="pchamp" style="--c:${esc(champ.color)}"><div class="k">NBA CHAMPIONS</div><h2>${esc(champ.name)}</h2>${fm ? `<div class="muted">Finals MVP ${PL(fm.pid, fm.name)} · ${fm.pts}/${fm.reb}/${fm.ast}</div>` : ''}</div>`;
    h += `<div class="pobar"><div class="pst"><span class="k">${active ? (D.phase === 'playin' ? 'PLAY-IN' : 'PLAYOFFS') : 'POSTSEASON'}</span><b>${esc(SS.my)}</b> <span class="muted">${esc(SS.my_status || '')}</span></div>
      <div class="seg"><button data-v="sched" class="${view === 'sched' ? 'on' : ''}">Schedule</button><button data-v="bracket" class="${view === 'bracket' ? 'on' : ''}">Bracket</button></div></div>`;
    if (view === 'bracket') { root.innerHTML = h + '<div id="bRoot"></div>'; wire(root); BRK.render(root.querySelector('#bRoot')); return }
    h += `<div class="pdays">${days.map(d => `<div class="pd ${d.day === sel ? 'on' : ''} ${d.games.some(mine) ? 'hasme' : ''}" data-d="${d.day}"><span class="pdn">DAY ${d.day + 1}</span><b>${esc((d.date || '').replace(/,? \d{4}$/, '').replace(/^\w+ /, ''))}</b><span class="pds">${esc(d.stage)}</span><span class="pdc">${d.games.length} game${d.games.length === 1 ? '' : 's'}</span></div>`).join('')}${active ? `<div class="pd nx ${sel === 'next' ? 'on' : ''}" data-d="next"><span class="pdn">NEXT</span><b>${esc((D.next_date || '').replace(/,? \d{4}$/, '').replace(/^\w+ /, ''))}</b><span class="pds">${D.upcoming.length} scheduled</span></div>` : ''}</div>`;
    if (!days.length && !active) { root.innerHTML = h + '<div class="card muted">No postseason games yet.</div>'; wire(root); return }
    if (sel === 'next') {
      h += `<div class="phead"><div><div class="k">UP NEXT</div><h2>${esc(D.next_date || '')}</h2><div class="muted">${D.upcoming.length} game${D.upcoming.length === 1 ? '' : 's'} scheduled · play any of them live, or use the controls above to sim the day</div></div></div><div class="pgrid">${D.upcoming.map(upCard).join('') || '<div class="muted">Nothing scheduled.</div>'}</div>`;
    } else if (cur) {
      const gs = cur.games.filter(pass), cl = cur.games.filter(g => g.series && g.series.clinch), ots = cur.games.filter(g => g.ot).length;
      h += `<div class="phead"><div><div class="k">${esc(cur.stage.toUpperCase())}</div><h2>${esc(cur.date || 'Day ' + (cur.day + 1))}</h2>
        <div class="muted">${cur.games.length} game${cur.games.length === 1 ? '' : 's'}${cl.length ? ' · ' + cl.length + ' series ' + (cl.length === 1 ? 'ended' : 'ended') : ''}${ots ? ' · ' + ots + ' in overtime' : ''}</div></div>
        <div class="pflt">${[['all', 'All games'], ['mine', 'My team'], ['clinch', 'Clinchers'], ['close', 'Close games']].map(([k, l]) => `<button data-f="${k}" class="${flt === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
        ${cl.length ? `<div class="pclin">${cl.map(g => `<span>${dot(g.series.wh === 4 ? g.series.hi : g.series.lo)} <b>${esc(g.winner)}</b> win the ${esc(g.round === 4 ? 'NBA Finals' : g.conf + ' ' + RNN[g.round])} ${Math.max(g.series.wh, g.series.wl)}-${Math.min(g.series.wh, g.series.wl)}</span>`).join('')}</div>` : ''}
        <div class="pgrid">${gs.map(gameCard).join('') || '<div class="muted" style="padding:14px">No games match this filter.</div>'}</div>`;
    }
    h += `<div class="muted sm" style="margin-top:12px">${total} games played${my ? ' · ' + my + ' by ' + esc(SS.my) : ''}. Click any game for the full box score.</div>`;
    root.innerHTML = h; wire(root);
  }
  function wire(root) {
    root.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { const [h, a] = b.dataset.go.split('|'); window.LV.go(h, a) });
    root.querySelectorAll('[data-v]').forEach(b => b.onclick = () => { view = b.dataset.v; paint(root) });
    root.querySelectorAll('[data-d]').forEach(b => b.onclick = () => { sel = b.dataset.d === 'next' ? 'next' : +b.dataset.d; paint(root) });
    root.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt = b.dataset.f; paint(root) });
    root.querySelectorAll('[data-box]').forEach(x => x.onclick = () => { const [d, h, a] = x.dataset.box.split('|'); boxModal(+d, h, a, 1) });
    const on = root.querySelector('.pd.on'), pd = root.querySelector('.pdays'); if (on && pd) pd.scrollLeft = on.offsetLeft - pd.clientWidth / 2 + on.clientWidth / 2;
  }
  async function render() {
    const root = document.querySelector('#sPostBody');
    if (SS.phase === 'regular') { D = null; sel = null; root.innerHTML = '<div class="card">The postseason starts when the regular season ends. Use "Sim to end of season", then the play-in and playoff controls appear.</div>'; return }
    const prev = D ? D.days.length : -1; D = await api('/api/season/postdays');
    if (D.error) { root.innerHTML = '<div class="card">' + esc(D.error) + '</div>'; return }
    if (D.days.length !== prev) sel = null;               // new games were played: jump to the latest day
    paint(root);
  }
  return {render, reset: () => { D = null; sel = null; view = 'sched'; flt = 'all'; BRK.reset() }};
})();

/* Regular season scores: the same daily schedule UI as the postseason tab. */
const SCR = (() => {
  let D = null, sel = null, flt = 'all', team = '', cache = {};
  const tm = t => (typeof TEAMS !== 'undefined' && TEAMS.find(x => x.abbr === t)) || {abbr: t, name: t, color: '#7c8aa8'};
  const col = t => tm(t).color || '#7c8aa8', nm = t => tm(t).name || t;
  const dot = t => `<span class="pdot" style="--c:${esc(col(t))}">${esc(t)}</span>`;
  const short = s => (s || '').replace(/,? \d{4}$/, '');
  function card(g, recs, my) {
    const hw = g.hs > g.as_, m = Math.abs(g.hs - g.as_), tags = [g.ot ? 'OT' : m <= 3 ? 'THRILLER' : '', m >= 25 ? 'BLOWOUT' : ''].filter(Boolean);
    const row = (t, s, w) => `<div class="pt ${w ? 'w' : ''}">${dot(t)}<span class="pn">${esc(nm(t))} <span class="muted sm">${esc(recs[t] || '')}</span></span><b class="ps">${s}</b></div>`;
    return `<div class="pg ${g.home === my || g.away === my ? 'mine' : ''}" data-box="${g.day}|${esc(g.home)}|${esc(g.away)}" style="--ca:${esc(col(g.away))};--ch:${esc(col(g.home))}"><div class="pgh"><span>${tags.map(t => `<span class="${t === 'OT' ? 'pot' : 'ptip'}">${t}</span>`).join(' ') || 'Regular season'}</span><span class="pfin">FINAL</span></div>
      ${row(g.away, g.as_, !hw)}${row(g.home, g.hs, hw)}<div class="pgf"><span class="psr">${esc(g.home)} ${hw ? 'win' : 'lose'} by ${m}</span><span class="pbx">Box score ›</span></div></div>`;
  }
  async function render(want) {
    const root = document.querySelector('#sScores');
    D = await api('/api/season/scoredays'); if (D.error) { root.innerHTML = '<div class="muted">' + esc(D.error) + '</div>'; return }
    if (!D.days.length) { root.innerHTML = '<div class="muted" style="padding:6px">No games have been played yet. Sim a day and the scoreboard fills in.</div>'; return }
    if (want != null) sel = want; if (sel == null || !D.days.find(d => d.day === sel)) sel = D.days[D.days.length - 1].day;
    const r = cache[(window.SS && SS.seed) + ':' + sel + ':' + D.days.length] || (cache[(window.SS && SS.seed) + ':' + sel + ':' + D.days.length] = await api('/api/season/scores?po=0&day=' + sel));
    const cur = D.days.find(d => d.day === sel), idx = D.days.indexOf(cur);
    let gs = r.games.slice();
    if (team) gs = gs.filter(g => g.home === team || g.away === team);
    if (flt === 'mine') gs = gs.filter(g => g.home === D.my || g.away === D.my);
    if (flt === 'close') gs = gs.filter(g => Math.abs(g.hs - g.as_) <= 5 || g.ot);
    if (flt === 'blow') gs = gs.filter(g => Math.abs(g.hs - g.as_) >= 20);
    const teams = (typeof TEAMS !== 'undefined' ? TEAMS : []).map(t => t.abbr).sort();
    let h = `<div class="pobar"><div class="pst"><span class="k">SCORES</span><b>${esc(short(r.date))}</b> <span class="muted">${cur.asb ? 'All-Star Break' : r.games.length + ' game' + (r.games.length === 1 ? '' : 's')}</span></div>
      <div class="pflt"><button id="scP" ${idx <= 0 ? 'disabled' : ''}>◀ Prev</button><button id="scN" ${idx >= D.days.length - 1 ? 'disabled' : ''}>Next ▶</button><select id="scT"><option value="">All teams</option>${teams.map(t => `<option ${t === team ? 'selected' : ''}>${t}</option>`).join('')}</select>
      ${D.phase !== 'regular' ? '<button id="scPo" class="pri">Postseason ▸</button>' : ''}</div></div>
      <div class="pdays">${D.days.map(d => `<div class="pd ${d.day === sel ? 'on' : ''} ${d.my ? 'hasme' : ''}" data-d="${d.day}"><span class="pdn">DAY ${d.day + 1}</span><b>${esc(short(d.date).replace(/^\w+ /, ''))}</b><span class="pds">${d.asb ? 'All-Star' : esc(d.date.split(',')[0].split(' ')[0])}</span><span class="pdc">${d.asb ? 'break' : d.n + ' game' + (d.n === 1 ? '' : 's')}</span></div>`).join('')}</div>
      <div class="phead"><div><div class="k">${cur.asb ? 'ALL-STAR BREAK' : 'DAILY SCOREBOARD'}</div><h2>${esc(r.date)}</h2></div><div class="pflt">${[['all', 'All games'], ['mine', 'My team'], ['close', 'Close games'], ['blow', 'Blowouts']].map(([k, l]) => `<button data-f="${k}" class="${flt === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
      <div class="pgrid">${gs.map(g => card(g, r.recs || {}, D.my)).join('') || `<div class="muted" style="padding:14px">${cur.asb ? 'The league is at the All-Star break. Open the All-Star tab for the weekend.' : 'No games match this filter.'}</div>`}</div>
      <div class="muted sm" style="margin-top:12px">Records shown are after that day's games. Click any game for its full box score.</div>`;
    root.innerHTML = h;
    root.querySelectorAll('[data-d]').forEach(b => b.onclick = () => render(+b.dataset.d));
    root.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt = b.dataset.f; render() });
    root.querySelectorAll('[data-box]').forEach(x => x.onclick = () => { const [d, h2, a2] = x.dataset.box.split('|'); boxModal(+d, h2, a2, 0) });
    const p = root.querySelector('#scP'), n = root.querySelector('#scN'); if (p) p.onclick = () => render(D.days[idx - 1].day); if (n) n.onclick = () => render(D.days[idx + 1].day);
    root.querySelector('#scT').onchange = e => { team = e.target.value; render() };
    const po = root.querySelector('#scPo'); if (po) po.onclick = () => document.querySelector('#sTabs button[data-t="post"]').click();
    const on = root.querySelector('.pd.on'), pd = root.querySelector('.pdays'); if (on && pd) pd.scrollLeft = on.offsetLeft - pd.clientWidth / 2 + on.clientWidth / 2;
  }
  return {render, reset: () => { D = null; sel = null; flt = 'all'; team = ''; cache = {} }};
})();
