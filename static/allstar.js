/* All-Star weekend screen (Season + GM Mode): Stars vs Stripes vs World, 3-point + dunk contests, All-Star Cup. Opened on demand, never a pop-up. */
const ASG = (() => {
  let A = null, tab = 'ov', open = {}, meta = {seed: null, ready: false};
  const E = s => esc(s == null ? '' : s);
  const TC = {STR: '#ffcb47', STP: '#ff4d6d', WLD: '#19d3ff'};
  const nm = t => A.teams[t].name; const ini = n => { const w = n.replace(/\b(Jr\.?|Sr\.?|II|III|IV)$/, '').trim().split(' '); return (w[0][0] + (w.length > 1 ? w[w.length - 1][0] : '')).toUpperCase() };
  const tcol = ab => ((A.tmeta || {})[ab] || {}).color || '#556';
  const av = (n, ab) => `<span class="as-av" style="--c2:${E(tcol(ab))}">${E(ini(n))}</span>`;
  const seenKey = () => 'gmlab.asgseen.' + (typeof MODE !== 'undefined' ? MODE : 'p') + '.' + meta.seed;
  const seen = () => { try { return localStorage.getItem(seenKey()) === '1' } catch (e) { return false } };
  const mark = () => { try { localStorage.setItem(seenKey(), '1') } catch (e) {} };
  const pinfo = {}; const byPid = pid => pinfo[pid];

  function setMeta(SS) {
    if (!SS || !SS.active) return; if (meta.seed !== SS.seed) { tab = 'ov'; open = {}; A = null }
    meta = {seed: SS.seed, ready: !!SS.asg_ready, has: SS.asb != null};
    const b = document.getElementById('sAsg'); if (!b) return;
    b.classList.toggle('hide', !meta.ready); if (meta.ready) { b.classList.toggle('seen', seen()); b.textContent = seen() ? 'All-Star Weekend ▸' : 'All-Star Weekend is here ▸' }
  }

  function overview() {
    const C = A.cup.rows, w = A.cup.winner, mx = Math.max(...C.map(c => c.total), 1);
    const tl = [['WED', 'Rosters revealed', A.dates[0]], ['THU', "Captains' draft", A.dates[1]], ['FRI', 'Media day', A.dates[2]], ['SAT', '3-Point + Slam Dunk', A.dates[3]], ['SUN', 'All-Star Game', A.dates[4]]];
    return `<div class="as-hero"><div class="k">ALL-STAR WEEKEND</div><h1><span>Stars</span> · <span>Stripes</span> · <span>World</span></h1><div class="sub">Three teams. Three events. One Cup. Points come from the 3-Point Contest, the Slam Dunk Contest and the tournament.</div>
      <div class="as-cup">${C.map(c => `<div class="as-tm${c.team === w ? ' win' : ''}" style="--c:${c.color}">${c.team === w ? '<span class="crown">CUP WINNER</span>' : ''}<div class="nm">${E(c.name)}</div><div class="tot">${c.total}<small>PTS</small></div>
        <div class="as-bar"><i class="b3" style="width:${c.three / 12 * 100}%"></i><i class="bd" style="width:${c.dunk / 12 * 100}%"></i><i class="bg" style="width:${c.game / 12 * 100}%"></i></div>
        <div class="as-leg"><span>3PT <b>${c.three}</b></span><span>DUNK <b>${c.dunk}</b></span><span>GAME <b>${c.game}</b></span></div></div>`).join('')}</div></div>
      <div class="as-tl">${tl.map(([d, t, dt], i) => `<div class="${i >= 3 ? 'hot' : ''}"><b>${d}</b>${E(t)}<br><span>${E((dt || '').replace(/, \d{4}$/, ''))}</span></div>`).join('')}</div>
      <div class="as-mvp"><div><div class="k" style="color:var(--gold)">ALL-STAR GAME MVP</div><b>${PL(A.game.mvp.pid, A.game.mvp.name)}</b><div class="muted">${E(nm(A.game.champion))} · ${A.game.mvp.pts} pts, ${A.game.mvp.reb} reb, ${A.game.mvp.ast} ast across the tournament</div></div></div>
      <div class="as-3"><div class="as-sec"><h3>3-Point Contest</h3><div class="as-champ" style="--c:${TC[three().asg]}"><div><div class="k">CHAMPION</div><b>${PL(three().pid, three().name)}</b><div class="muted">${E(nm(three().asg))} · ${A.three.rounds[1].rows[0].total} in the final</div></div></div></div>
      <div class="as-sec"><h3>Slam Dunk Contest</h3><div class="as-champ" style="--c:${TC[dunk().asg]}"><div><div class="k">CHAMPION</div><b>${PL(dunk().pid, dunk().name)}</b><div class="muted">${E(nm(dunk().asg))} · ${A.dunk.rounds[1].rows[0].total} in the final</div></div></div></div>
      <div class="as-sec"><h3>Tournament</h3><div class="as-champ" style="--c:${TC[A.game.champion]}"><div><div class="k">CHAMPION</div><b>${E(nm(A.game.champion))}</b><div class="muted">${A.game.final.hs}-${A.game.final.as_} in the final</div></div></div></div></div>`;
  }
  const three = () => cont(A.three, A.three.champ), dunk = () => cont(A.dunk, A.dunk.champ);
  const cont = (c, pid) => c.contestants.find(x => x.pid === pid);

  function rosters() {
    const col = t => { const L = A.selection.filter(x => x.asg === t).sort((a, b) => (a.role === 'starter' ? 0 : 1) - (b.role === 'starter' ? 0 : 1) || b.score - a.score);
      return `<div class="as-ros" style="--c:${TC[t]}"><h3><span>${E(nm(t))}</span><span>${L.length}</span></h3>${L.map(x => `<div class="as-pl"><div>${av(x.name, x.team)}</div><div><div class="nm">${PL(x.pid, x.name)}${x.cap ? '<span class="tg cap">CAPTAIN</span>' : ''}${x.country !== 'USA' ? `<span class="tg cty">${E(x.country)}</span>` : ''}<span class="tg">${x.role === 'starter' ? 'STARTER' : 'RESERVE'}</span></div><div class="ln">${E(x.pos)} · ${E(x.team)} · age ${x.age || '-'}</div></div><div class="st">${x.pts}<small>${x.reb} reb · ${x.ast} ast</small></div></div>`).join('')}</div>` };
    const intl = A.selection.filter(x => x.country !== 'USA').length;
    return `<div class="as-3">${['STR', 'STP', 'WLD'].map(col).join('')}</div>
      <div class="as-sec"><h3>Captains' draft</h3><div class="as-draft">${A.draft.map(d => `<span style="--c:${TC[d.team]}"><i>#${d.pick}</i>${E(d.name)}</span>`).join('')}</div><div class="muted" style="margin-top:10px;font-size:12px">The 16 best American All-Stars (by production, efficiency, rating and team success) are split between Stars and Stripes in a snake draft. Team World is made up of the ${intl} best international players in the league, so they always field a full team.</div></div>
      ${A.replaced.length ? `<div class="as-note">${A.replaced.map(r => `<b>${E(r.name)}</b> (${E(r.team)}) was voted in but is out ${r.games} more game${r.games === 1 ? '' : 's'}. <b>${E(r.by)}</b> takes the spot.`).join('<br>')}</div>` : ''}`;
  }

  function racks(rs) { return rs.map(r => `<span class="as-rack${r.money ? ' mb' : ''}">${[...r.balls].map(c => `<i class="as-ball ${c === 'M' ? 'm' : c === '$' ? 'd' : c === 'o' ? 'o' : ''}"></i>`).join('')}</span>`).join('') }
  function night() {
    const T = A.three, D = A.dunk, tc = c => TC[c.asg];
    const shoot = (rd) => rd.rows.map((r, i) => { const c = cont(T, r.pid); return `<div class="as-shoot${i === 0 ? ' w' : ''}"><div class="rk">${i + 1}</div><div>${PL(c.pid, c.name)}<div class="muted sm"><span style="color:${tc(c)}">${E(nm(c.asg))}</span> · ${E(c.team)}${c.country !== 'USA' ? ' · ' + E(c.country) : ''}</div></div><div class="as-racks">${racks(r.racks)}</div><div class="tot">${r.total}</div></div>` }).join('');
    const dk = (rd) => `<div class="as-dk">${rd.rows.map((r, i) => { const c = cont(D, r.pid); return `<div class="as-dc${rd.name === 'Final' && i === 0 ? ' w' : ''}"><div class="hd"><div><b>${PL(c.pid, c.name)}</b><div class="muted sm"><span style="color:${tc(c)}">${E(nm(c.asg))}</span> · ${E(c.team)}</div></div><span>${r.total}</span></div>${r.dunks.map(d => `<div class="as-d"><div class="n">${E(d.name)}<small>${d.made ? (d.tries === 1 ? 'first attempt' : d.tries + ' attempts') : 'missed'}</small></div><div class="as-j">${d.judges.map(j => `<i class="${j >= 10 ? 't' : j <= 6 ? 'l' : ''}">${j}</i>`).join('')}<em>${d.score}</em></div></div>`).join('')}</div>` }).join('')}</div>`;
    return `<div class="as-sec"><h3>3-Point Contest · ${E(A.dates[3])}</h3><div class="as-champ" style="--c:${tc(three())}"><div><div class="k">CHAMPION</div><b>${PL(three().pid, three().name)}</b></div></div><div class="k" style="margin:4px 0 6px">FIRST ROUND · TOP 3 ADVANCE</div>${shoot(T.rounds[0])}<div class="k" style="margin:14px 0 6px">FINAL</div>${shoot(T.rounds[1])}<div class="muted sm" style="margin-top:8px">5 racks of 5 balls · last ball of each rack is worth 2 · one rack is all money balls (gold)</div></div>
      <div class="as-sec"><h3>Slam Dunk Contest · ${E(A.dates[3])}</h3><div class="as-champ" style="--c:${tc(dunk())}"><div><div class="k">CHAMPION</div><b>${PL(dunk().pid, dunk().name)}</b></div></div><div class="k" style="margin:4px 0 8px">FIRST ROUND · TOP 2 ADVANCE</div>${dk(D.rounds[0])}<div class="k" style="margin:16px 0 8px">FINAL</div>${dk(D.rounds[1])}<div class="muted sm" style="margin-top:8px">Five judges score each dunk from 5 to 10. Misses and second attempts cost points. Contest winners earn Cup points for their team (internationals represent World).</div></div>`;
  }

  function gcard(g, i, fin) {
    const w = g.hs > g.as_ ? 'h' : 'a', k = 'g' + i, top = t => g.box[t][0];
    const row = (t, s, win) => `<div class="row${win ? ' w' : ''}" style="--c:${TC[t]}"><span><i></i>${E(nm(t))}</span><b>${s}</b></div>`;
    const tbl = t => `<table class="wt"><tr><th>${E(nm(t))}</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>FG</th><th>3P</th></tr>${g.box[t].map(r => `<tr><td>${PL(r.pid, r.name)}</td><td>${r.min}</td><td><b>${r.pts}</b></td><td>${r.reb}</td><td>${r.ast}</td><td>${r.stl}</td><td>${r.blk}</td><td>${E(r.fg)}</td><td>${E(r.tp)}</td></tr>`).join('')}</table>`;
    return `<div class="as-g mini${fin ? ' fin' : ''}" data-g="${k}">${fin ? '<div class="k" style="color:var(--gold);margin-bottom:4px">THE FINAL</div>' : ''}${row(g.a, g.as_, w === 'a')}${row(g.h, g.hs, w === 'h')}<div class="tp">★ ${E(top(g.h).name)} ${top(g.h).pts} pts · ${E(top(g.a).name)} ${top(g.a).pts} pts${g.ot ? ' · OT' : ''} <span style="color:var(--a)">· ${open[k] ? 'hide' : 'show'} box score ▸</span></div>${open[k] ? tbl(g.h) + tbl(g.a) : ''}</div>`;
  }
  function game() {
    const G = A.game;
    return `<div class="as-mvp"><div class="big">MVP</div><div><b>${PL(G.mvp.pid, G.mvp.name)}</b><div class="muted">${E(nm(G.champion))} · ${G.mvp.pts} pts, ${G.mvp.reb} reb, ${G.mvp.ast} ast, ${G.mvp.stl + G.mvp.blk} stocks over the tournament</div></div></div>
      <div class="as-3"><div class="as-sec" style="grid-column:span 2"><h3>Round robin · 10-minute games</h3>${G.rr.map((g, i) => gcard(g, i)).join('')}</div>
      <div class="as-sec"><h3>Standings</h3><table class="wt"><tr><th>Team</th><th>W-L</th><th>PF</th><th>PA</th></tr>${G.table.map(r => `<tr><td style="color:${TC[r.team]}"><b>${E(nm(r.team))}</b></td><td>${r.w}-${r.l}</td><td>${r.pf}</td><td>${r.pa}</td></tr>`).join('')}</table><div class="muted sm" style="margin-top:8px">The top two teams meet in the final. Each round-robin win is worth 1 Cup point; the final is worth 3.</div></div></div>
      <div class="as-sec"><h3>Final</h3>${gcard(G.final, 9, true)}</div>`;
  }

  function draw() {
    const root = document.getElementById('sAsgBody'); if (!root) return;
    const T = [['ov', 'Overview'], ['ro', 'Rosters'], ['sn', 'Saturday Night'], ['gm', 'All-Star Game']];
    root.innerHTML = `<div class="asg"><div class="as-seg">${T.map(([k, l]) => `<button data-t="${k}" class="${tab === k ? 'on' : ''}">${l}</button>`).join('')}</div>${tab === 'ov' ? overview() : tab === 'ro' ? rosters() : tab === 'sn' ? night() : game()}</div>`;
    root.querySelectorAll('.as-seg button').forEach(b => b.onclick = () => { tab = b.dataset.t; draw() });
    root.querySelectorAll('[data-g]').forEach(x => x.onclick = e => { if (e.target.closest('a.pl-link')) return; open[x.dataset.g] = !open[x.dataset.g]; draw() });
    root.querySelectorAll('.as-bar i').forEach(i => { const w = i.style.width; i.style.width = '0'; requestAnimationFrame(() => requestAnimationFrame(() => { i.style.transition = 'width .9s cubic-bezier(.2,.8,.2,1)'; i.style.width = w })) });
  }

  async function show() {
    const root = document.getElementById('sAsgBody'); if (!root) return;
    const r = await api('/api/season/allstar');
    if (!r.ready) { root.innerHTML = `<div class="asg"><div class="as-hero"><div class="k">ALL-STAR WEEKEND</div><h1><span>Stars</span> · <span>Stripes</span> · <span>World</span></h1><div class="sub">${E(r.error || 'Coming up.')}</div>${r.days_left ? `<div class="sub" style="margin-top:8px">${r.days_left} day${r.days_left === 1 ? '' : 's'} to go. Sim to the break and the rosters, contests and game will be waiting here.</div>` : ''}</div></div>`; return }
    A = r; mark(); setMeta({active: true, seed: meta.seed, asg_ready: true, asb: 1}); draw();
  }
  const goto = () => { tab = 'ov'; const b = document.querySelector('#sTabs button[data-t="asg"]'); if (b) b.click() };
  return {setMeta, show, goto};
})();
window.ASG = ASG;
