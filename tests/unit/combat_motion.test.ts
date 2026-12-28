import { describe, expect, it } from 'vitest';
import { DODGE, JAB, STRIKES, bankAngle, braceAt, dodgeOf, footRoll, jabChest, jabFist, jabHips, jabWeight, sprintShare, strafeShare, strideWarp, strikeHand, swingHit, swingTime } from '../../src/render/CombatMotion';

describe('combat motion', () => {
  it('stride and cadence together cover the ground: no foot slide until both cap', () => {
    for (let need = 0.6; need <= 2.05; need += 0.05) { const w = strideWarp(need); expect(w.rate * w.stride).toBeCloseTo(need, 2); expect(w.rate).toBeLessThanOrEqual(1.45); }
    expect(strideWarp(5).stride).toBeLessThanOrEqual(1.45);
    expect(strideWarp(1)).toEqual({ rate: 1, stride: 1 });
  });
  it('a 45 degree run is the straight loop turned; the strafe loop only near the strafe', () => {
    expect(strafeShare(0.5)).toBe(0); expect(strafeShare(1)).toBe(1);
    expect(sprintShare(1)).toBe(0); expect(sprintShare(1.5)).toBe(1);
  });
  it('the kinetic chain fires hips, chest, fist, and lands by the 4th frame', () => {
    const peak = (f: (t: number) => number) => { for (let t = 0; t < 0.3; t += 0.001) if (f(t) >= 0.99) return t; return 9; };
    expect(peak(jabHips)).toBeLessThan(peak(jabChest)); expect(peak(jabChest)).toBeLessThan(peak(jabFist));
    expect(peak(jabFist)).toBeLessThanOrEqual(4.05 / 60);
    expect(jabFist(JAB.HIT + JAB.HOLD)).toBeGreaterThan(0.99);
    expect(jabWeight(JAB.END)).toBe(0); expect(jabFist(JAB.END)).toBeCloseTo(0, 5);
  });
  it('every strike ends in front of the body, near full reach, and moves continuously', () => {
    for (const k of STRIKES) {
      const h = strikeHand(k, JAB.HIT), r = Math.hypot(...h);
      expect(h[2]).toBeGreaterThan(0.65); expect(r).toBeLessThanOrEqual(1.06);
      let p = strikeHand(k, 0);
      for (let t = 1 / 240; t < JAB.END; t += 1 / 240) { const q = strikeHand(k, t); expect(Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2])).toBeLessThan(0.3); p = q; }
    }
  });
  it('a dodge knows its direction in the body frame, and only dodges count', () => {
    const f = (kind: string, vx: number, vz: number, yaw = 0) => dodgeOf({ yaw, forced: { vx, vz, kind } });
    expect(f('lunge', 10, 0)).toMatchObject({ x: 1, z: 0 });
    const d = f('roll', 10, 0, Math.PI / 2)!; expect(d.x).toBeCloseTo(0); expect(d.z).toBeCloseTo(1);
    expect(f('knock', 10, 0)).toBeUndefined(); expect(dodgeOf({ yaw: 0, forced: null })).toBeUndefined();
    expect(braceAt(-1)).toBe(0); expect(braceAt(0.05)).toBeCloseTo(1); expect(braceAt(DODGE.BRACE)).toBe(0);
  });
  it('swings land their contact frame on time and never run backwards', () => {
    const hit = swingHit(0.5); expect(swingTime(hit, 0.4, hit, 0.5, 1)).toBeCloseTo(0.4);
    let p = -1; for (let t = 0; t <= 0.5; t += 0.005) { const q = swingTime(t, 0.4, hit, 0.5, 1); expect(q).toBeGreaterThanOrEqual(p); p = q; }
    expect(p).toBeCloseTo(1, 1);
  });
  it('banks into turns within limits; the foot rolls heel to toe', () => {
    expect(bankAngle(6, 2)).toBeGreaterThan(0); expect(Math.abs(bankAngle(20, 30))).toBeLessThanOrEqual(0.2);
    expect(footRoll(0, 0.4, 1)).toBeLessThan(0); expect(footRoll(0.39, 0.4, 1)).toBeGreaterThan(0.5);
  });
});
