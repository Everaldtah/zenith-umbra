// Combat motion: the timelines behind the run, the dodge and the quick melee, shared by the Animator, the clip layer and the
// first-person view (Unity: Assets/ZU/Game/Anim/CombatMotion.cs - keep the numbers the same). docs/research/combat_motion_study.md
// Pure functions of time and direction: no state, no THREE, so unit tests can walk every curve.

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth01 = (x: number) => { const u = clamp01(x); return u * u * (3 - 2 * u); };

// ---------------------------------------------------------------- the run
/** Stride and cadence share the work of keeping up with the body (Unreal's stride warping, Lyra's trade-off): a clip that has
 *  to travel `need` times its own speed takes need^STRIDE_SHARE of it as a longer step and the rest as a faster one. */
export const STRIDE_SHARE = 0.35, STRIDE_MIN = 0.8, STRIDE_MAX = 1.45;
/** the most a gait may outrun its clip's own cadence; a sprint may go SPRINT_RATE further (past it the legs churn) */
export const MAX_RATE = 1.45, SPRINT_RATE = 1.3;
/** need = body speed / clip speed -> { rate: playback rate, stride: foot travel scale }; rate * stride = need unless both cap */
export function strideWarp(need: number, cap = MAX_RATE): { rate: number; stride: number } {
  const s = Math.max(STRIDE_MIN, Math.min(STRIDE_MAX, Math.pow(Math.max(1e-3, need), STRIDE_SHARE)));
  const rate = Math.min(cap, need / s);
  return { rate, stride: Math.max(STRIDE_MIN, Math.min(STRIDE_MAX, need / Math.max(1e-3, rate))) };
}
/** Orientation warping: between a forward (or backward) loop and a strafe the legs run the straight loop turned toward the
 *  travel, and only near the pure strafe change to the strafe loop. x = angle off the straight loop / the gap to the strafe
 *  -> the strafe loop's share. (A plain 50/50 mix of the two on a diagonal gave short, mushy steps.) */
export const strafeShare = (x: number) => smooth01((x - 0.58) / 0.34);
/** how much of the sprint loop shows at `boost` x the hero's own run speed */
export const sprintShare = (boost: number) => smooth01((boost - 1.08) / 0.3);
/** a body turning at yawRate (rad/s, + = to its left) while moving at speed (m/s) banks into the turn: lean to the left, rad */
export const bankAngle = (speed: number, yawRate: number) => Math.max(-0.2, Math.min(0.2, speed * yawRate / 9.8 * 0.3));
/** foot pitch over the gait of a leg (procedural gait): heel strikes toes up, rolls flat, pushes off the toes, points while it
 *  recovers. ph = the leg's phase, stance first; + = toes down (radians, scaled by how fast the body runs) */
export function footRoll(ph: number, duty: number, run: number): number {
  if (ph < duty) {
    const u = ph / duty;
    return (u < 0.18 ? -0.3 * (1 - u / 0.18) : u > 0.6 ? 0.75 * smooth01((u - 0.6) / 0.4) : 0) * (0.4 + 0.6 * run);
  }
  const u = (ph - duty) / (1 - duty);
  return (0.75 + (-0.3 - 0.75) * smooth01(u * 1.15)) * (0.4 + 0.6 * run);
}
/** swing-foot height 0..1: a run whips the heel up behind the body early and carries it low into the landing */
export const swingLift = (u: number, run: number) => Math.sin(Math.PI * Math.pow(clamp01(u), 1 - 0.32 * run));

// ---------------------------------------------------------------- the dodge
/** forced moves that are a dodge or a dash the body performs (charges, pulls and knocks have their own poses) */
export const DODGE_KINDS: ReadonlySet<string> = new Set(['lunge', 'flashstep', 'roll', 'dash']);
/** a dodge or dash under way: which way it goes in the body's own frame (unit; x = the character's left, z = ahead) */
export function dodgeOf(a: { yaw: number; forced: { vx: number; vz: number; kind: string } | null }): { x: number; z: number; kind: string } | undefined {
  const f = a.forced;
  if (!f || !DODGE_KINDS.has(f.kind)) return undefined;
  const l = Math.hypot(f.vx, f.vz);
  if (l < 0.5) return undefined;
  const cy = Math.cos(a.yaw), sy = Math.sin(a.yaw);
  return { x: (f.vx * cy - f.vz * sy) / l, z: (f.vx * sy + f.vz * cy) / l, kind: f.kind };
}
export const DODGE = {
  LEAN: 0.44,          // radians the body throws itself along the dodge
  LEAN_BACK: 0.26,     // ...less when it goes backwards (the eyes stay on the fight)
  DROP: 0.13,          // hips down, leg lengths
  REACH: 0.42,         // the leading foot ahead of the hips, leg lengths
  TRAIL: 0.5,          // the pushing foot left behind
  BRACE: 0.34,         // seconds the landing takes to absorb
};
/** the brace after a dodge, t seconds from its end: 1 as the lead foot digs in, through a counter-lean, to rest */
export function braceAt(t: number): number {
  if (t < 0 || t >= DODGE.BRACE) return 0;
  return t < 0.05 ? smooth01(t / 0.05) : 1 - smooth01((t - 0.05) / (DODGE.BRACE - 0.05));
}

