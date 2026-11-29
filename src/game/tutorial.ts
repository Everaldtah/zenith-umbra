// The Intro Guide (docs/minerva_intro_guide.md §3, v2 - the user 2026-11-29: "the new user should use Haruto base mode with
// his guns ... Yuzu will be the one walking the new user around just like Tracer does ... Minerva is still the main
// explainer"): a new player's first match - Haruto on foot on the Proving Grounds, Yuzu at his shoulder as an AI
// companion, while Minerva runs twelve short drills (look, move, sprint, jump, the blaster, the flare round, reload, the
// combat roll, quick melee, the objective, a live-fire exercise, and last Call Tenkai-Oh) and Yuzu answers. Sim-side and
// headless: it reads the World, drives only its own targets and its companion, and talks through a GuideDialog (the
// client's DialogQueue plays the lines; tests fake it). The Unity edition runs the same steps at the same coordinates.
// Also the gate: until the guide is done the title menu keeps the match modes locked (Menu.ts).
import type { World, GameEvent } from './World';
import type { Actor } from './Actor';
import type { Nav } from '../ai/Nav';
import { Bot } from '../ai/Bot';
import { PILOTS, type HeroDef } from '../data/heroes';
import { loadProfile } from './career';
import { loadCareer } from './ranks';

// ---------------------------------------------------------------- the gate
export const INTRO_KEY = 'zu.intro';
type KV = { getItem(k: string): string | null; setItem(k: string, v: string): void };
function storage(): KV | null { try { return globalThis.localStorage ?? null; } catch { return null; } }

/**
 * 'new' = locked until the guide is done; 'done' = finished, or grandfathered: a career that already holds matches is
 * marked done silently (existing players are never locked out). With no storage at all a finished guide could never be
 * remembered, so nobody is locked then either.
 */
export function introState(hasMatches: () => boolean = careerHasMatches, kv: KV | null = storage()): 'new' | 'done' {
  if (!kv) return 'done';
  try {
    if (kv.getItem(INTRO_KEY) === 'done') return 'done';
    if (hasMatches()) { kv.setItem(INTRO_KEY, 'done'); return 'done'; }
    return 'new';
  } catch { return 'done'; }
}
export function markIntroDone(kv: KV | null = storage()) { try { kv?.setItem(INTRO_KEY, 'done'); } catch { /* private mode */ } }
/** any match on record: the Career Profile's history, or the older rank ladders (offline and online) */
export function careerHasMatches(): boolean {
  if (loadProfile().matches.length) return true;
  const c = loadCareer(), rr = [...Object.values(c.roles), ...Object.values(c.online ?? {})];
  return c.history.length > 0 || c.qp.games > 0 || (c.oqp?.games ?? 0) > 0 || rr.some(r => r.games > 0);
}

// ---------------------------------------------------------------- the guide
export type GuideVoice = 'announcer' | 'yuzu';
export interface GuideDialog {
  /** queue a line - lines never overlap; `done` once it has played (or its subtitle has been shown) */
  say(voice: GuideVoice, key: string, done?: () => void): void;
  /** the success chime when a step is done */
  chime(): void;
}

/** the recruit plays Haruto on foot: the actor is Tenkai-Oh (its base, so Call Tenkai-Oh brings the mech down) wearing the
 *  pilot's def; the companion is Yuzu. Where the recruit starts (facing +x: the sim's forward is (sin yaw, cos yaw)) */
export const GUIDE_HERO = 'haruto', GUIDE_MECH = 'tenkai', GUIDE_BUDDY = 'yuzu';
export const GUIDE_START = { x: -34, z: -4, yaw: Math.PI / 2 };
/** the companion: how far to the recruit's right she walks (and starts), and the least health she is kept at */
export const BUDDY_SIDE = 2.2, BUDDY_HP = 0.6;
/** the reload drill leaves this much in the magazine */
export const RELOAD_LEFT = 3;
export const MARK_A = { x: -24, z: -4 }, MARK_B = { x: -2, z: -4 }, MARK_R = 1.5;
export const SHOOT_DUMMIES: [number, number][] = [[4, -8], [6, -4], [4, 0]];
export const FAR_DUMMY: [number, number] = [30, 12];
export const ZONE = { x: 0, z: 0, r: 4, secs: 5 };
export const FINAL_BOTS: [string, number, number][] = [['bot_drone', 20, 6], ['bot_drone', 12, 10], ['bot_sentry', 16, -8]];
export const FINAL_SKILL = 0.3;
/** seconds from a step's ack line to the next step; a step this long unfinished gets a hint; aim turned (rad) for step 1 */
export const STEP_GAP = 1.2, HINT_AFTER = 25, LOOK_RAD = 2, SPRINT_MIN = 0.9, JUMPS = 2;
/** a destroyed target lies this long before it is taken away (its fall plays out) */
const GONE_AFTER = 1.5;

