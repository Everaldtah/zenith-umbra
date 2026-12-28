// Deterministic motion strips: the real CharacterView stepped at a fixed 60 Hz (no wall clock), chosen frames rendered and
// tiled, plus numbers: foot slide while planted (leg lengths / s, mean over the grounded frames), step cadence, torso lean,
// and for melee the frame the fist / blade is furthest ahead. Runs headless, opens no window.
//   node tests/e2e/motion_strip.mjs <outdir> <heroes> <moves> [query]
//   moves: run sprint diag strafe back stop | dodge_f dodge_b dodge_l dodge_r roll | punch combo punchrun
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
const [out = 'tests/e2e/shots/motion', heroes = 'raijin', moves = 'run', query = ''] = process.argv.slice(2);
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new', protocolTimeout: 240000,
  args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--window-size=1200,800'], defaultViewport: { width: 1200, height: 800 } });
const p = await b.newPage();
const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/404/.test(m.text())) errs.push(m.text().slice(0, 200)); });
await p.goto(`http://localhost:${process.env.ZU_PORT ?? 5231}/play.html${query}`, { waitUntil: 'domcontentloaded', timeout: 180000 });
await p.waitForFunction(() => !!window.__zu?.menu, { timeout: 90000 });
await p.evaluate(() => window.__zu.menu.viewer());
await p.waitForFunction(() => !!window.__zu?.viewer, { timeout: 30000 });
await new Promise(r => setTimeout(r, 4000));
fs.mkdirSync(out, { recursive: true });
const report = [];
for (const id of heroes.split(',')) {
  await p.evaluate(id => { const v = window.__zu.viewer; v.__frame ??= v.frame; v.frame = () => {}; v.select(id); }, id);
  await p.waitForFunction(() => { const v = window.__zu.viewer; return v.view?.real; }, { timeout: 60000 }).catch(() => {});
  await new Promise(r => setTimeout(r, 1200));
  for (const move of moves.split(',')) {
    const r = await p.evaluate((id, move) => {
      const V = window.__zu.viewer, a = V.actor, view = V.view, DT = 1 / 60, S = a.def.speed;
      const an = view.anim, legM = an.legLen * (view.scaleFit ?? 1);
      let T = 100; a.forced = null; a.vel = { x: 0, y: 0, z: 0 }; a.pos.x = a.pos.y = a.pos.z = 0; a.yaw = 0; a.pitch = 0; a.grounded = true; a.sv.sprint = 0;
      for (const k of ['attackAt', 'castAt', 'hitAt', 'jumpAt', 'landAt']) a.anim[k] = -9;
      const DIR = { f: [0, 1], b: [0, -1], l: [1, 0], r: [-1, 0] };
      const side = !/^(dodge_[lr]|strafe|diag|punch|combo)/.test(move);
      const v3 = new view.group.position.constructor(), P = n => an.bones[n].getWorldPosition(v3).clone();
      const cam = V.camera, H = a.height;
      const shots = [], slide = [], contacts = [], lean = [], hands = []; let prev = null, down = [false, false];
      const step = (vx, vz) => {
        a.vel = { x: vx, y: a.vel.y, z: vz }; a.pos.x += vx * DT; a.pos.z += vz * DT; T += DT;
        view.update(DT, T, { team: a.team, sees: () => true }); view.group.updateMatrixWorld(true);
      };
      const shoot = () => {
        const x = a.pos.x, z = a.pos.z, r = H * 2.5;
        if (side) cam.position.set(x - r * 1.05, H * 0.6, z + r * 0.35); else cam.position.set(x + r * 0.55, H * 0.68, z + r);
        cam.lookAt(x, H * 0.48, z); cam.aspect = V.stage.clientWidth / V.stage.clientHeight; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        V.rimv = view.rim.value = 0; V.renderer.render(V.scene, cam);
        const c = V.renderer.domElement, s = document.createElement('canvas'); s.width = s.height = 340; const g = s.getContext('2d');
        g.fillStyle = '#3a4152'; g.fillRect(0, 0, 340, 340); const q = Math.min(c.width, c.height); g.drawImage(c, (c.width - q) / 2, (c.height - q) / 2, q, q, 0, 0, 340, 340);
        shots.push(s.toDataURL('image/png').slice(22));
      };
      const probe = () => {
        const f = [P('foot_L'), P('foot_R')], hp = P('hips'), ch = P('chest');
        lean.push(Math.atan2(ch.z - hp.z, ch.y - hp.y) * 57.3);
        const g0 = an.footY * (view.scaleFit ?? 1);
        if (prev) for (let i = 0; i < 2; i++) {
          const isDown = f[i].y - g0 < 0.07 * legM && prev[i].y - g0 < 0.07 * legM;
          if (isDown) slide.push(Math.hypot(f[i].x - prev[i].x, f[i].z - prev[i].z) / DT / legM);
          if (isDown && !down[i]) contacts.push(T); down[i] = isDown;
        }
        prev = f;
      };
      const sp = /^(sprint)$/.test(move) ? S * 1.5 : S;
      const loco = { run: [0, 1], sprint: [0, 1], diag: [0.707, 0.707], strafe: [1, 0], back: [0, -1] }[move];
      if (loco) {
        if (move === 'sprint') a.sv.sprint = 1;
        for (let i = 0; i < 90; i++) step(loco[0] * sp, loco[1] * sp);
        for (let i = 0; i < 90; i++) { step(loco[0] * sp, loco[1] * sp); probe(); if (i < 50 && i % 5 === 0) shoot(); }
      } else if (move === 'stop') {
        for (let i = 0; i < 60; i++) step(0, S);
        for (let i = 0; i < 40; i++) { const k = Math.max(0, 1 - i / 7); step(0, S * k); if (i % 4 === 0) shoot(); }
      } else if (move.startsWith('dodge') || move === 'roll') {
        const d = move === 'roll' ? [1, 0] : DIR[move.slice(-1)];
        for (let i = 0; i < 60; i++) step(d[0] * S * 0.6, d[1] * S * 0.6);
        const dur = move === 'roll' ? 0.3 : 0.18, dist = move === 'roll' ? 5 : 7, V0 = dist / dur;
        a.anim.castAt = T; a.anim.castId = a.def.ability1.id;
        a.forced = { vx: d[0] * V0, vy: 0, vz: d[1] * V0, until: T + dur, kind: move === 'roll' ? 'roll' : 'lunge' };
        for (let i = 0; i < 40; i++) {
          const on = T < a.forced?.until; if (!on) a.forced = null;
          const k = on ? V0 : 0; step(d[0] * k, d[1] * k);
          if (i < 12 ? i % 2 === 0 : i % 7 === 0) shoot();
        }
      } else {
        const run = move === 'punchrun', kind = move === 'combo' ? 'primary' : 'punch', every = kind === 'punch' ? 0.9 : 1 / Math.max(0.1, a.def.primary.rate);
        for (let i = 0; i < 60; i++) step(0, run ? S : 0);
        for (let n = 0; n < 3; n++) {
          a.anim.attackAt = T; a.anim.attackKind = kind; a.anim.attackSide = -a.anim.attackSide;
          let best = -9, at = 0; const N = Math.round(every * 60);
          for (let i = 0; i < N; i++) {
            step(0, run ? S : 0);
            const c = P('chest'), z = Math.max(P('hand_L').z, P('hand_R').z) - c.z; if (z > best + 0.004) { best = z; at = i + 1; }
            if ([0, 2, 4, 6, 9, 13, 18, 24, 32, 42].slice(0, 5).includes(i)) shoot();
          }
          hands.push(at);
        }
      }
      const avg = l => l.length ? l.reduce((x, y) => x + y, 0) / l.length : NaN;
      const gaps = contacts.slice(1).map((t, i) => t - contacts[i]).filter(g => g > 0.05);
      return { shots, clip: an.clip?.clipName, info: { slide: +avg(slide).toFixed(2), stepS: +avg(gaps).toFixed(3), lean: +avg(lean).toFixed(1), leanMax: +Math.max(...lean, -99).toFixed(1), contactFrames: hands } };
    }, id, move);
    const tmp = `${out}/tmp_${process.pid}`; fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true });
    r.shots.forEach((s, i) => fs.writeFileSync(`${tmp}/${i}.png`, Buffer.from(s, 'base64')));
    execFileSync('python', ['tests/e2e/tile.py', `${out}/${id}_${move}.png`, '5', '300', tmp]); fs.rmSync(tmp, { recursive: true, force: true });
    const line = `${id} ${move} ${JSON.stringify(r.info)}`; report.push(line); console.log(line);
  }
}
fs.writeFileSync(`${out}/report.txt`, report.join('\n'));
console.log('errors', [...new Set(errs)].slice(0, 6));
await b.close();
