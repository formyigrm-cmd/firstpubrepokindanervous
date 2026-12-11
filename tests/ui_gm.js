const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 860 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async n => { await pg.waitForTimeout(500); await pg.screenshot({ path: S + n + '.png' }) };
  const H = { 'X-Mode': 'gm', 'Content-Type': 'application/json' };
  const post = (p, b) => pg.evaluate(async ([p, b, H]) => (await fetch(p, { method: 'POST', headers: H, body: JSON.stringify(b || {}) })).json(), [p, b, H]);
  await pg.goto(`http://localhost:${P}/`); await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  ok('career select shows 3 slots', (await pg.$$('.slot')).length === 3); await shot('gm_1_select');
  await pg.click('[data-new="1"]'); await pg.waitForTimeout(500); await shot('gm_2_wizard');
  await pg.click('.tcard[data-t="ATL"]'); await pg.click('[data-len="5"]'); await pg.waitForTimeout(300); await shot('gm_3_wizard_pick');
  await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 }); ok('hub renders after new career', true); await shot('gm_4_hub');
  for (const [t, sel, n] of [['roster', '.rt', 'gm_5_roster'], ['prospects', '.rt', 'gm_6_prospects'], ['draft', '.empty-state', 'gm_7_draft_locked'], ['fa', 'table', 'gm_8_fa'], ['league', '#v-gm .card', 'gm_9_league'], ['franchise', '.lock', 'gm_10_franchise_locked'], ['tools', '#tlEx', 'gm_11_tools']]) {
    await pg.click(`#subnav button[data-v="${t}"]`); await pg.locator(sel + ' >> visible=true').first().waitFor({ timeout: 8000 }).catch(() => {}); ok('tab ' + t, (await pg.locator(sel + ' >> visible=true').count()) > 0); await shot(n);
  }
  await pg.click('#subnav button[data-v="prospects"]'); await pg.waitForSelector('.rt'); await pg.click('button[data-e]'); await pg.waitForSelector('.rg'); await shot('gm_12_prospect_edit');
  await pg.fill('#pName', 'Test Prospect'); await pg.click('#pOk'); await pg.waitForTimeout(700); ok('prospect rename saved', (await pg.content()).includes('Test Prospect'));
  await pg.click('#subnav button[data-v="season"]'); await pg.waitForTimeout(1500); ok('season view in GM', await pg.isVisible('#sCtl')); ok('no new-season/DD buttons in GM', !(await pg.isVisible('#sDD')) && !(await pg.isVisible('#sReset'))); await shot('gm_13_season');
  // regression: visiting Prospects must not hijack the Season sim buttons (data-d) -> 'Unknown prospect'
  const d0 = await pg.evaluate(() => SS.day); await pg.click('#sCtl button[data-d="7"]'); await pg.waitForTimeout(6000);
  const d1 = await pg.evaluate(() => SS.day); ok('sim 1 week works after visiting Prospects (day ' + d0 + ' -> ' + d1 + ')', d1 > d0);
  ok('no Unknown prospect toast', !/unknown prospect/i.test(await pg.evaluate(() => document.body.innerText)));
  console.log('simulating season...'); await pg.evaluate(async H => { await fetch('/api/season/advance', { method: 'POST', headers: H, body: JSON.stringify({ days: 'end' }) }); for (let i = 0; i < 40; i++) { const r = await (await fetch('/api/season/post', { method: 'POST', headers: H, body: JSON.stringify({ mode: 'end' }) })).json(); if (r.complete || r.error) break } }, H);
  await pg.click('#subnav button[data-v="hub"]'); await pg.waitForSelector('#aOff', { timeout: 10000 }).catch(() => {}); ok('advance button after season', await pg.isVisible('#aOff')); await shot('gm_14_hub_season_done');
  await pg.click('#aOff'); await pg.click('#gmYes'); await pg.waitForSelector('.whero', { timeout: 20000 }); await shot('gm_15_recap');
  await pg.click('#wGo'); await pg.waitForSelector('.draft-top'); await shot('gm_16_draft');
  await pg.click('#dtMine'); await pg.waitForTimeout(1500); await shot('gm_17_draft_mypick');
  const pk = await pg.$('[data-pk]'); if (pk) { await pk.click(); await pg.waitForTimeout(700) }
  await pg.click('#dtAll'); await pg.click('#gmYes'); await pg.waitForTimeout(2000); await shot('gm_18_draft_done');
  await pg.click('#subnav button[data-v="franchise"]'); await pg.waitForSelector('.mkc'); await pg.click('.mkc[data-m="0"]'); await pg.waitForTimeout(400); await shot('gm_19_relocate');
  await pg.click('#subnav button[data-v="fa"]'); await pg.waitForTimeout(900); await shot('gm_20_fa_offseason');
  await pg.click('#subnav button[data-v="roster"]'); await pg.waitForTimeout(900); await shot('gm_21_roster_offseason');
  const html = await pg.content(); ok('no AI credit strings', !/claude|anthropic/i.test(html));
  console.log('JS errors:', errs.length ? errs : 'none'); await b.close();
})();