export interface GuideStep {
  id: string; title: string;
  /** Minerva's instruction, (the final exercise) Yuzu's answer to it, and the ack once it's done */
  line: string; also?: [GuideVoice, string]; ack: [GuideVoice, string];
  /** the HUD card's instruction: {action} = the player's key for that action (Settings bindings); {primary:name}
   *  {alt:name} {a1:name} {ult:name} = the hero's own names for them (so each edition's kit names itself) */
  text: string;
  enter?(g: IntroGuide): void;
  done(g: IntroGuide): boolean;
  /** what the card counts: n of a total ('2/3'), or a 0..1 bar */
  progress?(g: IntroGuide): { n: number; of: number } | number;
}

const near = (a: Actor, p: { x: number; z: number }, r: number) => a.alive && Math.hypot(a.pos.x - p.x, a.pos.z - p.z) <= r;
const dead = (g: IntroGuide) => g.bots.filter(b => !b.alive).length;

export const STEPS: GuideStep[] = [
  { id: 'look', title: 'LOOK AROUND', line: 'tut_look', ack: ['yuzu', 'tut_look_ok'], text: 'Move the mouse to look around.',
    done: g => g.look >= LOOK_RAD },
  { id: 'move', title: 'MOVE', line: 'tut_move', ack: ['announcer', 'tut_good'], text: 'Walk to the marker with {forward}{left}{back}{right}.',
    enter: g => { g.marker = { ...MARK_A, r: MARK_R } }, done: g => near(g.me, MARK_A, MARK_R) },
  { id: 'sprint', title: 'SPRINT', line: 'tut_sprint', ack: ['yuzu', 'tut_sprint_ok'], text: 'Hold {sprint} while moving forward to sprint to the marker.',
    enter: g => { g.marker = { ...MARK_B, r: MARK_R } }, done: g => g.sprintPeak >= SPRINT_MIN && near(g.me, MARK_B, MARK_R) },
  // (the web Haruto has no air jump: two jumps of any kind count)
  { id: 'jump', title: 'JUMP', line: 'tut_jump', ack: ['yuzu', 'tut_jump_ok'], text: 'Press {jump} to jump - then jump again.',
    done: g => g.jumps >= JUMPS, progress: g => ({ n: Math.min(JUMPS, g.jumps), of: JUMPS }) },
  { id: 'shoot', title: 'PRIMARY FIRE', line: 'tut_shoot', ack: ['yuzu', 'tut_shoot_ok'], text: 'Hold {fire} to fire your {primary:name}. Destroy the training dummies.',
    enter: g => { for (const [x, z] of SHOOT_DUMMIES) g.spawn('bot_dummy', x, z); },
    done: g => dead(g) >= SHOOT_DUMMIES.length, progress: g => ({ n: dead(g), of: SHOOT_DUMMIES.length }) },
  { id: 'alt', title: 'SECONDARY FIRE', line: 'tut_alt', ack: ['yuzu', 'tut_alt_ok'], text: 'Press {alt} for {alt:name}, then hit the far target.',
    enter: g => { g.spawn('bot_dummy', FAR_DUMMY[0], FAR_DUMMY[1]); }, done: g => dead(g) >= 1 },
  // a reload that starts during the step: pressed, or forced by firing the magazine dry
  { id: 'reload', title: 'RELOAD', line: 'tut_reload', ack: ['yuzu', 'tut_reload_ok'], text: 'Your magazine is nearly empty: press {reload} to reload.',
    enter: g => { g.me.ammo = Math.min(g.me.ammo, RELOAD_LEFT); g.me.reloadUntil = 0; }, done: g => g.me.reloadUntil > g.w.time },
  // (the combat roll goes the way you're moving)
  { id: 'a1', title: 'ABILITY', line: 'tut_a1', ack: ['yuzu', 'tut_a1_ok'], text: 'Move, and tap {a1} for {a1:name}.{a1:sprint}',
    done: g => g.casts.has(g.stepDef.ability1.id) },
  { id: 'melee', title: 'QUICK MELEE', line: 'tut_melee', ack: ['announcer', 'tut_good'], text: 'Press {melee} to quick melee the dummy.',
    enter: g => { const f = g.me.forward(); g.spawn('bot_dummy', g.me.pos.x + f.x * 2.5, g.me.pos.z + f.z * 2.5, g.me.yaw + Math.PI); g.meleeMark = g.me.nextMelee; },
    done: g => g.me.nextMelee > g.meleeMark },
  { id: 'obj', title: 'THE OBJECTIVE', line: 'tut_obj', ack: ['yuzu', 'tut_obj_ok'], text: 'Stand in the zone until it is yours.',
    enter: g => { g.zone = { x: ZONE.x, z: ZONE.z, r: ZONE.r } }, done: g => g.zoneT >= ZONE.secs, progress: g => Math.min(1, g.zoneT / ZONE.secs) },
  { id: 'final', title: 'FINAL EXERCISE', line: 'tut_final', also: ['yuzu', 'tut_final'], ack: ['yuzu', 'tut_final_ok'], text: 'Destroy the hostile drones. They shoot back.',
    enter: g => { for (const [id, x, z] of FINAL_BOTS) g.spawn(id, x, z, -Math.PI / 2, true); },
    done: g => dead(g) >= FINAL_BOTS.length, progress: g => ({ n: dead(g), of: FINAL_BOTS.length }) },
  // the finale: "I took the liberty" - the ultimate full at the step's start; done on a cast of the ultimate the step
  // began with (Call Tenkai-Oh turns the def into the mech, whose own ultimate is another)
  { id: 'ult', title: 'ULTIMATE', line: 'tut_ult', ack: ['yuzu', 'tut_ult_ok'], text: 'Your ultimate is charged: press {ult} to {ult:name}.',
    enter: g => { g.me.ult = g.me.def.ult.charge; }, done: g => g.casts.has(g.stepDef.ult.id) },
];

