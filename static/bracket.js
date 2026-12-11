/* Playoff bracket: a real two-sided bracket (West -> Finals <- East). Click a series to open every game with its box score. */
const BRK = (() => {
  let D = null, selId = null, boxes = {};
  const tm = t => (typeof TEAMS !== 'undefined' && TEAMS.find(x => x.abbr === t)) || {abbr: t, name: t, color: '#7c8aa8'};
  const col = t => tm(t).color || '#7c8aa8', nm = t => tm(t).name || t;
  const RN = {1: 'First Round', 2: 'Conference Semifinals', 3: 'Conference Finals', 4: 'NBA Finals'};
  const short = s => (s || '').replace(/,? \d{4}$/, '');
  const seedOf = (c, t) => { const fs = (SS.final_seeds || {})[c]; if (!fs) return ''; const i = fs.indexOf(t); return i < 0 ? '' : i + 1 };
  const getS = (c, r, i) => (SS.series || []).find(s => s.conf === c && s.round === r && s.idx === i);
  const SRC = {2: [[0, 1], [2, 3]], 3: [[0, 1]]};                       // feeder series indexes for a conference round
  const wl = s => [s.wins[s.hi], s.wins[s.lo]];
  const title = s => s.round === 4 ? 'NBA Finals' : s.conf + ' ' + RN[s.round];

  // which teams occupy each slot of a series that has not started (winners of finished feeder series)
  function slots(c, r, i) {
    const s = getS(c, r, i); if (s) return {s, a: s.hi, b: s.lo};
    if (r === 4) { const e = getS('East', 3, 0), w = getS('West', 3, 0); return {s: null, a: w && w.done ? w.winner : null, b: e && e.done ? e.winner : null, from: ['West Finals', 'East Finals']} }
    if (r === 1) {                                              // play-in still running: show the seeds that are already locked in
      const fs = (SS.final_seeds || {})[c] || [], pr = [[0, 7], [3, 4], [2, 5], [1, 6]][i], g = k => (k < 6 ? fs[k] : null) || null;
      return {s: null, a: g(pr[0]), b: g(pr[1]), from: ['play-in'], seeds: pr};
    }
    const [x, y] = SRC[r][i], sx = getS(c, r - 1, x), sy = getS(c, r - 1, y);
    return {s: null, a: sx && sx.done ? sx.winner : null, b: sy && sy.done ? sy.winner : null, from: [`R${r - 1} series ${x + 1}`, `R${r - 1} series ${y + 1}`]};
  }
  function card(c, r, i) {
    const sl = slots(c, r, i), s = sl.s, mine = t => t && t === SS.my;
    const row = (t, w, win, lose, conf) => `<div class="bt ${win ? 'w' : ''} ${lose ? 'l' : ''} ${mine(t) ? 'me' : ''}" style="--c:${t ? esc(col(t)) : '#334'}"><i class="bs">${t ? seedOf(c === 'Finals' ? '' : c, t) : ''}</i><span class="bn">${t ? esc(t) : 'TBD'}</span><span class="bf muted sm">${t ? esc(nm(t).replace(/^.*? /, '')) : ''}</span><b class="bw">${w == null ? '' : w}</b></div>`;
    let h;
    if (s) {
      const [w1, w2] = wl(s), lg = s.games[s.games.length - 1], win = s.done ? s.winner : null;
      const stat = s.done ? `${esc(s.winner)} win ${Math.max(w1, w2)}-${Math.min(w1, w2)}` : !s.games.length ? 'Game 1 upcoming' : w1 === w2 ? `Tied ${w1}-${w2}` : `${esc(w1 > w2 ? s.hi : s.lo)} lead ${Math.max(w1, w2)}-${Math.min(w1, w2)}`;
      h = `<div class="bser ${s.id === selId ? 'sel' : ''} ${[s.hi, s.lo].includes(SS.my) ? 'mine' : ''} ${s.done ? 'done' : ''}" data-s="${s.id}" tabindex="0" role="button" aria-label="${esc(title(s))}: ${esc(s.hi)} versus ${esc(s.lo)}">
        ${row(s.hi, w1, win === s.hi, win && win !== s.hi, c)}${row(s.lo, w2, win === s.lo, win && win !== s.lo, c)}<div class="bsf"><span>${stat}</span><span class="bgo">${s.games.length ? s.games.length + ' game' + (s.games.length === 1 ? '' : 's') + ' ›' : ''}</span></div></div>`;
    } else {
      h = `<div class="bser tbd">${row(sl.a, null, 0, 0, c)}${row(sl.b, null, 0, 0, c)}<div class="bsf"><span class="muted">Awaiting ${esc(sl.from.join(' / '))}</span></div></div>`;
    }
    return h;
  }
  const col_ = (c, r, n) => `<div class="bcol r${r}"><div class="bch">${r === 4 ? 'NBA FINALS' : RN[r].toUpperCase()}</div><div class="bcb">${Array.from({length: n}, (_, i) => card(c, r, i)).join('')}</div></div>`;

  function playin() {
    const P = SS.playin; if (!P || !P.games || !P.games.length) return '';
    const lab = {'7v8': '7 vs 8', '9v10': '9 vs 10', final: 'Final'};
    const chip = g => { const w = g.done, day = dayOf(g);
      return `<div class="pic ${w ? 'done' : ''} ${[g.home, g.away].includes(SS.my) ? 'mine' : ''}" ${w && day != null ? `data-pbox="${day}|${esc(g.home)}|${esc(g.away)}"` : ''}><span class="k">${lab[g.kind] || 'Play-in'}</span>${w ? `<b>${esc(g.winner)}</b> ${Math.max(g.hs, g.as_)}-${Math.min(g.hs, g.as_)} <span class="muted">over ${esc(g.loser)}</span>${day != null ? ' ›' : ''}` : `${esc(g.away)} @ ${esc(g.home)}`}</div>` };
    return `<details class="bpi" ${SS.phase === 'playin' ? 'open' : ''}><summary>Play-in tournament <span class="muted sm">${P.games.filter(g => g.done).length}/${P.games.length} played</span></summary><div class="bpg">${['West', 'East'].map(c => `<div><div class="k">${c.toUpperCase()}</div>${P.games.filter(g => g.conf === c).map(chip).join('')}</div>`).join('')}</div></details>`;
  }
  function dayOf(g) {
    if (!D) return null;
    for (const d of D.days) for (const x of d.games) if (x.kind === 'playin' && x.home === g.home && x.away === g.away) return d.day;
    return null;
  }
  // day / date for each game of a series, from the postseason schedule
  function gamesOf(s) {
    const out = [];
    if (!D) return s.games.map(g => ({...g, day: null, date: ''}));
    for (const d of D.days) for (const x of d.games) if (x.series && x.series.id === s.id) out.push({n: x.n, day: d.day, date: d.date, home: x.home, away: x.away, hs: x.hs, as_: x.as_, ot: x.ot, winner: x.winner, text: x.series.text});
    return out.sort((a, b) => a.n - b.n);
  }
  async function loadBoxes(s, gs) {
    await Promise.all(gs.map(async g => { const k = g.day + '|' + g.home + '|' + g.away; if (!boxes[k] && g.day != null) boxes[k] = await api(`/api/season/box?day=${g.day}&home=${g.home}&away=${g.away}&po=1`) }));
  }
  function leaders(s, gs) {
    const acc = {};
    for (const g of gs) { const b = boxes[g.day + '|' + g.home + '|' + g.away]; if (!b || !b.box) continue;
      for (const side of ['H', 'A']) { const T = b.box[side]; for (const p of T.rows) { const a = acc[p.pid] || (acc[p.pid] = {pid: p.pid, name: p.name, team: T.abbr, gp: 0, pts: 0, reb: 0, ast: 0}); a.gp++; a.pts += p.pts; a.reb += p.reb; a.ast += p.ast } } }
    const by = t => Object.values(acc).filter(p => p.team === t).sort((a, b) => b.pts - a.pts).slice(0, 3);
    return [s.hi, s.lo].map(t => ({t, rows: by(t)}));
  }
  function panel() {
    const s = (SS.series || []).find(x => x.id === selId);
    if (!s) return `<div class="bdet empty"><div class="k">SERIES DETAIL</div><p class="muted">Click any series in the bracket to see every game and open its box score.</p></div>`;
    const gs = gamesOf(s), [w1, w2] = wl(s), all = (SS.series || []).slice().sort((a, b) => a.round - b.round || (a.conf < b.conf ? -1 : 1) || a.idx - b.idx), ix = all.indexOf(s);
    const fin = s.done ? `<span class="bwin">${esc(nm(s.winner))} win ${Math.max(w1, w2)}-${Math.min(w1, w2)}</span>` : w1 === w2 ? `<span class="muted">Series tied ${w1}-${w2}</span>` : `<span class="muted">${esc(w1 > w2 ? s.hi : s.lo)} lead ${Math.max(w1, w2)}-${Math.min(w1, w2)}</span>`;
    return `<div class="bdet" data-detail><div class="bdh"><div><div class="k">${esc(title(s).toUpperCase())}</div>
      <h2><span class="bt2" style="--c:${esc(col(s.hi))}">${esc(nm(s.hi))}</span> <b class="sc">${w1}</b><span class="muted"> – </span><b class="sc">${w2}</b> <span class="bt2" style="--c:${esc(col(s.lo))}">${esc(nm(s.lo))}</span></h2>${fin}</div>
      <div class="bnav"><button data-nav="${ix - 1}" ${ix <= 0 ? 'disabled' : ''}>◀ Prev series</button><button data-nav="${ix + 1}" ${ix >= all.length - 1 ? 'disabled' : ''}>Next series ▶</button><button data-close>Close ✕</button></div></div>
      <div class="bgames">${gs.map(g => `<div class="bgm ${g.winner === s.hi ? 'wh' : 'wl'}" data-box="${g.day}|${esc(g.home)}|${esc(g.away)}"><span class="gn">G${g.n}</span><span class="gd">${esc(short(g.date))}</span>
        <span class="gt">${dotT(g.away, g.winner)} <b>${g.as_}</b> <span class="muted">@</span> ${dotT(g.home, g.winner)} <b>${g.hs}</b>${g.ot ? ' <span class="pot">OT</span>' : ''}</span><span class="gs muted sm">${esc(g.text || '')}</span><span class="pbx">Box score ›</span></div>`).join('') || '<div class="muted" style="padding:10px">No games played yet in this series.</div>'}</div>
      <div class="blead" id="bLead"><div class="muted sm" style="padding:6px 0">Loading series leaders…</div></div></div>`;
  }
  const dotT = (t, w) => `<span class="pdot ${w === t ? 'win' : ''}" style="--c:${esc(col(t))}">${esc(t)}</span>`;
  async function fillLeaders(s) {
    const gs = gamesOf(s), box = document.querySelector('#bLead'); if (!box || !gs.length) { if (box) box.innerHTML = ''; return }
    await loadBoxes(s, gs); if (selId !== s.id) return;
    const L = leaders(s, gs);
    box.innerHTML = `<div class="k" style="margin:10px 0 6px">SERIES LEADERS · PER GAME</div><div class="bld">${L.map(x => `<div><div class="lt">${dotT(x.t)}</div>${x.rows.map(p => `<div class="lr">${PL(p.pid, p.name)}<span class="lv"><b>${(p.pts / p.gp).toFixed(1)}</b> pts · ${(p.reb / p.gp).toFixed(1)} reb · ${(p.ast / p.gp).toFixed(1)} ast</span></div>`).join('')}</div>`).join('')}</div>`;
    box.querySelectorAll('[data-pl],a').forEach(a => a.addEventListener('click', e => e.stopPropagation()));
  }
  function paint(root) {
    const champ = SS.champion ? tm(SS.champion) : null;
    let h = playin();
    h += `<div class="bwrap"><div class="bgrid">
      <div class="bside w"><div class="bsh">WESTERN CONFERENCE</div><div class="bcols">${col_('West', 1, 4)}${col_('West', 2, 2)}${col_('West', 3, 1)}</div></div>
      <div class="bfin">${champ ? `<div class="btro" style="--c:${esc(champ.color)}">🏆<b>${esc(champ.abbr)}</b><span>CHAMPIONS</span></div>` : ''}${col_('Finals', 4, 1)}</div>
      <div class="bside e"><div class="bsh">EASTERN CONFERENCE</div><div class="bcols rev">${col_('East', 3, 1)}${col_('East', 2, 2)}${col_('East', 1, 4)}</div></div></div></div>`;
    h += panel();
    root.innerHTML = h; wire(root);
    const s = (SS.series || []).find(x => x.id === selId); if (s) fillLeaders(s);
  }
  function pick(root, id, scroll) {
    selId = id; paint(root); const d = root.querySelector('[data-detail]'); if (d && scroll) d.scrollIntoView({behavior: 'smooth', block: 'nearest'});
  }
  function wire(root) {
    root.querySelectorAll('[data-s]').forEach(x => { x.onclick = () => pick(root, x.dataset.s, true); x.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); x.click() } } });
    root.querySelectorAll('[data-box]').forEach(x => x.onclick = () => { const [d, h, a] = x.dataset.box.split('|'); boxModal(+d, h, a, 1) });
    root.querySelectorAll('[data-pbox]').forEach(x => x.onclick = () => { const [d, h, a] = x.dataset.pbox.split('|'); boxModal(+d, h, a, 1) });
    root.querySelectorAll('[data-nav]').forEach(b => b.onclick = () => { const all = (SS.series || []).slice().sort((a, b) => a.round - b.round || (a.conf < b.conf ? -1 : 1) || a.idx - b.idx); const t = all[+b.dataset.nav]; if (t) pick(root, t.id, false) });
    const c = root.querySelector('[data-close]'); if (c) c.onclick = () => { selId = null; paint(root) };
  }
  async function render(root) {
    D = await api('/api/season/postdays');
    if (D.error) D = null;
    const ser = SS.series || [];
    if (!ser.length && !(SS.playin && SS.playin.games && SS.playin.games.length)) { root.innerHTML = '<div class="card muted">The bracket appears once the play-in / playoffs begin.</div>'; return }
    if (!selId || !ser.find(s => s.id === selId)) {                  // default: your team's latest series, else the newest series
      const mine = ser.filter(s => [s.hi, s.lo].includes(SS.my)).pop(); selId = (mine || ser[ser.length - 1] || {}).id || null;
    }
    paint(root);
  }
  return {render, reset: () => { D = null; selId = null; boxes = {} }};
})();
