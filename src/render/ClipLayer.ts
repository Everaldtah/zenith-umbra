// Per-character clip layer: turns gameplay state into a blended PoseClip pose for the Animator.
//  - base: idle <-> 8-way locomotion blend space (gait by speed, direction by velocity), phase-synced across clips and
//    advanced by DISTANCE travelled (playback rate = body speed / clip speed), so planted feet don't slide
//  - airborne: jump loop; one-shots: jump start, land, rolls / dashes / flips / vaults (full body), melee combos (split
//    hits, advanced per swing), punches, casts, throws, hit reactions (upper body), deaths (full body, held)
// The Animator keeps its procedural layer on top (aim pitch, recoil, flinch, hammer, IK feet, springs) and falls back
// to it wherever the library has no clip.
import * as THREE from 'three';
import { contactTime, type ClipLibrary, type Slot } from './ClipLibrary';
import { MAX_RATE, SPRINT_RATE, strideWarp, sprintShare, swingHit, swingTime } from './CombatMotion';
import { Pose, samplePose, accumulate, type PoseClip } from './Retarget';
import { RT, RT_INDEX, type RtBone } from './Rig';

export const UPPER: RtBone[] = ['spine', 'chest', 'neck', 'head', 'shoulder_L', 'upperarm_L', 'forearm_L', 'hand_L', 'shoulder_R', 'upperarm_R', 'forearm_R', 'hand_R'];
const UPPER_I = new Set(UPPER.map(b => RT_INDEX[b]));

/** ability -> the clip slots that sell it (first one the library has wins); everything else casts */
export const CAST_SLOT: Record<string, Slot[]> = {
  pilotroll: ['roll', 'dash'], sunhop: ['flip', 'vault', 'jump_start'], flashstep: ['dash', 'slide'], shadowstep: ['dash', 'flip'],
  spiritstep: ['flip', 'dash'], thousandcuts: ['dash', 'melee'], chain: ['throw', 'cast'], marionette: ['cast', 'throw'],
  reveal: ['shoot', 'cast'], hundredsuns: ['cast'], parry: ['block', 'cast'], veil: ['cast'], judgment: ['cast'], asura: ['cast'],
  crescent: ['throw', 'cast'], recall: ['cast'], warcall: ['cast'],
};
// upper-body moves that also own the legs while standing still (the stance of a swing, cast or throw)
const STANCE: Set<Slot> = new Set(['melee', 'cast', 'throw', 'punch', 'block']);
const FULL: Set<Slot> = new Set(['roll', 'dash', 'slide', 'vault', 'flip', 'jump_start', 'land', 'death', 'stun']);
// seconds each one-shot should take in game (its clip is time-scaled into this, within limits)
const TARGET: Partial<Record<Slot, number>> = { punch: 0.42, hit: 0.4, jump_start: 0.3, land: 0.35, roll: 0.55, dash: 0.35, slide: 0.45, flip: 0.7, vault: 0.6, cast: 0.6, throw: 0.55, shoot: 0.35, block: 1.2 };

export interface ClipInput { speed: number; angle: number; moveBlend: number; airBlend: number; eligible: boolean; /** body speed / the hero's own run speed (a sprint: up to 1.5) */ boost?: number; }
export interface LayerOut {
  pose: Pose;
  legs: number;        // hips / legs / feet
  torso: number;       // spine .. head
  armsLoco: number;    // arms from idle / locomotion (the Animator lowers this while a weapon is held ready)
  armsAction: number;  // arms owned by a one-shot (melee combo, punch, cast): beats procedural aim reach
  loco: number;        // share of the base pose that is locomotion (feet lock on contacts)
  action: string;      // slot of the running one-shot, '' if none
  clipName: string;
  stride: number;      // foot travel scale along the move (stride warping)
  yaw: number;         // the legs turned toward the travel (orientation warping), radians
  sprint: number;      // share of the sprint loop
  turn: number;        // a directional one-shot (roll, dash): the whole pose turned this far, radians x its weight
}

interface Action { clip: PoseClip; slot: Slot; t: number; rate: number; full: boolean; w: number; hold: boolean; turn: number; /** a re-timed swing: contact (clip s), hit, total (real s) */ swing?: { contact: number; hit: number; total: number }; rt: number; }

/** inertialized transitions: the half-life (s) the pose jump of a cut decays with (critically damped, from rest) */
export const INERT_HALFLIFE = 0.1;
const INERT_Y = 2 * Math.LN2 / INERT_HALFLIFE;
/** the share of a pose jump still left t seconds after the cut: x(t) = (1 + y t) e^(-y t) (a critically damped spring
 *  released from rest - Bollo's inertialization, GDC 2018, in D. Holden's spring form; theorangeduck.com, MIT) */
