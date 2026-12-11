/* Postseason: one recap per ROUND (replaces the weekly recap once the play-in starts). */
const RRC = (() => {
  const CACHE = {}; let cur = null, meta = {rounds: [], seed: null};
  const E = s => esc(s == null ? '' : s);
  const key = () => (typeof MODE !== 'undefined' ? MODE : 'play') + '.' + meta.seed;
  const seenKey = () => 'gmlab.rrseen.' + key();
  const seen = () => { try { return +localStorage.getItem(seenKey()) || 0 } catch (e) { return 0 } };
  const markSeen = n => { try { if (n > seen()) localStorage.setItem(seenKey(), n) } catch (e) {} };
  const col = (R, t) => ((R.tmeta || {})[t] || {}).color || '#19d3ff';
  const nm = (R, t) => ((R.tmeta || {})[t] || {}).name || t;
  const dot = (R, t) => `<span class="pdot" style="--c:${E(col(R, t))}">${E(t)}</span>`;
  const done = () => meta.rounds.filter(x => x.status === 'done').length;

  function setMeta(SS) {
    if (!SS || !SS.active) return false;
    if (meta.seed !== SS.seed) { for (const k in CACHE) delete CACHE[k]; cur = null }
    meta = {rounds: SS.po_rounds || [], seed: SS.seed};
    const post = SS.phase !== 'regular' && meta.rounds.some(x => x.games);
    const tab = document.querySelector('#sTabs button[data-t="recap"]'); if (tab) tab.textContent = post ? 'Round recaps' : 'Weekly recap';
    const b = document.getElementById('sRecap'); if (!b || !post) return post;
    const d = done(), fresh = d > seen(); b.classList.remove('hide'); b.classList.toggle('seen', !fresh && !(meta.rounds.some(x => x.status === 'live')));
    const live = meta.rounds.find(x => x.status === 'live');
    b.textContent = (fresh ? (meta.rounds.filter(x => x.status === 'done').slice(-1)[0] || {}).name + ' recap ready' : live ? live.name + ' recap' : 'Round recaps') + ' ▸';
    return post;
  }
  const isPost = () => meta.rounds.some(x => x.games);

  async function fetchRound(r) {
    const k = key() + '.' + r + '.' + meta.rounds.map(x => x.status + x.games).join(',');
    if (CACHE[k]) return CACHE[k];
    const R = await api('/api/season/rrecap' + (r != null && r >= 0 ? '?round=' + r : '')); if (!R.error) CACHE[k] = R; return R;
  }
  const bar = R => `<div class="rc-weeks">${R.rounds.map(x => `<div class="wk${x.r === R.round ? ' on' : ''}${x.status === 'upcoming' ? ' fut' : ''}" data-r="${x.r}" style="min-width:150px"><b>${E(x.r === 0 ? 'PLAY-IN' : x.r === 4 ? 'FINALS' : x.r === 1 ? 'ROUND 1' : x.r === 2 ? 'SEMIS' : 'CONF FINALS')}</b><span>${x.status === 'done' ? 'COMPLETE' : x.status === 'live' ? 'IN PROGRESS' : 'UPCOMING'}</span></div>`).join('')}</div>`;

  function hero(R) {
    const b = R.best, c = b ? col(R, b.team) : '#19d3ff';
    let top = '';
    if (R.champion) top = `<div class="pchamp" style="--c:${E(col(R, R.champion))};margin-bottom:12px"><div class="k">NBA CHAMPIONS</div><h2>${E(nm(R, R.champion))}</h2>${R.finals_mvp ? `<div class="muted">Finals MVP ${PL(R.finals_mvp.pid, R.finals_mvp.name)} · ${R.finals_mvp.pts}/${R.finals_mvp.reb}/${R.finals_mvp.ast}</div>` : ''}</div>`;
    if (!b) return top + `<div class="rc-hero"><div><div class="wkno">${E(R.name.toUpperCase())}</div><h1>No games yet</h1></div></div>`;
    const first = b.name.split(' ')[0], last = b.name.split(' ').slice(1).join(' '), circ = 2 * Math.PI * 78, frac = Math.max(.05, Math.min(1, b.gmsc / 60));
    return top + `<div class="rc-hero" style="--c:${E(c)}"><div><div class="wkno">${E(R.name.toUpperCase())} RECAP</div><div class="dates">${E(R.date_from)} – ${E(R.date_to)} · ${R.stats.games} games${R.status === 'live' ? ' · in progress' : ''}</div>
      <div class="k" style="margin-bottom:8px">PERFORMANCE OF THE ${R.round === 0 ? 'PLAY-IN' : 'ROUND'}</div><h1>${E(first)} <em>${E(last)}</em></h1><div class="sub">${E(R.headline.replace(b.name, '').trim())} ${E(R.subhead)}</div>
      <div class="foot"><span class="chip">${E(b.team)} ${E(b.score)} ${b.home ? 'vs' : '@'} ${E(b.opp)}</span><span class="chip ${b.won ? 'w' : 'l'}">${b.won ? 'WIN' : 'LOSS'}</span>${b.series ? `<span class="chip">${E(b.series)}</span>` : ''}
      <button class="pri" data-box="${b.day}|${b.home ? b.team : b.opp}|${b.home ? b.opp : b.team}">Box score ▸</button><button data-pl="${E(b.pid)}">Player profile</button></div></div>
      <div class="rc-line"><div class="rc-ring"><svg viewBox="0 0 176 176"><circle class="bg" cx="88" cy="88" r="78" fill="none" stroke-width="10"/><circle class="fg" cx="88" cy="88" r="78" fill="none" stroke-width="10" stroke-dasharray="${circ}" stroke-dashoffset="${circ}" data-off="${circ * (1 - frac)}"/></svg><div class="n"><b>${b.pts}</b><span>POINTS</span></div></div>
      <div class="rc-stats"><div><b>${b.reb}</b><span>REB</span></div><div><b>${b.ast}</b><span>AST</span></div><div><b>${b.stl}</b><span>STL</span></div><div><b>${b.blk}</b><span>BLK</span></div><div><b>${E(b.fg)}</b><span>FG</span></div><div><b>${E(b.tp)}</b><span>3PT</span></div><div class="gs">GAME SCORE ${b.gmsc} · ${b.min} MIN</div></div></div></div>`;
  }
  function tiles(R) {
    const s = R.stats, T = [['Games', s.games, '#19d3ff'], ['Points / team', s.ppg, '#19d3ff'], ['Series done', R.round ? s.done + '/' + s.series : '–', '#ffcb47'], ['Sweeps', s.sweeps, '#ffcb47'], ['Upsets', s.upsets, '#ff4d6d'], ['Game 7s', s.game7, '#ff4d6d'], ['Overtimes', s.ot, '#2ee59d'], ['40-pt games', s.d40, '#2ee59d']];
    return `<div class="rc-tiles">${T.map(([l, v, c]) => `<div class="t" style="--tc:${c}"><b>${v}</b><span>${l}</span></div>`).join('')}</div>`;
  }
  function seriesCard(R, s) {
    const row = (t, seed, w, win) => `<div class="rr-t ${win ? 'w' : ''}">${dot(R, t)}<span class="sd">${seed ? '#' + seed : ''}</span><span class="pn">${E(nm(R, t))}</span><b class="rr-w">${w}</b></div>`;
    const tags = [s.sweep ? '<span class="chip g">SWEEP</span>' : '', s.upset ? '<span class="chip r">UPSET</span>' : '', s.game7 ? '<span class="chip o">GAME 7</span>' : '', s.mine ? '<span class="chip">YOUR TEAM</span>' : ''].join('');
    const lead = s.done ? `${s.winner} win ${Math.max(s.wh, s.wl)}-${Math.min(s.wh, s.wl)}` : s.wh === s.wl ? `Series tied ${s.wh}-${s.wl}` : `${s.wh > s.wl ? s.hi : s.lo} lead ${Math.max(s.wh, s.wl)}-${Math.min(s.wh, s.wl)}`;
    return `<div class="rr-s ${s.mine ? 'mine' : ''}" style="--ca:${E(col(R, s.hi))};--ch:${E(col(R, s.lo))}"><div class="rr-h"><span>${R.round === 4 ? E(R.name) : E(s.conf) + ' · ' + E(R.name)}</span><span>${tags}</span></div>
      ${row(s.hi, s.hi_seed, s.wh, s.done && s.winner === s.hi)}${row(s.lo, s.lo_seed, s.wl, s.done && s.winner === s.lo)}
      <div class="rr-l">${E(lead)}</div><div class="rr-g">${s.games.map(g => `<span class="rr-gc ${g.winner === s.hi ? 'a' : 'b'}" data-box="${g.day}|${E(g.home)}|${E(g.away)}" title="Box score">G${g.n} ${E(g.winner)} ${Math.max(g.hs, g.as_)}-${Math.min(g.hs, g.as_)}${g.ot ? ' OT' : ''}</span>`).join('')}</div>
      ${s.mvp ? `<div class="rr-m">Series star: ${PL(s.mvp.pid, s.mvp.name)} <span class="muted">${E(s.mvp.team)} · ${s.mvp.pts}/${s.mvp.reb}/${s.mvp.ast}</span></div>` : ''}</div>`;
  }
  function pinCard(R, g) {
    const hw = g.hs > g.as_;
    return `<div class="pg" data-box="${g.day}|${E(g.home)}|${E(g.away)}" style="--ca:${E(col(R, g.away))};--ch:${E(col(R, g.home))}"><div class="pgh"><span>${E(g.conf)} · ${E(g.label)}</span><span class="pfin">FINAL</span></div>
      <div class="pt ${hw ? '' : 'w'}">${dot(R, g.away)}<span class="pn">${E(nm(R, g.away))}</span><b class="ps">${g.as_}</b></div><div class="pt ${hw ? 'w' : ''}">${dot(R, g.home)}<span class="pn">${E(nm(R, g.home))}</span><b class="ps">${g.hs}</b></div><div class="pgf"><span class="psr">${E(g.winner)} advance${g.label.includes('9 vs 10') ? 's' : ''}</span><span class="pbx">Box score ›</span></div></div>`;
  }
  function body(R) {
    let h = hero(R) + tiles(R);
    if (R.mine && R.mine.series) h += `<div class="rc-sec"><h3>Your team<small>${E(R.mine.team)}</small></h3><div class="pgrid">${seriesCard(R, R.mine.series)}</div></div>`;
    if (R.round === 0) h += `<div class="rc-sec"><h3>Play-in games<small>click any game for the box score</small></h3><div class="pgrid">${R.playin.map(g => pinCard(R, g)).join('')}</div></div>`;
    else h += `<div class="rc-sec"><h3>${E(R.name)} series<small>${R.stats.done} of ${R.stats.series} complete</small></h3><div class="pgrid">${R.series.map(s => seriesCard(R, s)).join('')}</div></div>`;
    if (R.leaders.length) h += `<div class="rc-sec"><h3>Players of the round<small>best per-game impact, 2+ games</small></h3><table><tr><th>Player</th><th>GP</th><th>PTS</th><th>REB</th><th>AST</th><th>Impact</th></tr>${R.leaders.map(p => `<tr><td>${PL(p.pid, p.name)} <span class="muted sm">${E(p.pos)} · ${E(p.team)}</span></td><td>${p.gp}</td><td><b>${p.pts}</b></td><td>${p.reb}</td><td>${p.ast}</td><td>${p.gmsc}</td></tr>`).join('')}</table></div>`;
    if (R.perfs.length) h += `<div class="rc-sec"><h3>Best performances<small>by game score</small></h3><table><tr><th>Player</th><th>Game</th><th>Line</th><th>FG</th><th>3PT</th><th></th></tr>${R.perfs.slice(0, 8).map(p => `<tr><td>${PL(p.pid, p.name)} <span class="muted sm">${E(p.team)}</span></td><td class="muted sm">${E(p.won ? 'W' : 'L')} ${E(p.score)} ${p.home ? 'vs' : '@'} ${E(p.opp)} · ${E(p.label)}</td><td><b>${p.pts}</b>/${p.reb}/${p.ast}</td><td>${E(p.fg)}</td><td>${E(p.tp)}</td><td><button class="sm" data-box="${p.day}|${p.home ? p.team : p.opp}|${p.home ? p.opp : p.team}">Box ▸</button></td></tr>`).join('')}</table></div>`;
    if (R.injuries.length) h += `<div class="rc-sec hot"><h3>Injury report<small>${R.injuries.length} this round</small></h3>${R.injuries.slice(0, 10).map(i => `<div class="rc-inj"><span class="sev ${E(i.severity)}">${E(i.severity)}</span><div><div class="nm">${dot(R, i.team)} ${PL(i.pid, i.name)} <span class="muted sm">${E(i.pos)}</span></div><div class="muted sm">${E(i.injury)} · out ${i.games} game${i.games === 1 ? '' : 's'}${i.out_now ? ' · still out' : ''}</div></div></div>`).join('')}</div>`;
    return h;
  }
  async function open(r) {
    const root = document.querySelector('#sRecapBody'); root.innerHTML = '<div class="muted" style="padding:20px">Loading the round recap…</div>';
    const R = await fetchRound(r == null ? -1 : r);
    if (R.error) { root.innerHTML = `<div class="card">${E(R.error)}</div>`; return }
    cur = R.round; if (R.status === 'done') markSeen(done());
    root.innerHTML = `<div class="rcp">${bar(R)}<div id="rrB">${body(R)}</div></div>`;
    root.querySelectorAll('[data-r]').forEach(b => b.onclick = () => { if (!b.classList.contains('fut')) open(+b.dataset.r) });
    root.querySelectorAll('[data-box]').forEach(x => x.onclick = ev => { ev.stopPropagation(); const [d, h, a] = x.dataset.box.split('|'); boxModal(+d, h, a, 1) });
    setTimeout(() => root.querySelectorAll('.rc-ring .fg').forEach(c => { c.style.transition = 'stroke-dashoffset 1s ease'; c.setAttribute('stroke-dashoffset', c.dataset.off) }), 60);
    root.querySelectorAll('[data-pl]').forEach(x => x.onclick = () => openProfile(x.dataset.pl));
    setMeta(Object.assign({}, window.SS || {}, {po_rounds: meta.rounds, seed: meta.seed, active: true}));
  }
  return {setMeta, open, isPost};
})();
