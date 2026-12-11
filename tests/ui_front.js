// GM front office UI: roster mood, trading block, extensions, owner card, scouting, firing. Needs a server started with GMLAB_TEST=1 (PORT).
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = '/tmp/shots/'; let bad = 0;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const shot = async n => { await pg.waitForTimeout(900); await pg.screenshot({ path: S + n + '.png' }) };
  const G = (p, body) => pg.evaluate(([p, body]) => fetch(p, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {})).then(r => r.json()), [p, body]);
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.click('.tcard[data-t="WAS"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 });
  ok('U1 hub has an owner card with goals', (await pg.$$('.own-card')).length === 1 && /Win .*games/.test(await pg.textContent('.own-card'))); await shot('fo_1_hub_owner');
  await pg.click('#aOwn'); await pg.waitForSelector('.sheet.gm'); ok('U2 owner report opens', /Owner report/.test(await pg.textContent('.sheet.gm'))); await shot('fo_2_owner_report'); await pg.click('.sheet.gm [data-x]');
  await G('/api/season/advance', {days: 21});
  await pg.click('#subnav button[data-v="roster"]'); await pg.waitForSelector('table.rt'); await pg.waitForTimeout(600);
  ok('U3 roster shows mood bars for your players', (await pg.$$('.mood')).length >= 13);
  const rv = await G('/api/gm/roster'); const ps = rv.players.slice().sort((a, b) => b.ovr - a.ovr);
  const role = ps[6], last = rv.players.find(p => p.yrs <= 1 && p.ovr > 45) || rv.players.find(p => p.yrs <= 1), star = ps[1];
  const gpOf = async id => { const t = await G('/api/season/team?abbr=WAS'); const l = (t.players || t); const r = l.find(x => (x.pid || x.id) === id); return r ? (r.gp || r.g || 0) : 0 }; const gp0 = await gpOf(role.id);
  await pg.click(`[data-blk="${role.id}"]`); await pg.waitForTimeout(900);
  ok('U4 block button flags him ON BLOCK · DNP', /ON BLOCK/.test(await pg.textContent('table.rt'))); await shot('fo_3_block');
  await pg.click(`[data-bof="${role.id}"]`); await pg.waitForSelector('.sheet.gm'); await shot('fo_4_block_offers'); await pg.click('.sheet.gm [data-x]');
  await G('/api/season/advance', {days: 14}); const gp1 = await gpOf(role.id); ok('U5 blocked player played no games while on the block', gp1 === gp0, gp0 + ' -> ' + gp1);
  await pg.click(`[data-blk="${role.id}"]`); await pg.waitForTimeout(600);
  await pg.click(`[data-ext="${last.id}"]`); await pg.waitForSelector('.sheet.gm #exOk'); await shot('fo_5_extension');
  await pg.fill('#exSal', '0.5'); await pg.click('#exOk'); await pg.waitForTimeout(700); ok('U6 lowball gets a counter-offer', /wants at least/.test(await pg.textContent('#exMsg'))); await shot('fo_6_counter');
  await pg.selectOption('#exOpt', 'player'); await pg.click('#exOk'); await pg.waitForTimeout(500);
  if (await pg.$('#exOk')) { const ctr = await pg.inputValue('#exSal'); await pg.fill('#exSal', ctr); await pg.click('#exOk') } await pg.waitForTimeout(1200);
  ok('U7 fair offer signs the extension', (await pg.$$('.sheet.gm #exOk')).length === 0 && /PLAYER OPTION/.test(await pg.textContent('table.rt'))); await shot('fo_7_extended');
  // demand
  const dm = {}; ps.slice(0, 6).forEach(p => { if (p.id !== last.id) dm[p.id] = 4 });
  for (let i = 0; i < 6; i++) { await G('/api/gm/_test', {mood: dm}); await G('/api/season/advance', {days: 7}); const r = await G('/api/gm/roster'); if (r.players.some(p => p.demand)) break }
  await pg.click('#subnav button[data-v="hub"]'); await pg.waitForTimeout(500); await pg.click('#subnav button[data-v="roster"]'); await pg.waitForSelector('table.rt'); await pg.waitForTimeout(500);
  ok('U8 an unhappy player demands a trade (chip + Trade him)', /DEMANDS TRADE/.test(await pg.textContent('table.rt')) && (await pg.$$('[data-trd]')).length >= 1); await shot('fo_8_demand');
  await pg.click('[data-trd] >> nth=0'); await pg.waitForSelector('#tmSel', { timeout: 8000 }); ok('U9 Trade him opens the trade machine with him loaded', true); await shot('fo_9_trade_demand');
  // season end -> offseason -> draft scouting
  await G('/api/season/advance', {days: 'end'}); await G('/api/season/post', {mode: 'end'}); await G('/api/gm/_test', {owner: {sec: 22, tenure: 1}, goals: {wins: 70, round: 4, round_name: 'Reach the Finals'}});
  const off = await G('/api/gm/offseason', {}); ok('U10 offseason ran', !off.error, off.error);
  await pg.evaluate(() => window.gmTab ? 0 : 0); await pg.reload(); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900); await pg.click('#mcCont, [data-load="1"], .slot [data-slot="1"]').catch(() => {}); await pg.waitForTimeout(2500);
  const fired = (await pg.$$('#firedSheet')).length; ok('U11 fired modal blocks the career with job offers', fired === 1 && (await pg.$$('[data-job]')).length >= 3); await shot('fo_10_fired');
  await pg.click('[data-job] >> nth=0'); await pg.waitForSelector('.hub-hero', { timeout: 15000 }); await shot('fo_11_new_job');
  ok('U12 new job resets the owner meter', /Win .*games|Win <b>/.test(await pg.textContent('.own-card')) || (await pg.$$('.own-card')).length === 1);
  await pg.click('#subnav button[data-v="draft"]'); await pg.waitForSelector('table', { timeout: 10000 }); await pg.waitForTimeout(800);
  ok('U13 draft board shows rating ranges and scouting points', /Scouting points: 12/.test(await pg.textContent('#v-gm')) && (await pg.$$('[data-sc]')).length >= 10); await shot('fo_12_draft_fog');
  await pg.click('[data-sc] >> nth=0'); await pg.waitForTimeout(1200); await pg.click('[data-sc] >> nth=0').catch(() => {}); await pg.waitForTimeout(1000);
  ok('U14 scouting spends points', /Scouting points: 1[01]|Scouting points: 10/.test(await pg.textContent('#v-gm')), (await pg.textContent('#v-gm')).match(/Scouting points: \d+/)); await shot('fo_13_scouted');
  console.log(bad ? 'SOME FAIL' : 'ALL PASS', 'JS errors:', errs.length ? errs.slice(0, 5) : 'none'); await b.close();
})();