export const inertDecay = (t: number) => (1 + INERT_Y * t) * Math.exp(-INERT_Y * t);
const _qi = new THREE.Quaternion(), _qo = new THREE.Quaternion();

export class ClipLayer {
  private base = new Pose(); private tmp = new Pose(); private act = new Pose();
  phase = 0; idleT = 0;
  action: Action | null = null;
  combo = 0;
  private lastMelee = -9;
  private prev = { attack: 9, cast: 9, hit: 9, jump: 9, land: 9, reload: 0 };
  private death: PoseClip | null = null;
  private out: LayerOut = { pose: this.base, legs: 0, torso: 0, armsLoco: 0, armsAction: 0, loco: 0, action: '', clipName: '', stride: 1, yaw: 0, sprint: 0, turn: 0 };
  // inertialization: the pose handed out last frame, and the jump a cut opened (decayed to nothing over ~0.3 s)
  private last = new Pose(); private lastOk = false; private cut = false;
  private off = { q: RT.map(() => new THREE.Quaternion()), p: RT.map(() => new THREE.Vector3()), d: RT.map(() => new THREE.Vector3()), on: new Uint8Array(RT.length), t: 9 };

  constructor(public lib: ClipLibrary, public seed = 0, public hero = '') {}

  private pick(slot: Slot, i = this.seed): PoseClip | null { const l = this.lib.get(slot, this.hero); return l.length ? l[((i % l.length) + l.length) % l.length] : null; }

  private start(slot: Slot, clip: PoseClip | null, target?: number, hold = false, turn = 0) {
    if (!clip) return;
    // a one-shot cutting into another that still shows: the pose would jump - inertialize it
    if (this.action && this.action.w > 0.05) this.cut = true;
    const want = target ?? TARGET[slot] ?? clip.duration;
    const rate = Math.min(2.2, Math.max(0.6, clip.duration / Math.max(0.05, want)));
    this.action = { clip, slot, t: 0, rate, full: FULL.has(slot), w: 0, hold, turn, rt: 0 };
    if (slot === 'melee') this.action.swing = { contact: contactTime(clip), hit: swingHit(want), total: want };
  }

  /** drop the running one-shot (the cut is inertialized) */
  private cancel() { if (this.action && this.action.w > 0.05) this.cut = true; this.action = null; }

