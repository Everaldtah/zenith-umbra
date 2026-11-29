import type { HeroDef, TeamId } from '../data/heroes';
import type { V3 } from '../engine/Physics';
import { noMods, type Mods } from './stadium';

export interface Input {
  mx: number; mz: number;          // local move: right / forward, -1..1
  jump: boolean; jumpHeld: boolean; descend: boolean;
  fire: boolean; alt: boolean; a1: boolean; a2: boolean; ult: boolean; reload: boolean;
  melee: boolean;                  // quick melee (C)
  swoop?: boolean;                 // Mirei: Starwing Swoop to the ally under the crosshair (F)
  grind?: boolean;                 // Hibiki: Mag-Grind held (the player's binding; bots ride on jumpHeld)
  sprint?: boolean;                // sprint held (Left Shift: hold sprints, a tap is Ability 1)
  yaw: number; pitch: number;
}
export const emptyInput = (): Input => ({ mx: 0, mz: 0, jump: false, jumpHeld: false, descend: false, fire: false, alt: false, a1: false, a2: false, ult: false, reload: false, melee: false, swoop: false, yaw: 0, pitch: 0 });

export interface Forced { vx: number; vy: number; vz: number; until: number; kind: string; ignoreGravity?: boolean; onEnd?: () => void; scaled?: boolean; }
export interface Shield { amt: number; until: number; kind: string; src?: Actor; }

let NEXT = 1;

export class Actor {
  readonly id = NEXT++;
  pos: V3 = { x: 0, y: 0, z: 0 };
  vel: V3 = { x: 0, y: 0, z: 0 };
  yaw = 0; pitch = 0;
  input: Input = emptyInput();
  hp: number; armor: number; maxArmor: number;
  shields: Shield[] = [];
  /** open wounds: damage over time that stacks per wound (Tomoe's blades heal her off them - Blood Tide) */
  wounds: { src: Actor; dps: number; until: number }[] = [];
  alive = true; respawnAt = 0; deathAt = 0;
  grounded = false; lastGroundedAt = 0; airJumps = 0; flying = false; flight = 100;
  st: Record<string, number> = {};        // status -> until (sim time)
  sv: Record<string, number> = {};        // status values
  src: Record<string, Actor | undefined> = {};
  cd: Record<string, number> = {};        // ability id -> ready at
  ammo: number; reloadUntil = 0; nextShot = 0; nextAlt = 0; nextMelee = 0; charge = 0; charging = false;
  ult = 0;
  forced: Forced | null = null;
  barrier = { hp: 0, max: 0, up: false, regenAt: 0, brokenUntil: 0 };
  beamTarget: Actor | null = null; beamOn = false; flameOn = false;
  lastDamagedAt = -99; lastHitBy: Actor | null = null; lastHitAt = -99;
  scale = 1;
  // Stadium: cash, owned items / powers and the stat mods they add up to (all zero in every other mode)
  cash = 0; items: string[] = []; powers: string[] = [];
  mods: Mods = noMods();
  // stats
  kills = 0; deaths = 0; dmgDone = 0; healDone = 0; assists = 0;
  // the Tab screen (Overwatch 2 style): weapon accuracy, crits, mitigation, objective time, streaks, ults, hero stats
  shots = 0; hits = 0; crits = 0; mitigated = 0; objTime = 0; ults = 0; streak = 0; bestStreak = 0;
  stats: Record<string, number> = {};
  // animation cues read by the renderer
  anim = { attackAt: -9, attackKind: 'primary' as string, attackSide: 1, castAt: -9, castId: '', hitAt: -9, jumpAt: -9, landAt: -9, stepPhase: 0, fireL: -9, fireR: -9,
    // Hayate's Mirror Water (Genji's Deflect): the last turned shot - when, the world direction from him to where it
    // came from (the blade flicks that way), and how many so far this window
    deflectAt: -9, deflectDir: { x: 0, y: 0, z: 1 } as V3, deflectN: 0 };
  isPlayer = false;
  isRobot = false;
  noRespawn = false;
  isBoss = false;
  /** a summoned body's summoner (Hex's puppets) */
  owner: Actor | null = null;
  netId = '';                 // co-op: which peer controls this actor ('' = local / AI)
  controller: { think(dt: number): void } | null = null;
  spawn: [number, number] = [0, 0];

  /** the hero as picked: a pilot on foot (def swapped by the World) returns to this on Call Mech / respawn */
  baseDef: HeroDef;

  constructor(public def: HeroDef, public team: TeamId) {
    this.baseDef = def;
    this.hp = def.hp;
    this.armor = this.maxArmor = def.armor;
    this.ammo = 'ammo' in def.primary && def.primary.ammo ? def.primary.ammo : 0;
    if (def.id === 'tenkai') this.barrier = { hp: 1400, max: 1400, up: false, regenAt: 0, brokenUntil: 0 };
  }

  /** a summoned body (by its def, so co-op clients know it too) */
  get isSummon() { return !!this.def.summoned; }
  get maxHp() { return this.def.hp + this.maxArmor; }
  get health() { return this.hp + this.armor; }
  get height() { return this.def.height * this.scale; }
  get radius() { return this.def.radius * this.scale; }
  // level collision capsule: a grown giant (Tenkai-Oh's ult) still fits through doors and under arches - the model may
  // clip scenery for a minute, but it never gets wedged
  get colRadius() { return this.def.radius * Math.min(this.scale, 1.5); }
  get colHeight() { return this.def.height * Math.min(this.scale, 1.35); }
  get eye(): V3 { return { x: this.pos.x, y: this.pos.y + this.height * (this.def.frame === 'mech' ? 0.78 : 0.9), z: this.pos.z }; }
  get center(): V3 { return { x: this.pos.x, y: this.pos.y + this.height * 0.55, z: this.pos.z }; }
  get shieldAmt() { return this.shields.reduce((s, x) => s + x.amt, 0); }

  aimDir(): V3 {
    const cp = Math.cos(this.pitch);
    return { x: Math.sin(this.yaw) * cp, y: Math.sin(this.pitch), z: Math.cos(this.yaw) * cp };
  }
  forward(): V3 { return { x: Math.sin(this.yaw), y: 0, z: Math.cos(this.yaw) }; }

  has(s: string, t: number) { return (this.st[s] ?? -1) > t; }
  set(s: string, t: number, dur: number, v?: number, src?: Actor) {
    this.st[s] = Math.max(this.st[s] ?? 0, t + dur);
    if (v !== undefined) this.sv[s] = v;
    if (src) this.src[s] = src;
  }
  clear(s: string) { delete this.st[s]; delete this.sv[s]; delete this.src[s]; }
  ready(id: string, t: number) { return (this.cd[id] ?? 0) <= t; }
  /** magazine size with Stadium ammo items */
  get maxAmmo() { const P = this.def.primary; return 'ammo' in P && P.ammo ? Math.max(1, Math.round(P.ammo * (1 + this.mods.ammo))) : 0; }
  /** a fire rate with Stadium attack speed */
  rate(r: number) { return r * (1 + this.mods.atkspd); }
  /** a reload time with Stadium reload speed */
  reloadTime(r: number) { return r / (1 + this.mods.reload); }
  cdLeft(id: string, t: number) { return Math.max(0, (this.cd[id] ?? 0) - t); }
}