/** Haruto on foot, quietly: the pilot's def on the mech actor - no ejection, no message (World.demech is the loud one) */
export function onFoot(a: Actor) {
  const p = PILOTS[a.baseDef.id]; if (!p) return;
  a.clear('titan'); a.scale = 1;
  a.def = p;
  a.hp = p.hp; a.maxArmor = 0; a.armor = 0; a.shields = [];
  a.barrier.up = false; a.flying = false; a.charging = false;
  a.ammo = p.primary.ammo ?? 0; a.reloadUntil = 0;
}

/**
 * Yuzu, the recruit's companion (Tracer to Minerva's Athena): never fires; runs ahead to the marker or the zone and waits
 * there facing the recruit, jumps to show off on the jump step, and otherwise walks at the recruit's right shoulder
 * looking where they look. Straight lines: the Proving Grounds are open ground.
 */
export class Companion {
  private jumpAt = 0; private airAt = 0;
  constructor(private g: IntroGuide, private a: Actor) {}
  think(_dt: number) {
    const g = this.g, a = this.a, me = g.me, i = a.input, t = g.w.time, m = g.marker, z = g.zone;
    i.mx = i.mz = 0; i.pitch = 0; i.sprint = false;
    i.fire = i.alt = i.a1 = i.a2 = i.ult = i.melee = i.reload = i.jump = i.jumpHeld = false;
    // 2 m past the marker / 2.5 m off the zone, or the recruit's right shoulder (right = (-cos yaw, sin yaw))
    const f = me.forward(), rx = -Math.cos(me.yaw), rz = Math.sin(me.yaw);
    const to = m ? { x: m.x + 2, z: m.z - 2 } : z ? { x: z.x + 2.5, z: z.z - 2.5 }
      : { x: me.pos.x + rx * BUDDY_SIDE + f.x * 0.6, z: me.pos.z + rz * BUDDY_SIDE + f.z * 0.6 };
    const dx = to.x - a.pos.x, dz = to.z - a.pos.z, d = Math.hypot(dx, dz);
    if (d > 1) { i.yaw = Math.atan2(dx, dz); i.mz = 1; i.sprint = d > 4; }
    else i.yaw = m || z ? Math.atan2(me.pos.x - a.pos.x, me.pos.z - a.pos.z) : me.yaw;
    // the jump step: a jump every ~1.25 s, and the air jump on top where her kit has one
    if (g.current?.id === 'jump' && g.stage === 'active') {
      if (a.grounded && t >= this.jumpAt) { i.jump = i.jumpHeld = true; this.jumpAt = t + 1.25; this.airAt = t + 0.4; }
      else if (!a.grounded && a.airJumps > 0 && this.airAt && t >= this.airAt) { i.jump = i.jumpHeld = true; this.airAt = 0; }
    }
  }
}

