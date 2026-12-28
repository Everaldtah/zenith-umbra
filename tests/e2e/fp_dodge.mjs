// First-person dodge and sprint: camera roll and hands, headless. node tests/e2e/fp_dodge.mjs [port] [query]
import puppeteer from 'puppeteer-core';
const [port = '4173', query = ''] = process.argv.slice(2);
setTimeout(() => { console.log('HARD TIMEOUT'); process.exit(2); }, 80000);
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new', args: ['--use-angle=d3d11'], defaultViewport: { width: 960, height: 540 } });
const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
await p.goto(`http://localhost:${port}/play.html${query}`, { waitUntil: 'domcontentloaded' }); await p.waitForFunction(() => !!window.__zu?.menu, { timeout: 30000 });
p.evaluate(() => { const M = window.__zu.menu; M.queue = null; M.mode = 'skirmish'; M.map = 'amatsu'; M.hero = 'raijin'; M.launch(); });
await p.waitForFunction(() => window.__zu.game?.match?.player && window.__zu.game.running, { timeout: 40000 });
await new Promise(r => setTimeout(r, 2500));
const out = await p.evaluate(async () => {
  const g = window.__zu.game, me = g.match.player, roll = [], fov = [];
  const sample = async ms => { const t = performance.now(); while (performance.now() - t < ms) { await new Promise(r => requestAnimationFrame(r)); roll.push(+(g.dodgeRoll * 57.3).toFixed(2)); fov.push(+g.camera.fov.toFixed(1)); } };
  g.view = 'first'; await sample(200); const rest = roll.at(-1), f0 = fov.at(-1);
  const cy = Math.cos(me.yaw), sy = Math.sin(me.yaw), V = 30;
  me.forced = { vx: cy * V, vy: 0, vz: -sy * V, until: g.match.world.time + 0.25, kind: 'lunge', ignoreGravity: true };
  await sample(250); const peak = Math.max(...roll), f1 = Math.max(...fov); await sample(1200);
  return { rest, peak, min: Math.min(...roll), end: roll.at(-1), f0, f1 };
});
await p.screenshot({ path: 'tests/e2e/shots/fp_dodge.png' });
console.log(JSON.stringify(out), 'errors', errs); await b.close(); process.exit(0);