// ---------------------------------------------------------------- the quick melee
/** The simulation deals the damage on the frame of the press, so the fist has to be there as soon as an eye can follow it:
 *  one short load, contact on the 4th frame at 60 fps, three frames held on the hit, then a slower recovery. */
export const JAB = { HIT: 0.067, HOLD: 0.05, END: 0.46 };
type Key = [number, number];
function keyed(K: Key[], t: number): number {
  if (t <= K[0][0]) return K[0][1];
  for (let i = 1; i < K.length; i++) if (t < K[i][0]) {
    const u = (t - K[i - 1][0]) / (K[i][0] - K[i - 1][0]);
    return K[i - 1][1] + (K[i][1] - K[i - 1][1]) * u * u * (3 - 2 * u);
  }
  return K[K.length - 1][1];
}
/** the kinetic chain, ground up: the hips fire first, the chest a frame later, the fist last; -: loaded, 1: through the target */
export const jabHips = (t: number) => keyed([[0, 0], [0.018, -0.35], [0.05, 1], [0.117, 1.08], [0.24, 0.45], [0.42, 0]], t);
export const jabChest = (t: number) => keyed([[0, 0], [0.026, -0.4], [0.06, 1], [0.117, 1.1], [0.25, 0.4], [0.44, 0]], t);
export const jabFist = (t: number) => keyed([[0, 0.05], [0.026, -0.12], [JAB.HIT, 1], [JAB.HIT + JAB.HOLD, 1.02], [0.2, 0.72], [JAB.END, 0]], t);
/** the arm belongs to the strike (0..1): on at once, handed back over the recovery */
export const jabWeight = (t: number) => t < 0 || t >= JAB.END ? 0 : t < 0.2 ? Math.min(1, 0.4 + t / 0.03) : 1 - smooth01((t - 0.2) / (JAB.END - 0.2));
export type Strike = 'straight' | 'hook' | 'backfist';
export const STRIKES: Strike[] = ['straight', 'hook', 'backfist'];
/** the left fist on its way, in the chest's frame off the left shoulder, arm lengths (x = the character's left, y up, z ahead) */
export function strikeHand(kind: Strike, t: number): [number, number, number] {
  const e = jabFist(t), u = clamp01(e), back = Math.max(0, -e);
  if (kind === 'hook') {
    // round from the outside, level with the chin, through the centre line
    const a = 1.5 - 2.05 * u, r = 0.5 + 0.36 * Math.sin(u * Math.PI * 0.62);
    return [Math.sin(a) * r, -0.18 + 0.2 * u, Math.cos(a) * r * 0.95 + 0.1 * u - back * 0.6];
  }
  if (kind === 'backfist') {
    // loaded across the body, whipped out flat along the front
    const a = -0.95 + 1.02 * u, r = 0.42 + 0.54 * u;
    return [Math.sin(a) * r, -0.2 + 0.2 * u, Math.cos(a) * r - back * 0.5];
  }
  return [0.12 - 0.3 * u, -0.34 + 0.32 * u, 0.24 + 0.74 * u - back * 1.2];
}
/** which way the hips and chest turn into it (+: the left side comes forward) */
export const strikeTwist = (kind: Strike) => kind === 'backfist' ? 0.75 : kind === 'hook' ? -1.15 : -1;

// ---------------------------------------------------------------- weapon swings (clips)
/** A swing clip re-timed for a game: `contact` (clip seconds of the blow) lands `hit` real seconds after the press, holds a
 *  beat, and the rest plays out decelerating by `total`. Never faster than 3.2x into the blow: a longer wind-up is entered
 *  part-way. Returns the clip time at `t` real seconds. */
export const SWING_HOLD = 0.045;
export const swingHit = (attackTime: number) => Math.max(0.06, Math.min(0.1, attackTime * 0.2));
export function swingTime(t: number, contact: number, hit: number, total: number, dur: number): number {
  const from = Math.max(0, contact - 3.2 * hit);
  if (t < hit) { const u = clamp01(t / hit); return from + (contact - from) * Math.pow(u, 1.35); }
  if (t < hit + SWING_HOLD) return Math.min(dur, contact + 0.02 * (t - hit) / SWING_HOLD);
  const u = clamp01((t - hit - SWING_HOLD) / Math.max(0.05, total - hit - SWING_HOLD));
  const c = Math.min(dur, contact + 0.02);
  return c + (dur - c) * (1 - Math.pow(1 - u, 1.6));
}
/** hips and body driven through a swing, 0..1..0 around the blow */
export const swingDrive = (t: number, hit: number) => t < 0 ? 0 : t < hit ? smooth01(t / hit) : Math.max(0, 1 - smooth01((t - hit - SWING_HOLD) / 0.3));
