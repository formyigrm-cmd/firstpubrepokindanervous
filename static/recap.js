/* Weekly recap: clickable screen in Season and GM Mode (never an auto pop-up). */
const RCP = (() => {
  const CACHE = {}; let cur = null, filt = 'all', q = '', showAllInj = false, meta = {weeks_done: 0, weeks_total: 0, seed: null};
  const E = s => esc(s == null ? '' : s);
  const key = () => (typeof MODE !== 'undefined' ? MODE : 'play') + '.' + meta.seed;
  const seenKey = () => 'gmlab.rcseen.' + key();
  const seen = () => { try { return +localStorage.getItem(seenKey()) || 0 } catch (e) { return 0 } };
  const markSeen = w => { try { if (w > seen()) localStorage.setItem(seenKey(), w) } catch (e) {} };
  const col = (R, t) => ((R.tmeta || {})[t] || {}).color || '#19d3ff';
  const nm = (R, t) => ((R.tmeta || {})[t] || {}).name || t;
  const dot = (R, t) => `<i class="dotc" style="background:${E(col(R, t))}"></i>`;
  const sh = d => d.replace(/, \d{4}$/, '');
  const f1 = v => (+v).toFixed(1);

  function setMeta(SS) {
    if (!SS || !SS.active) return;
    if (typeof RRC !== 'undefined' && RRC.setMeta(SS)) return;      // postseason: round recaps take over
    if (meta.seed !== SS.seed) { for (const k in CACHE) delete CACHE[k]; cur = null }
    meta = {weeks_done: SS.weeks_done || 0, weeks_total: SS.weeks_total || 0, seed: SS.seed};
    const b = document.getElementById('sRecap'); if (!b) return;
    b.classList.toggle('hide', !meta.weeks_done);
    if (meta.weeks_done) {
      const fresh = meta.weeks_done > seen(); b.classList.toggle('seen', !fresh);
      b.textContent = (fresh ? 'Week ' + meta.weeks_done + ' recap ready' : 'Weekly recaps') + ' ▸';
    }
  }

  async function fetchWeek(w) {
    const k = key() + '.' + w; if (CACHE[k]) return CACHE[k];
    const r = await api('/api/season/recap' + (w ? '?week=' + w : '')); if (!r.error) CACHE[k] = r; return r;
  }

  function weeksBar(R) {
    let h = `<button class="nv" id="rcPrev" ${R.week <= 1 ? 'disabled' : ''}>◀</button>`;
    for (let w = 1; w <= R.weeks_total; w++) {
      const done = w <= R.weeks_done; h += `<div class="wk${w === R.week ? ' on' : ''}${done && w > seen() && w !== R.week ? ' new' : ''}${done ? '' : ' fut'}" data-w="${w}"><b>W${w}</b><span>${done ? '' : 'UPCOMING'}${done ? 'DAY ' + ((w - 1) * 7 + 1) : ''}</span></div>`;
    }
    return `<div class="rc-weeks">${h}<button class="nv" id="rcNext" ${R.week >= R.weeks_done ? 'disabled' : ''}>▶</button></div>`;
  }

  function hero(R) {
    const b = R.best, c = b ? col(R, b.team) : '#19d3ff';
    if (!b) return `<div class="rc-hero" style="--c:${c}"><div><div class="wkno">WEEK ${R.week}</div><h1>A quiet week</h1><div class="sub">No games were played.</div></div></div>`;
    const first = b.name.split(' ')[0], last = b.name.split(' ').slice(1).join(' ');
    const circ = 2 * Math.PI * 78, frac = Math.max(.05, Math.min(1, b.gmsc / 60));
    const won = b.won ? 'w' : 'l';
    return `<div class="rc-hero" style="--c:${E(c)}"><div>
      <div class="wkno">WEEK ${R.week} RECAP</div><div class="dates">${E(sh(R.date_from))} – ${E(sh(R.date_to))} · ${R.stats.games} games</div>
      <div class="k" style="margin-bottom:8px">PERFORMANCE OF THE WEEK</div>
      <h1>${E(first)} <em>${E(last)}</em></h1>
      <div class="sub">${E(R.headline.replace(b.name, '').trim())} ${E(R.subhead)}</div>
      <div class="foot"><span class="chip">${dot(R, b.team)}${E(b.team)} ${E(b.score)} ${b.home ? 'vs' : '@'} ${E(b.opp)}</span><span class="chip ${won}">${b.won ? 'WIN' : 'LOSS'}</span><span class="chip">${E(sh(b.date))}</span>
      <button class="pri" data-box="${b.day}|${b.home ? b.team : b.opp}|${b.home ? b.opp : b.team}">Box score ▸</button><button data-pl="${E(b.pid)}">Player profile</button></div></div>
      <div class="rc-line"><div class="rc-ring"><svg viewBox="0 0 176 176"><circle class="bg" cx="88" cy="88" r="78" fill="none" stroke-width="10"/><circle class="fg" cx="88" cy="88" r="78" fill="none" stroke-width="10" stroke-dasharray="${circ}" stroke-dashoffset="${circ}" data-off="${circ * (1 - frac)}"/></svg><div class="n"><b data-count="${b.pts}">0</b><span>POINTS</span></div></div>
      <div class="rc-stats"><div><b>${b.reb}</b><span>REB</span></div><div><b>${b.ast}</b><span>AST</span></div><div><b>${b.stl}</b><span>STL</span></div><div><b>${b.blk}</b><span>BLK</span></div><div><b>${b.tov}</b><span>TO</span></div><div><b>${b.pm > 0 ? '+' : ''}${b.pm}</b><span>+/-</span></div>
      <div><b>${E(b.fg)}</b><span>FG</span></div><div><b>${E(b.tp)}</b><span>3PT</span></div><div><b>${E(b.ft)}</b><span>FT</span></div><div class="gs">GAME SCORE ${b.gmsc} · ${b.min} MIN</div></div></div></div>`;
  }

  function tiles(R) {
    const s = R.stats, T = [['Games', s.games, '#19d3ff'], ['Points / team', s.ppg, '#19d3ff'], ['40-pt games', s.d40, '#ffcb47'], ['Triple-doubles', s.td, '#ffcb47'], ['Close finishes', s.close, '#2ee59d'], ['Overtimes', s.ot, '#2ee59d'], ['Upsets', s.upsets, '#ff6b2c'], ['Blowouts', s.blowouts, '#ff5470'], ['Injuries', s.inj, '#ff5470'], ['Trades', s.trades, '#19d3ff']];
    return `<div class="rc-tiles">${T.map(([l, v, c]) => `<div class="t" style="--tc:${c}"><b ${typeof v === 'number' && Number.isInteger(v) ? `data-count="${v}"` : ''}>${v}</b><span>${l}</span></div>`).join('')}</div>`;
  }

  function perfs(R) {
    const mx = Math.max(1, ...R.top.map(p => p.gmsc));
    return `<div class="rc-sec gold"><h3>Best performances<small>by game score</small></h3>${R.top.map((p, i) => `<div class="rc-perf" style="--tc:${E(col(R, p.team))}"><div class="rk">${i + 1}</div><div><div class="nm">${dot(R, p.team)}${PL(p.pid, p.name)} <span class="muted sm">${E(p.pos)} · ${p.home ? 'vs' : '@'} ${E(p.opp)} · ${b2(p.won)} ${E(p.score)}</span></div><div class="ln">${p.pts} pts · ${p.reb} reb · ${p.ast} ast · ${p.stl} stl · ${p.blk} blk · ${E(p.fg)} FG · ${E(p.tp)} 3P</div><div class="bar"><i style="width:${Math.round(p.gmsc / mx * 100)}%"></i></div></div><div class="pt">${p.pts}<small>GmSc ${p.gmsc}</small></div></div>`).join('') || '<div class="rc-empty">No games.</div>'}</div>`;
  }
  const b2 = w => w ? 'W' : 'L';

  function potw(R) {
    const c = R.potw || {}, one = (conf) => { const p = c[conf]; return p ? `<div class="rc-pw" style="--tc:${E(col(R, p.team))}"><div class="k">${conf.toUpperCase()} PLAYER OF THE WEEK</div><div class="nm">${PL(p.pid, p.name)}</div><div class="ln">${dot(R, p.team)}${E(nm(R, p.team))} · ${p.w}-${p.gp - p.w} in ${p.gp} games</div><div class="big"><b>${p.pts}</b> pts · <b>${p.reb}</b> reb · <b>${p.ast}</b> ast</div></div>` : '' };
    const h = one('East') + one('West'); return h ? `<div class="rc-sec gold"><h3>Players of the week</h3><div class="rc-potw">${h}</div></div>` : '';
  }

  function miles(R) {
    const m = R.milestones.slice(0, 8); if (!m.length) return '';
    return `<div class="rc-sec hot"><h3>Milestones &amp; monster lines<small>${R.milestones.length} this week</small></h3>${m.map(x => `<div class="rc-ms${x.big ? ' big' : ''}"><div class="ic">${x.big ? '🔥' : '★'}</div><div class="tx">${PL(x.pid, x.name)} <b>${E(x.text)}</b> <span class="muted sm">vs ${E(x.opp)} · ${E(sh(R.games.length ? dateOf(R, x.day) : ''))}</span></div></div>`).join('')}</div>`;
  }
  const dateOf = (R, d) => { const g = R.games.find(x => x.day === d); return g ? g.date : '' };

  function mine(R) {
    const m = R.mine; if (!m) return '';
    const mv = m.move > 0 ? `<span class="badge up">▲ ${m.move} spot${m.move > 1 ? 's' : ''} in the conference</span>` : m.move < 0 ? `<span class="badge dn">▼ ${-m.move} spot${m.move < -1 ? 's' : ''} in the conference</span>` : '<span class="badge muted">No change in seed</span>';
    const gs = R.games.filter(g => g.mine);
    return `<div class="rc-sec" style="border-color:var(--gold)"><h3 style="color:var(--gold)">Your team's week</h3><div class="rc-mine"><div class="rec">${m.w}-${m.l}<small>THIS WEEK · ${m.w + m.l} GAMES</small></div><div class="rec">${E(m.rec)}<small>SEASON · #${m.rank} IN CONF</small></div>${mv}</div>
      <div style="margin-top:10px">${gs.map(g => `<div class="rc-trow" style="grid-template-columns:1fr auto"><span>${dot(R, g.home)}${E(g.away)} @ ${E(g.home)} <span class="muted sm">${E(sh(g.date))}</span></span><b class="w ${g.win === R.mine.team ? 'up' : 'dn'}">${g.win === R.mine.team ? 'W' : 'L'} ${Math.max(g.hs, g.as_)}-${Math.min(g.hs, g.as_)}</b></div>`).join('')}</div></div>`;
  }

  function gameCard(R, g) {
    const t = g.top, tags = (g.mine ? ['YOU'] : []).concat(g.tags);
    return `<div class="rg${g.mine ? ' mine' : ''}" data-box="${g.day}|${g.home}|${g.away}" data-s="${E((nm(R, g.home) + ' ' + nm(R, g.away) + ' ' + (t ? t.name : '')).toLowerCase())}" style="--ch:${E(col(R, g.home))};--ca:${E(col(R, g.away))}">
      <div class="tags">${tags.map(x => `<span class="tag ${x}">${x}</span>`).join('')}</div>
      <div class="r${g.as_ > g.hs ? ' w' : ''}"><span>${dot(R, g.away)}${E(nm(R, g.away))}</span><b>${g.as_}</b></div>
      <div class="r${g.hs > g.as_ ? ' w' : ''}"><span>${dot(R, g.home)}${E(nm(R, g.home))}</span><b>${g.hs}</b></div>
      ${t ? `<div class="top">★ ${PL(t.pid, t.name)} <span class="muted">${E(t.team)}</span> · <span class="st">${t.pts} PTS ${t.reb} REB ${t.ast} AST</span>${t.stl >= 3 ? ' ' + t.stl + ' STL' : ''}${t.blk >= 3 ? ' ' + t.blk + ' BLK' : ''} <span class="muted">· ${E(t.fg)} FG</span></div>` : ''}
      <div class="f">FINAL${g.ot ? ' / OT' : ''} · BOX SCORE ▸</div></div>`;
  }

  function gamesSec(R) {
    const F = [['all', 'All games', R.games.length], ['mine', 'My team', R.games.filter(g => g.mine).length], ['UPSET', 'Upsets', R.games.filter(g => g.tags.includes('UPSET')).length], ['THRILLER', 'Thrillers', R.games.filter(g => g.tags.includes('THRILLER') || g.tags.includes('OT')).length], ['BLOWOUT', 'Blowouts', R.games.filter(g => g.tags.includes('BLOWOUT')).length]];
    const days = [...new Set(R.games.map(g => g.day))];
    return `<div class="rc-sec"><h3>Every game<small>click any game for the full box score</small></h3><div class="rc-gfilter">${F.map(([k, l, n]) => `<button data-f="${k}" class="${filt === k ? 'on' : ''}">${l} · ${n}</button>`).join('')}<input id="rcQ" placeholder="Find a team or player…" value="${E(q)}"></div><div id="rcGames">${days.map(d => { const gs = R.games.filter(g => g.day === d); return `<div class="rc-dg" data-d="${d}"><div class="rc-day">${E(gs[0].date)} <small>${gs.length} games</small></div><div class="rc-gg">${gs.map(g => gameCard(R, g)).join('')}</div></div>` }).join('')}</div></div>`;
  }

  function injSec(R) {
    const L = showAllInj ? R.injuries : R.injuries.slice(0, 10);
    return `<div class="rc-sec hot"><h3>Injury report<small>${R.injuries.length} this week</small></h3>${L.map(i => `<div class="rc-inj"><span class="sev ${E(i.severity)}">${E(i.severity)}</span><div><div class="nm">${dot(R, i.team)}${PL(i.pid, i.name)} <span class="muted sm">${E(i.pos)} · ${E(i.team)}${i.ovr ? ' · OVR ' + i.ovr : ''}</span>${i.out_now ? '<span class="now">OUT NOW</span>' : ''}</div><div class="ln">${E(i.injury)} · ${E(sh(i.date))}${R.mine && i.team === R.mine.team ? ' · <b style="color:var(--gold)">YOUR PLAYER</b>' : ''}</div></div><div class="g">${i.games}<small>${i.games === 1 ? 'GAME' : 'GAMES'}</small></div></div>`).join('') || '<div class="rc-empty">A clean bill of health around the league.</div>'}${R.injuries.length > 10 ? `<div style="margin-top:8px"><button id="rcInjAll">${showAllInj ? 'Show fewer' : 'Show all ' + R.injuries.length}</button></div>` : ''}</div>`;
  }

  function trSec(R) {
    const gm = typeof MODE !== 'undefined' && MODE === 'gm';
    const body = R.trades.length ? R.trades.map(t => `<div class="rc-tr"><div class="hd"><span>${E(sh(t.date))}</span><span style="color:${t.cpu ? 'var(--a)' : 'var(--gold)'}">${t.cpu ? 'AROUND THE LEAGUE' : 'YOUR TRADE'}</span></div><div class="sw"><div class="sd"><b>${E(t.my_name)} send</b>${(t.gave || []).map(x => `<div>${E(x)}</div>`).join('') || '<div class="muted">Nothing</div>'}</div><div class="ar">⇄</div><div class="sd"><b>${E(t.team_name)} send</b>${(t.got || []).map(x => `<div>${E(x)}</div>`).join('') || '<div class="muted">Nothing</div>'}</div></div></div>`).join('')
      : `<div class="rc-empty">${gm ? 'No trades were made this week.' : 'Trades are a GM Mode feature. Switch to GM Mode to wheel and deal.'}</div>`;
    return `<div class="rc-sec"><h3>Trade desk<small>${R.trades.length} this week</small></h3>${body}</div>`;
  }

  function teamSec(R) {
    const T = R.teams, row = t => `<div class="rc-trow"><span class="muted">${t.rank}</span><span>${dot(R, t.team)}${E(nm(R, t.team))} <span class="muted sm">${E(t.rec)}</span></span><span class="w">${t.w}-${t.l}</span><span class="${t.move > 0 ? 'up' : t.move < 0 ? 'dn' : 'muted'}">${t.move > 0 ? '▲' + t.move : t.move < 0 ? '▼' + -t.move : '–'}</span></div>`;
    const mv = (a, c) => a.length ? a.map(m => `<div class="rc-trow" style="grid-template-columns:1fr auto auto"><span>${dot(R, m.team)}${E(nm(R, m.team))}</span><span class="muted sm">${m.from} → ${m.to}</span><b class="${c}">${m.move > 0 ? '▲' : '▼'}${Math.abs(m.move)}</b></div>`).join('') : '<div class="muted sm">None</div>';
    return `<div class="rc-sec"><h3>Team of the week<small>conference rank shown, arrow = change</small></h3><div class="rc-tt"><div><div class="k" style="margin-bottom:6px;color:var(--g)">HOTTEST</div>${T.slice(0, 5).map(row).join('')}</div><div><div class="k" style="margin-bottom:6px;color:var(--r)">COLDEST</div>${T.slice(-5).reverse().map(row).join('')}</div></div>
      <div class="rc-tt" style="margin-top:14px"><div><div class="k" style="margin-bottom:6px">RISERS</div>${mv(R.risers, 'up')}</div><div><div class="k" style="margin-bottom:6px">FALLERS</div>${mv(R.fallers, 'dn')}</div></div>
      ${R.streaks.length ? `<div style="margin-top:14px"><div class="k" style="margin-bottom:6px">STREAKS</div><div class="rc-chips">${R.streaks.map(s => `<span class="${s.streak > 0 ? 'up' : 'dn'}">${E(s.team)} ${s.streak > 0 ? 'W' : 'L'}${Math.abs(s.streak)}</span>`).join('')}</div></div>` : ''}
      ${R.perfect.length || R.winless.length ? `<div style="margin-top:12px" class="muted sm">${R.perfect.length ? 'Perfect week: ' + R.perfect.join(', ') + '. ' : ''}${R.winless.length ? 'Winless: ' + R.winless.join(', ') + '.' : ''}</div>` : ''}</div>`;
  }

  function draw(R) {
    const root = document.getElementById('sRecapBody'); cur = R.week; markSeen(R.week); setMeta(Object.assign({active: true, seed: meta.seed}, {weeks_done: meta.weeks_done, weeks_total: meta.weeks_total}));
    const ex = R.biggest && R.closest ? `<div class="rc-sec"><h3>Extremes</h3><div class="rc-trow" style="grid-template-columns:1fr auto"><span><span class="muted">Biggest blowout</span><br>${E(R.biggest.away)} ${R.biggest.as_}, ${E(R.biggest.home)} ${R.biggest.hs}</span><b class="dn">${R.biggest.margin}</b></div><div class="rc-trow" style="grid-template-columns:1fr auto"><span><span class="muted">Closest finish</span><br>${E(R.closest.away)} ${R.closest.as_}, ${E(R.closest.home)} ${R.closest.hs}</span><b class="up">${R.closest.margin}</b></div></div>` : '';
    root.innerHTML = `<div class="rcp">${weeksBar(R)}${hero(R)}${tiles(R)}<div class="rc-cols"><div class="rc-stack">${perfs(R)}${miles(R)}</div><div class="rc-stack">${mine(R)}${potw(R)}${ex}</div></div>${gamesSec(R)}<div class="rc-cols"><div class="rc-stack">${injSec(R)}</div><div class="rc-stack">${trSec(R)}</div></div>${teamSec(R)}</div>`;
    wire(R); applyFilter();
    root.querySelectorAll('[data-count]').forEach(n => { const to = +n.dataset.count, t0 = performance.now(); (function st(t) { const k = Math.min(1, (t - t0) / 900); n.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(st) })(t0) });
    root.querySelectorAll('.rc-ring .fg').forEach(c => requestAnimationFrame(() => requestAnimationFrame(() => c.style.strokeDashoffset = c.dataset.off)));
  }

  function applyFilter() {
    const R = CACHE[key() + '.' + cur]; if (!R) return; const mineT = R.mine && R.mine.team;
    document.querySelectorAll('#rcGames .rg').forEach(c => {
      const tags = [...c.querySelectorAll('.tag')].map(x => x.textContent);
      let ok = filt === 'all' || (filt === 'mine' && tags.includes('YOU')) || (filt === 'THRILLER' ? (tags.includes('THRILLER') || tags.includes('OT')) : tags.includes(filt));
      if (ok && q) ok = c.dataset.s.includes(q.toLowerCase()); c.style.display = ok ? '' : 'none';
    });
    document.querySelectorAll('#rcGames .rc-dg').forEach(d => { d.style.display = [...d.querySelectorAll('.rg')].some(c => c.style.display !== 'none') ? '' : 'none' });
  }

  function wire(R) {
    const root = document.getElementById('sRecapBody'), go = w => open(w);
    root.querySelectorAll('.wk:not(.fut)').forEach(x => x.onclick = () => go(+x.dataset.w));
    const p = root.querySelector('#rcPrev'), n = root.querySelector('#rcNext'); if (p) p.onclick = () => go(R.week - 1); if (n) n.onclick = () => go(R.week + 1);
    root.querySelectorAll('[data-box]').forEach(x => x.onclick = e => { if (e.target.closest('a.pl-link')) return; const [d, h, a] = x.dataset.box.split('|'); boxModal(+d, h, a, 0) });
    root.querySelectorAll('[data-pl]').forEach(x => x.onclick = () => openProfile(x.dataset.pl));
    root.querySelectorAll('[data-f]').forEach(x => x.onclick = () => { filt = x.dataset.f; root.querySelectorAll('[data-f]').forEach(y => y.classList.toggle('on', y === x)); applyFilter() });
    const qi = root.querySelector('#rcQ'); if (qi) qi.oninput = () => { q = qi.value.trim(); applyFilter() };
    const ia = root.querySelector('#rcInjAll'); if (ia) ia.onclick = () => { showAllInj = !showAllInj; draw(R) };
    const act = root.querySelector('.rc-weeks .wk.on'); if (act && act.scrollIntoView) act.scrollIntoView({block: 'nearest', inline: 'center'});
  }

  async function open(w) {
    const root = document.getElementById('sRecapBody');
    if (!root) return;
    if (typeof RRC !== 'undefined' && RRC.isPost()) return RRC.open();
    const R = await fetchWeek(w || meta.weeks_done || 0);
    if (R.error) { root.innerHTML = `<div class="rcp"><div class="rc-sec"><h3>Weekly recap</h3><div class="rc-empty">${E(R.error)} Sim a week of games and your first recap will appear here.</div></div></div>`; return }
    meta.weeks_done = R.weeks_done; meta.weeks_total = R.weeks_total; draw(R);
  }

  /* jump to the Season screen's recap tab */
  function goto(w) { if (typeof sTab !== 'undefined') { window.__rcWeek = w || 0; const b = document.querySelector('#sTabs button[data-t="recap"]'); if (b) b.click() } }
  return {setMeta, open, goto, fetchWeek, current: () => cur};
})();
window.RCP = RCP;