/**
 * The step machine. Each step: Minerva's instruction, the HUD card (card()), the test, then a chime and the ack line,
 * and STEP_GAP seconds after the ack the next step. Lines are only ever queued (the dialog keeps them apart); every state
 * change happens in tick(), inside the World's step, so the guide pauses with the match.
 */
export class IntroGuide {
  /** 0 = the welcome, 1..STEPS.length = the drills, STEPS.length + 1 = complete */
  step = 0;
  stage: 'talk' | 'active' | 'ack' | 'gap' | 'done' = 'talk';
  stepT = 0;
  /** this step's targets (dead ones stay listed: they count) */
  bots: Actor[] = [];
  /** Yuzu, the companion (team zenith; Companion drives her) */
  buddy: Actor;
  /** the recruit's def when the step began: what the card names, and the abilities the step waits for (Call Tenkai-Oh
   *  changes the def the moment it is cast) */
  stepDef: HeroDef;
  /** the floor marker (gold once reached) and the objective zone the client draws */
  marker: { x: number; z: number; r: number } | null = null;
  zone: { x: number; z: number; r: number } | null = null;
  // what the current step measures
  look = 0; sprintPeak = 0; jumps = 0; zoneT = 0; meleeMark = 0;
  casts = new Set<string>();
  complete = false;
  /** the closing lines have played: the client shows the result card */
  onDone: (() => void) | null = null;
  private hinted = false;
  private nextAt = 0;
  private lastYaw = 0; private lastPitch = 0; private lastJump = 0;

  constructor(public w: World, public me: Actor, public nav: Nav, public io: GuideDialog, private persist: () => void = markIntroDone) {
    this.stepDef = me.def;
    // Yuzu joins, at the recruit's right
    const b = this.buddy = w.addHero(GUIDE_BUDDY, 'zenith');
    const x = me.pos.x - Math.cos(me.yaw) * BUDDY_SIDE, z = me.pos.z + Math.sin(me.yaw) * BUDDY_SIDE, gy = w.level.groundAt(x, z, me.pos.y + 1);
    b.pos = { x, y: Number.isFinite(gy) ? gy : me.pos.y, z }; b.yaw = b.input.yaw = me.yaw;
    b.controller = new Companion(this, b);
    w.tickers.push(dt => this.tick(dt));
    w.taps.push(e => this.observe(e));
    io.say('announcer', 'tut_start');
    io.say('yuzu', 'tut_hello', () => this.after(0));
  }

  get current(): GuideStep | null { return this.step >= 1 && this.step <= STEPS.length ? STEPS[this.step - 1] : null; }
  /** the HUD card: null between the welcome and step 1, and once the guide is complete */
  card() {
    const S = this.current; if (!S) return null;
    return { n: this.step, of: STEPS.length, step: S, hero: this.stepDef, progress: S.progress?.(this) ?? null, done: this.stage !== 'active' };
  }
  /** the marker is reached (drawn gold) */
  get reached() { return !!this.marker && near(this.me, this.marker, this.marker.r); }

  /** a target for this step: team umbra, never respawns; `brain` = it fights back (the final exercise) */
  spawn(id: string, x: number, z: number, yaw = -Math.PI / 2, brain = false): Actor {
    const w = this.w, a = w.addHero(id, 'umbra');
    a.noRespawn = true; a.spawn = [x, z];
    const g = w.level.groundAt(x, z, 1);
    a.pos = { x, y: Math.max(0, g > -Infinity ? g : 0) + (a.def.frame === 'drone' ? 3 : 0), z };
    a.yaw = a.input.yaw = yaw;
    if (brain) a.controller = new Bot(w, a, this.nav, FINAL_SKILL);
    this.bots.push(a);
    return a;
  }

