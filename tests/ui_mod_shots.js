// Screenshots of the modded league: standings, awards, bracket, champion, leaders, All-Star, roster, profile. Needs server on PORT.
const { chromium } = require('playwright'); const P = process.env.PORT || 8811, S = process.env.SHOTS || '/tmp/shots/';
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = []; pg.on('pageerror', e => errs.push(e.message));
  const api = (p, body) => pg.evaluate(([p, body]) => fetch(p, body ? {method: 'POST', body: JSON.stringify(body)} : {}).then(r => r.json()), [p, body]);
  const tab = async (t, wait = 1200) => { await pg.click(`#sTabs button[data-t="${t}"]`); await pg.waitForTimeout(wait) };
  await pg.goto(`http://localhost:${P}/`); await pg.waitForTimeout(3800); await pg.screenshot({ path: S + '01_title.png' }); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.screenshot({ path: S + '02_menu.png' });
  await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 });
  if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'LAS'); await pg.fill('#sSeed', '303'); await pg.click('#sNew'); await pg.waitForTimeout(2500) }
  await api('/api/season/advance', {days: 'end'});
  await pg.evaluate(() => loadSeason()); await pg.waitForTimeout(1500);
  await tab('stand'); await pg.screenshot({ path: S + '03_standings.png' });
  await tab('awards', 1800); await pg.screenshot({ path: S + '04_awards_regular_season.png', fullPage: true });
  await tab('leaders'); await pg.screenshot({ path: S + '05_leaders.png' });
  await tab('mine', 1500); await pg.screenshot({ path: S + '06_stars_roster.png', fullPage: true });
  await api('/api/season/post', {mode: 'day'}); await api('/api/season/post', {mode: 'day'}); await api('/api/season/post', {mode: 'day'});
  await pg.evaluate(() => loadSeason()); await pg.waitForTimeout(1200);
  await tab('post', 1500); await pg.click('.seg button[data-v="bracket"]').catch(() => {}); await pg.waitForTimeout(700); await pg.screenshot({ path: S + '07_playoff_bracket_r1.png', fullPage: true });
  await api('/api/season/post', {mode: 'end'}); await pg.evaluate(() => loadSeason()); await pg.waitForTimeout(1800);
  await tab('post', 1500); await pg.click('.seg button[data-v="bracket"]').catch(() => {}); await pg.waitForTimeout(700); await pg.screenshot({ path: S + '08_finals_champion_bracket.png', fullPage: true });
  await tab('recap', 1800); await pg.screenshot({ path: S + '09_finals_recap_champion.png', fullPage: true });
  await tab('awards', 1800); await pg.screenshot({ path: S + '10_awards_final_with_finals_mvp.png', fullPage: true });
  await tab('asg', 1800).catch(() => {}); await pg.screenshot({ path: S + '11_all_star.png', fullPage: true });
  await tab('awards', 1200); const nm = await pg.$('#sAwards .pl, #sAwards [data-pid], #sAwards a'); if (nm) { await nm.click(); await pg.waitForTimeout(1500); await pg.screenshot({ path: S + '12_player_profile_mvp.png' }) }
  console.log('done; JS errors:', errs.length ? errs.slice(0, 3) : 'none'); await b.close();
})();
