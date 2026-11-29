// Sprint (the user, 2026-11-29): holding sprint (Left Shift) while running forward builds the run up to +50% on an eased
// ~0.4 s curve, fades in ~0.2 s, and does nothing on a strafe or a backpedal. Same numbers as the Unity edition
// (tools/simtest `sprint`).
import { World, SPRINT_BOOST } from '../../src/game/World';
import type { Actor } from '../../src/game/Actor';
import { IN_BITS } from '../../src/net/codec';

const DT = 1 / 60;
const OX = -10, OZ = -12;     // the clear lane of the training grounds (see kit.test.ts)
function place(w: World, id: string): Actor {
  const a = w.addHero(id, 'zenith');
  const x = OX, z = OZ;
  a.pos = { x, y: Math.max(0, w.level.groundAt(x, z, 30)), z }; a.vel = { x: 0, y: 0, z: 0 };
  a.yaw = a.input.yaw = 0; a.clear('spawnprot');
  return a;
}
function run(w: World, a: Actor, secs: number, mx: number, mz: number, sprint: boolean) {
  for (let i = 0; i < Math.round(secs / DT); i++) { a.input.mx = mx; a.input.mz = mz; a.input.sprint = sprint; w.step(DT); w.events.length = 0; }
  return Math.hypot(a.vel.x, a.vel.z);
}

describe('Sprint', () => {
  it('builds the run up to +50% while held, accelerating all the way, and fades when let go', () => {
    const w = new World('training', 'training'), k = place(w, 'kaien'), b = k.def.speed;
    const base = run(w, k, 1, 0, 1, false);
    expect(base).toBeCloseTo(b, 1);
    const s1 = run(w, k, 0.1, 0, 1, true), s2 = run(w, k, 0.1, 0, 1, true), s3 = run(w, k, 0.2, 0, 1, true);
    expect(s1).toBeGreaterThan(base); expect(s2).toBeGreaterThan(s1); expect(s3).toBeGreaterThan(s2);
    const full = run(w, k, 0.6, 0, 1, true);
    expect(full / b).toBeCloseTo(1 + SPRINT_BOOST, 2);
    expect(k.sv.sprint).toBe(1);
    const off = run(w, k, 0.5, 0, 1, false);
    expect(off).toBeCloseTo(b, 1);
    expect(k.sv.sprint).toBeUndefined();
  });

  it('does not sprint on a strafe or a backpedal; a forward diagonal does', () => {
    const w = new World('training', 'training');
    const s = place(w, 'kaien');
    expect(run(w, s, 1, 1, 0, true)).toBeCloseTo(s.def.speed, 1);
    const bk = place(w, 'seiran');
    expect(run(w, bk, 1, 0, -1, true)).toBeCloseTo(bk.def.speed * 0.9, 1);
    const d = place(w, 'mirei');
    expect(run(w, d, 1, -1, 1, true) / d.def.speed).toBeCloseTo(1 + SPRINT_BOOST, 2);
  });

  it('rides the input packets as bit 12', () => {
    expect(IN_BITS.indexOf('sprint')).toBe(12);
  });
});
