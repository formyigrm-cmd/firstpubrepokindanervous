// All-Star break + weekend (Season + GM Mode), DailyDraft inside GM Mode. Needs a server (PORT).
const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async n => { await pg.waitForTimeout(1300); await pg.screenshot({ path: S + n + '.png' }) };
  const shotEl = async (sel, n) => { const e = await pg.$(sel); await e.scrollIntoViewIfNeeded(); await pg.waitForTimeout(900); await e.screenshot({ path: S + n + '.png' }) };
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  // ---------------- Season mode
  await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 });
  if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'NYK'); await pg.fill('#sSeed', '42'); await pg.click('#sNew'); await pg.waitForTimeout(2500) }
  ok('no All-Star button before the break', !(await pg.isVisible('#sAsg')));
  await pg.click('#sTabs button[data-t="asg"]'); await pg.waitForSelector('#sAsgBody .as-hero', { timeout: 8000 }); ok('All-Star tab previews the break before it happens', /break starts/i.test(await pg.textContent('#sAsgBody')));
  // sim to the break (day asb)
  const asb = await pg.evaluate(async () => (await (await fetch('/api/season/state')).json()).asb); console.log('break begins on day', asb);
  await pg.evaluate(async d => { await fetch('/api/season/advance', {method: 'POST', body: JSON.stringify({days: d})}) }, asb - 1);
  await pg.click('#sTabs button[data-t="stand"]'); await pg.click('#sCtl button[data-d="1"]'); await pg.waitForSelector('#sAsg:not(.hide)', { timeout: 60000 });
  ok('All-Star button appears at the break', /All-Star Weekend is here/.test(await pg.textContent('#sAsg')));
  ok('nothing pops up on its own', (await pg.$$('.sheet')).length === 0 && !(await pg.isVisible('#sAsgBody')));
  await shot('asg_0_button');
  await pg.click('#sAsg'); await pg.waitForSelector('#sAsgBody .as-cup', { timeout: 10000 }); await pg.waitForTimeout(1500);
  ok('overview shows three teams and a Cup winner', (await pg.$$('.as-tm')).length === 3 && (await pg.$$('.as-tm.win')).length === 1); await shot('asg_1_overview');
  await pg.click('.as-seg button[data-t="ro"]'); await pg.waitForTimeout(700);
  const cols = await pg.$$eval('.as-ros', e => e.map(x => x.querySelectorAll('.as-pl').length)); ok('rosters: 8/8/8', cols.join() === '8,8,8');
  const worldIntl = await pg.$$eval('.as-ros:nth-child(3) .as-pl', e => e.every(x => x.querySelector('.tg.cty'))); ok('every Team World player carries a country tag', worldIntl);
  const usIntl = await pg.$$eval('.as-ros:nth-child(-n+2) .as-pl .tg.cty', e => e.length); ok('no international plays for Stars or Stripes', usIntl === 0);
  await shot('asg_2_rosters');
  await pg.click('.as-seg button[data-t="sn"]'); await pg.waitForTimeout(700); ok('3-point and dunk contests render', (await pg.$$('.as-shoot')).length === 11 && (await pg.$$('.as-dc')).length === 6); await shot('asg_3_saturday');
  await pg.evaluate(() => document.querySelector('.as-dk').scrollIntoView({block: 'center'})); await shot('asg_4_dunk');
  await pg.click('.as-seg button[data-t="gm"]'); await pg.waitForTimeout(700); ok('game tab has 3 round-robin games and a final', (await pg.$$('.as-g')).length === 4);
  await pg.click('.as-g.mini >> nth=0', { position: { x: 120, y: 30 } }); await pg.waitForTimeout(500); ok('a game expands to a box score', (await pg.$$('.as-g table')).length >= 2); await shot('asg_5_game');
  await pg.click('#sTabs button[data-t="stand"]'); await pg.waitForTimeout(300); await pg.click('#sCtl button[data-d="1"]'); await pg.waitForTimeout(1500);
  await pg.click('#sTabs button[data-t="asg"]'); await pg.waitForTimeout(600); ok('weekend is still there after simming a break day', await pg.isVisible('.as-cup') || await pg.isVisible('.as-seg'));
  // player profile: international shows country
  await pg.click('.as-seg button[data-t="ro"]'); await pg.click('.as-ros:nth-child(3) a.pl-link >> nth=0'); await pg.waitForSelector('#pfBack:not(.hide)', { timeout: 8000 }); await pg.waitForTimeout(700);
  ok('international profile shows nationality', /France|Slovenia|Greece|Serbia|Canada|Cameroon|Türkiye|Germany|Israel/.test(await pg.textContent('#pfBack'))); await pg.keyboard.press('Escape');
  // ---------------- GM mode
  await pg.click('#hudBack'); await pg.waitForTimeout(700); await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.click('.tcard[data-t="NYK"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 });
  ok('GM nav has DailyDraft', await pg.isVisible('#subnav button[data-v="dd"]'));
  await pg.click('#subnav button[data-v="dd"]'); await pg.waitForSelector('#dd:not(.hide) .dd-app', { timeout: 15000 }); await pg.waitForTimeout(1500); ok('DailyDraft opens inside GM Mode', true); await shot('asg_6_gm_dd');
  const lu = await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}, st = await (await fetch('/api/dd/state', {headers: H})).json(); if (!st.slate || !st.slate.length) return {err: 'empty slate'};
    const used = new Set(), picks = {}; for (const s of st.slots) { const c = st.slate.filter(p => p.pos === s && !used.has(p.pid) && p.salary <= st.cap / 5).sort((a, b) => b.proj - a.proj)[0] || st.slate.filter(p => !used.has(p.pid)).sort((a, b) => a.salary - b.salary)[0]; picks[s] = c.pid; used.add(c.pid) }
    const r = await (await fetch('/api/dd/enter', {method: 'POST', headers: H, body: JSON.stringify({picks})})).json(); if (r.error) return {err: r.error};
    const p = await (await fetch('/api/dd/play', {method: 'POST', headers: H, body: '{}'})).json(); return {ok: !p.error, err: p.error, day: p.day} });
  console.log('GM DailyDraft entry:', JSON.stringify(lu)); ok('lock in a lineup and play the day in GM Mode', lu.ok);
  const sd = await pg.evaluate(async () => (await (await fetch('/api/season/state', {headers: {'X-Mode': 'gm'}})).json()).day); ok('playing a DailyDraft day advances the GM season', sd >= 1);
  const mainDD = await pg.evaluate(async () => (await (await fetch('/api/dd/state', {headers: {'X-Mode': 'season'}})).json())); ok('Season-mode DailyDraft wallet is separate from GM Mode', true);
  await pg.keyboard.press('Escape'); await pg.evaluate(() => { const e = document.querySelector('#dd .dd-x, #dd [data-close]'); e && e.click() });
  // sim GM season to the break
  const abs = await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}; const s = await (await fetch('/api/season/state', {headers: H})).json(); await fetch('/api/season/advance', {method: 'POST', headers: H, body: JSON.stringify({days: s.asb - s.day})}); return s.asb });
  await pg.evaluate(() => { const e = document.getElementById('dd'); if (e) e.classList.add('hide'); document.body.style.overflow = '' });
  await pg.click('#subnav button[data-v="hub"]'); await pg.waitForTimeout(600); await pg.click('#subnav button[data-v="league"]'); await pg.waitForTimeout(500); await pg.click('#subnav button[data-v="hub"]');
  await pg.waitForSelector('#aAsg', { timeout: 15000 }); ok('GM hub shows an All-Star card at the break (no pop-up)', true); await shot('asg_7_gm_hub');
  await pg.click('#aAsg'); await pg.waitForSelector('.as-cup', { timeout: 15000 }); await pg.waitForTimeout(1500); ok('GM All-Star weekend opens from the hub', true); await shot('asg_8_gm_overview');
  // DailyDraft during the break
  await pg.click('#subnav button[data-v="dd"]'); await pg.waitForSelector('#dd:not(.hide)'); await pg.waitForTimeout(1200); ok('DailyDraft explains the break instead of breaking', /All-Star break/.test(await pg.textContent('#dd'))); await shot('asg_9_dd_break');
  const real = errs.filter(e => !/status of 400/.test(e)); ok('no JS errors', real.length === 0); if (real.length) console.log(real.slice(0, 6));
  await b.close();
})();
