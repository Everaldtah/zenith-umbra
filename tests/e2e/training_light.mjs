// How bright is a map on screen? Mean luminance and the share of near-white pixels from fixed views, headless.
//   node tests/e2e/training_light.mjs [port] [map] [tag]
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
const [port = '5231', map = 'training', tag = 'now'] = process.argv.slice(2);
setTimeout(() => { console.log('HARD TIMEOUT'); process.exit(2); }, 100000);
const OUT = 'tests/e2e/shots/light'; fs.mkdirSync(OUT, { recursive: true });
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new', args: ['--use-angle=d3d11'], defaultViewport: { width: 1280, height: 720 } });
const p = await b.newPage(); p.on('pageerror', e => { if (!/Pointer/.test(e.message)) console.log('ERR', e.message); });
await p.goto(`http://localhost:${port}/play.html`, { waitUntil: 'domcontentloaded' }); await p.waitForFunction(() => !!window.__zu?.game, { timeout: 40000 });
await p.evaluate(m => { window.__zu.game.start({ mode: m === 'training' ? 'training' : 'skirmish', map: m, hero: 'raijin' }); }, map);
await p.waitForFunction(() => window.__zu.game.running && window.__zu.game.match?.player, { timeout: 60000 });
await p.evaluate(() => { window.__zu.menu?.close?.(); window.__zu.game.view = 'third'; });
for (const [i, yaw] of [Math.PI / 2, 0, -2.4].entries()) {
  await p.evaluate(y => { const m = window.__zu.game.match.player; m.yaw = y; m.pitch = 0; m.hp = 1e5; }, yaw); await new Promise(r => setTimeout(r, i ? 900 : 3500));
  const png = await p.screenshot(); fs.writeFileSync(`${OUT}/${map}_${tag}_${i}.png`, png);
  const [mean, white] = execFileSync('python', ['-c', "import sys;from PIL import Image;h=Image.open(sys.argv[1]).convert('L').crop((0,120,1280,600)).histogram();n=sum(h);print(sum(i*c for i,c in enumerate(h))/n,100*sum(h[236:])/n)", `${OUT}/${map}_${tag}_${i}.png`], { encoding: 'utf8' }).split(' ').map(Number);
  console.log(`${map} ${tag} view ${i}: mean ${mean.toFixed(0)}/255, near-white ${white.toFixed(1)}%`);
}
await b.close(); process.exit(0);