  update(s: {
    dt: number; time: number; attackAge: number; attackKind: string; castAge: number; castId: string; hitAge: number; jumpAge: number; landAge: number;
    melee?: boolean; hammer?: boolean; stunned: boolean; dead?: boolean; deathAge?: number; attackTime?: number; grounded: boolean;
    reloadLeft?: number; reloadDur?: number; dash?: { x: number; z: number; kind: string };
  }, k: ClipInput): LayerOut | null {
    // real elapsed time (not the Animator's 50 ms clamp): the gait phase must keep up with the distance the body really
    // covered, or locked feet fall behind the clip on slow frames
    const dt = Math.min(0.25, Math.max(0, s.dt));
    const o = this.out;
    o.action = ''; o.armsAction = 0; o.clipName = ''; o.stride = 1; o.sprint = 0; o.turn = 0;
    // ---- death: full body, held on the last frame
    if (s.dead) {
      if (!this.death) { this.death = this.pick('death'); this.cut = true; }
      if (!this.death) return null;
      samplePose(this.death, Math.min(this.death.duration, (s.deathAge ?? 0) * Math.max(1, this.death.duration / 1.6)), this.base);
      o.legs = o.torso = o.armsAction = 1; o.armsLoco = 0; o.loco = 0; o.action = 'death'; o.clipName = this.death.name;
      return this.inertialize(o, dt);
    }
    if (this.death) { this.death = null; this.lastOk = false; this.off.t = 9; }        // (back from the dead: no flow from the corpse)
    // ---- one-shot triggers (ages drop to ~0 when a new event happens)
    const P = this.prev;
    if (s.attackAge < P.attack - 1e-6) {
      if (s.attackKind === 'punch') { if (this.action && !this.action.full) this.cancel(); }   // the quick melee is the Animator's (CombatMotion)
      else if (s.melee && !s.hammer && this.lib.has('melee', this.hero)) {
        // melee combos: each swing plays the next hit of the combo, reset after a pause
        this.combo = s.time - this.lastMelee < 1.1 ? this.combo + 1 : 0;
        this.lastMelee = s.time;
        const c = this.pick('melee', this.combo);
        this.start('melee', c, Math.max(0.3, (s.attackTime ?? c?.duration ?? 0.6) * 1.05));
      }
    }
    if (s.castAge < P.cast - 1e-6 && s.castId) {
      const own = this.lib.casts.get(s.castId);
      if (s.dash) {
        // a dodge is the Animator's (thrown along its own direction, CombatMotion); a roll tumbles along its travel
        if (s.dash.kind === 'roll' && this.lib.has('roll', this.hero)) this.start('roll', this.pick('roll', 0), undefined, false, Math.atan2(s.dash.x, s.dash.z));
        else if (this.action) this.cancel();
      } else if (own) this.start('cast', own.clip, own.target);
      else {
        const slots = CAST_SLOT[s.castId] ?? ['cast'];
        const slot = slots.find(x => this.lib.has(x, this.hero));
        if (slot) this.start(slot, this.pick(slot, slot === 'melee' ? 0 : this.seed + Math.floor(s.time)));
      }
    }
    if (s.hitAge < P.hit - 1e-6 && (!this.action || this.action.slot === 'hit')) this.start('hit', this.pick('hit', Math.floor(s.time * 7)));
    if (s.jumpAge < P.jump - 1e-6 && (!this.action || !this.action.full)) this.start('jump_start', this.pick('jump_start', 0));
    if (s.landAge < P.land - 1e-6 && s.jumpAge > 0.25 && (!this.action || this.action.slot === 'jump_start')) this.start('land', this.pick('land', 0));
    // reload: upper body only, time-scaled to the weapon's reload (the rising edge of reloadLeft)
    const rl = s.reloadLeft ?? 0;
    if (rl > P.reload + 1e-3 && (!this.action || this.action.slot === 'shoot')) this.start('reload', this.pick('reload', 0), Math.max(0.4, (s.reloadDur ?? rl) * 0.95));
    P.reload = rl;
    P.attack = s.attackAge; P.cast = s.castAge; P.hit = s.hitAge; P.jump = s.jumpAge; P.land = s.landAge;
    if (!k.eligible) { this.action = null; this.lastOk = false; this.off.t = 9; return null; }
    // ---- base: idle / locomotion / airborne / stunned
    const base = this.base.reset();
    const air = k.airBlend;
    const idleClip = s.stunned ? this.pick('stun', 0) ?? this.pick('idle', 0) : this.pick('idle', 0);
    this.idleT += dt;
    const locoList = this.lib.blend(k.angle, k.speed);
    const wLoco = locoList.length ? k.moveBlend : 0;
    const wIdle = idleClip ? 1 - k.moveBlend : 0;
    const ground = (wLoco + wIdle) * (1 - air);
    if (wLoco > 0 && air < 1) {
      // distance-driven phase: one cycle = the blended stride
      // stride and cadence share the difference (strideWarp), the forward loop turns to the sprint's as the body outruns it
      const boost = k.boost ?? 1, sp = this.lib.sprint;
      const list: { clip: PoseClip; w: number; yaw: number }[] = [];
      for (const e of locoList) {
        const fw = sp && Math.abs(Math.atan2(e.clip.travel[0], e.clip.travel[1])) < 0.35 ? sprintShare(boost) : 0;
        if (fw < 1) list.push({ clip: e.clip, w: e.w * (1 - fw), yaw: e.yaw });
        if (fw > 0) { list.push({ clip: sp!, w: e.w * fw, yaw: e.yaw }); o.sprint += e.w * fw; }
      }
      let D = 0, W = 0, T = 0, Y = 0;
      for (const e of list) { D += e.w * e.clip.speed * e.clip.duration; T += e.w * e.clip.duration; Y += e.w * e.yaw; W += e.w; }
      D /= Math.max(1e-6, W); T /= Math.max(1e-6, W); Y /= Math.max(1e-6, W);
      if (D > 1e-4) {
        const sw = strideWarp(k.speed * T / D, MAX_RATE * Math.max(1, Math.min(SPRINT_RATE, boost)));
        this.phase = (this.phase + sw.rate / T * dt) % 1;
        o.stride = 1 + (sw.stride - 1) * k.moveBlend;
      }
      o.yaw += (Y - o.yaw) * (1 - Math.exp(-dt * 14));
      for (const e of list) {
        const c = e.clip;
        samplePose(c, ((this.phase + c.phase0) % 1) * c.duration, this.tmp);
        accumulate(base, this.tmp, e.w * wLoco * (1 - air));
      }
    }
    else o.yaw *= Math.exp(-dt * 10);
    if (wIdle > 0 && air < 1 && idleClip) accumulate(base, samplePose(idleClip, this.idleT, this.tmp), wIdle * (1 - air));
    const jl = air > 0.01 ? this.pick('jump_loop', 0) : null;
    if (jl) accumulate(base, samplePose(jl, this.idleT, this.tmp), air);
    const baseW = Math.min(1, ground + (jl ? air : 0));
    const cw = (wLoco + wIdle) > 0 ? 1 / Math.max(1e-6, wLoco + wIdle) : 0;
    if (air > 0.5) base.contact[0] = base.contact[1] = 0;
    else { const n = cw / (1 - air); base.contact[0] *= n; base.contact[1] *= n; }
    o.loco = (wLoco * (1 - air)) / Math.max(1e-6, baseW);
    o.legs = o.torso = o.armsLoco = baseW;
    // ---- one-shot on top
    const a = this.action;
    if (a) {
      a.rt += dt;
      if (a.swing) a.t = swingTime(a.rt, a.swing.contact, a.swing.hit, a.swing.total, a.clip.duration); else a.t += dt * a.rate;
      const real = a.swing ? a.swing.total : a.clip.duration / a.rate, tr = a.swing ? a.rt : a.t / a.rate;
      if (tr >= real && !a.hold) { if (a.w > 0.3) this.cut = true; this.action = null; }
      else {
        // fast in (the pose answers the button within a few frames), eased out: trimmed gestures end on their key pose and
        // blend back to the base over ~0.2 s instead of the clip's own walk back to idle
        a.w = Math.min(1, tr / (a.swing || a.slot === 'dash' || a.slot === 'roll' ? 0.035 : 0.06), a.clip.loop || a.hold ? 1 : Math.max(0, (real - tr) / 0.2));
        samplePose(a.clip, a.t, this.act);
        // full-body moves own the legs; melee owns them only while standing (you can swing on the run)
        const legW = a.full ? a.w : STANCE.has(a.slot) ? a.w * (1 - k.moveBlend * 0.85) : 0;
        for (let i = 0; i < RT.length; i++) {
          if (!this.act.w[i]) continue;
          const w = UPPER_I.has(i) ? a.w * (a.slot === 'hit' ? 0.65 : 1) : legW;
          if (w <= 0) continue;
          if (!base.w[i]) { base.q[i].copy(this.act.q[i]); base.p[i].copy(this.act.p[i]); base.d[i].copy(this.act.d[i]); base.w[i] = 1; }
          else { base.q[i].slerp(this.act.q[i], w); base.p[i].lerp(this.act.p[i], w); base.d[i].lerp(this.act.d[i], w); }
        }
        if (legW > 0) {
          base.contact[0] = base.contact[0] * (1 - legW) + this.act.contact[0] * legW; base.contact[1] = base.contact[1] * (1 - legW) + this.act.contact[1] * legW;
          o.legs = o.legs + (1 - o.legs) * legW; o.loco *= 1 - legW;
        }
        o.turn = a.turn * a.w;
        const up = a.w * (a.slot === 'hit' ? 0.65 : 1);
        o.torso = o.torso + (1 - o.torso) * up;
        o.armsAction = up;
        o.action = a.slot; o.clipName = a.clip.name;
      }
    }
    return this.inertialize(o, dt);
  }