  /** the next step STEP_GAP (or `gap`) seconds from now */
  private after(gap = STEP_GAP) { this.stage = 'gap'; this.nextAt = this.w.time + gap; }

  private tick(dt: number) {
    const w = this.w, t = w.time, me = this.me, b = this.buddy;
    // destroyed targets are taken away once they've fallen
    w.actors = w.actors.filter(a => !(a.noRespawn && !a.alive && this.bots.includes(a) && t - a.deathAt > GONE_AFTER));
    // the recruit is on foot until the finale: a respawn brings the mech (its base) back, so he steps out of it again; and
    // Call Tenkai-Oh's gauge (which fills fast on foot) waits for the finale, so the mech can't drop mid-drill
    if (!this.complete && this.current?.id !== 'ult') {
      if (me.alive && me.def === me.baseDef) onFoot(me);
      if (me.def !== me.baseDef) me.ult = 0;
    }
    // the companion is never in danger
    if (b.alive && b.health < b.maxHp * BUDDY_HP) b.hp = Math.max(b.hp, b.maxHp * BUDDY_HP - b.armor);
    if (this.stage === 'gap' && t >= this.nextAt) this.begin(this.step + 1);
    if (this.stage !== 'active') return;
    const S = STEPS[this.step - 1];
    this.stepT += dt;
    this.measure(dt);
    if (S.done(this)) {
      this.stage = 'ack';
      this.io.chime();
      this.io.say(S.ack[0], S.ack[1], () => this.after());
      return;
    }
    if (this.stepT >= HINT_AFTER && !this.hinted) { this.hinted = true; this.io.say('announcer', 'tut_hint'); }
  }

  private begin(n: number) {
    // anything left of the step before goes: its targets (a survivor, an un-punched dummy), and the recruit's own shots
    // and zones still in the air
    const old = new Set(this.bots), me0 = this.me, w = this.w;
    w.actors = w.actors.filter(a => !old.has(a));
    w.projs = w.projs.filter(p => p.owner !== me0);
    w.zones = w.zones.filter(z => z.owner !== me0);
    this.bots = []; this.marker = null; this.zone = null;
    this.step = n; this.stepT = 0; this.hinted = false;
    this.look = 0; this.sprintPeak = 0; this.jumps = 0; this.zoneT = 0; this.casts.clear();
    const me = this.me;
    this.stepDef = me.def;
    this.lastYaw = me.yaw; this.lastPitch = me.pitch; this.lastJump = me.anim.jumpAt;
    const S = this.current;
    if (!S) return this.finish();
    this.stage = 'active';
    S.enter?.(this);
    this.io.say('announcer', S.line);
    if (S.also) this.io.say(S.also[0], S.also[1]);
  }

  private finish() {
    this.stage = 'done'; this.complete = true;
    this.persist();
    this.io.say('announcer', 'tut_complete');
    this.io.say('yuzu', 'tut_bye', () => this.onDone?.());
  }

  private measure(dt: number) {
    const me = this.me;
    if (me.alive) {
      // aim turned this tick (the mouse moves the hero's yaw / pitch through Input)
      let dy = me.yaw - this.lastYaw;
      while (dy > Math.PI) dy -= 2 * Math.PI; while (dy < -Math.PI) dy += 2 * Math.PI;
      this.look += Math.abs(dy) + Math.abs(me.pitch - this.lastPitch);
      if (Math.hypot(me.pos.x - ZONE.x, me.pos.z - ZONE.z) <= ZONE.r) this.zoneT += dt;
    }
    this.lastYaw = me.yaw; this.lastPitch = me.pitch;
    this.sprintPeak = Math.max(this.sprintPeak, me.sv.sprint ?? 0);
    if (me.anim.jumpAt !== this.lastJump) { this.jumps++; this.lastJump = me.anim.jumpAt; }
  }

  private observe(e: GameEvent) {
    if (e.t === 'cast' && e.actor === this.me) this.casts.add(e.id);
    // (only the final exercise shoots back)
    if (e.t === 'kill' && e.tgt === this.me && this.stage !== 'done') this.io.say('announcer', 'tut_down');
  }
}
