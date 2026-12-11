// GM Mode Strategy screen: scoring options (usage) + rotation timeline. Needs a server (PORT).
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = process.env.SHOTS || '/tmp/shots/'; let bad = 0;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1480, height: 1000 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const shot = async n => { await pg.waitForTimeout(700); await pg.screenshot({ path: S + n + '.png', fullPage: true }) };
  const G = (p, body) => pg.evaluate(([p, body]) => fetch(p, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {})).then(r => r.json()), [p, body]);
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.click('.tcard[data-t="KC"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 });
  await G('/api/season/advance', {days: 14});
  await pg.click('#subnav button[data-v="strategy"]'); await pg.waitForTimeout(2500); console.log('TOAST', await pg.evaluate(() => (document.querySelector('.toast,#toast')||{}).innerText)); await pg.waitForSelector('.sogrid', { timeout: 10000 }); await pg.waitForTimeout(500);
  ok('S1 Strategy tab opens with Auto scoring options', (await pg.$$('.seg button.on'))[0] && /Auto/.test(await pg.textContent('.seg button.on')));
  const rows = (await pg.$$('table.rt tr.opt')).length; ok('S2 three options flagged in the usage table', rows === 3, rows);
  ok('S3 usage table shows the past team / season each volume came from', /last season|20\d\d-\d\d/.test(await pg.textContent('table.rt')));
  await shot('st_1_usage_auto');
  const st = await G('/api/gm/strategy'); const ids = st.players.map(p => p.id); const third = st.usage.players.filter(p => !p.opt)[0];
  await pg.click('[data-um="manual"]'); await pg.waitForTimeout(700);
  await pg.selectOption('[data-opt="0"]', third.id); await pg.click('#uSave'); await pg.waitForTimeout(900);
  const st2 = await G('/api/gm/strategy');
  ok('S4 manual Option 1 saved to the team', st2.usage.mode === 'manual' && st2.usage.opts[0] === third.id);
  const t1 = st2.usage.players.find(p => p.id === third.id); ok('S5 a role player moved to Option 1 gets a first option\'s target and a comfort penalty', t1.opt === 1 && t1.tgt > third.tgt + 3 && t1.adapt < 100, `tgt ${third.tgt} -> ${t1.tgt}, comfort ${t1.adapt}%`);
  await shot('st_2_usage_manual');
  // timeline
  await pg.click('#tGen'); await pg.waitForTimeout(1200);
  const tl = await G('/api/gm/strategy'); ok('S6 Generate builds a 16-block timeline with five per block', tl.timeline.on && tl.timeline.grid.length === 16 && tl.timeline.grid.every(x => x.length === 5));
  const on0 = (await pg.$$('.tlg td.c.on')).length; ok('S7 grid shows 80 filled cells', on0 === 80, on0);
  await pg.click('.tlg td.c.on >> nth=0'); await pg.waitForTimeout(300);
  ok('S8 removing a player leaves that column red and blocks saving', await pg.isDisabled('#tSave'));
  await shot('st_3_timeline_edit');
  await pg.click('.tlg td.c.on >> nth=0'); // undo is not exposed; restore by regenerating
  await pg.click('#tGen'); await pg.waitForTimeout(1200);
  await pg.click('#tSave'); await pg.waitForTimeout(800);
  const m0 = (await G('/api/gm/strategy')).players.reduce((s, p) => s + p.tmin, 0); ok('S9 timeline minutes total 240', Math.abs(m0 - 240) < .5, m0);
  await shot('st_4_timeline_saved');
  // games honor it
  const d0 = (await G('/api/season/state')).day; await G('/api/season/advance', {days: 10}); const d1 = (await G('/api/season/state')).day; ok('S10 season sims fine with usage + timeline active', d1 > d0, d0 + ' -> ' + d1);
  await G('/api/gm/timeline', {on: false}); const off = await G('/api/gm/strategy'); ok('S11 timeline can be turned off', !off.timeline.on);
  await G('/api/gm/usage', {mode: 'auto'}); ok('S12 back to Auto', (await G('/api/gm/strategy')).usage.mode === 'auto');
  console.log(bad ? 'SOME FAIL' : 'ALL PASS', 'JS errors:', errs.length ? errs.slice(0, 4) : 'none'); await b.close();
})();