  /** a cut this frame opens an offset from last frame's pose to this one; every frame the remaining offset (decayed by
   *  inertDecay) rides on top, so the body flows from where it was into the new motion instead of snapping to it */
  private inertialize(o: LayerOut, dt: number): LayerOut {
    const pose = o.pose, F = this.off;
    if (this.cut && this.lastOk) {
      for (let i = 0; i < RT.length; i++) {
        F.on[i] = pose.w[i] && this.last.w[i] ? 1 : 0;
        if (!F.on[i]) continue;
        F.q[i].copy(this.last.q[i]).multiply(_qi.copy(pose.q[i]).invert());
        if (F.q[i].w < 0) F.q[i].set(-F.q[i].x, -F.q[i].y, -F.q[i].z, -F.q[i].w);        // the short way round
        F.p[i].copy(this.last.p[i]).sub(pose.p[i]); F.d[i].copy(this.last.d[i]).sub(pose.d[i]);
      }
      F.t = 0;
    } else F.t += dt;
    this.cut = false;
    if (F.t < 6 * INERT_HALFLIFE) {
      const k = inertDecay(F.t);
      for (let i = 0; i < RT.length; i++) {
        if (!F.on[i] || !pose.w[i]) continue;
        _qo.identity().slerp(F.q[i], k);
        pose.q[i].premultiply(_qo);
        pose.p[i].addScaledVector(F.p[i], k); pose.d[i].addScaledVector(F.d[i], k);
      }
    }
    this.last.copy(pose); this.lastOk = true;
    return o;
  }
}

/** model-space direction of a limb in a pose (canonical frame == the Animator's model frame) */
export function poseDir(p: Pose, a: RtBone, b: RtBone, out = new THREE.Vector3()) {
  return out.copy(p.p[RT_INDEX[b]]).sub(p.p[RT_INDEX[a]]).normalize();
}
