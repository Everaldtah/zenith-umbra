// Hero AI: role behaviour (tank / dps / support), nav-mesh movement, lead aiming, and per-hero ability logic
// that deliberately plays the rival counters so matches (and the AI test lab) exercise them.
import { isAbility } from '../data/heroes';
import type { V3 } from '../engine/Physics';
import type { Actor } from '../game/Actor';
import { dist3, type World } from '../game/World';
import { LEASHED, STOMP_CORE, STOMP_H, STOMP_R } from '../game/abilities';
import type { Nav } from './Nav';
import { soulsOf } from '../game/rebirth';
import { skyOpen } from '../game/susanoo';

// modulo, not a subtract loop: a runaway angle (1e20 / Infinity) would otherwise spin forever and freeze the sim
const wrap = (a: number) => {
  if (!Number.isFinite(a)) { (globalThis as any).__badAngle ??= new Error(`non-finite angle ${a}`).stack; return 0; }
  const t = (a + Math.PI) % (2 * Math.PI);
  return (t < 0 ? t + 2 * Math.PI : t) - Math.PI;
};

export class Bot {
  target: Actor | null = null;
  ally: Actor | null = null;         // heal / escort target
  path: V3[] = [];
  pathGoal: V3 | null = null;
  repathAt = 0; thinkAt = 0; abilityAt = 0;
  strafe = 1; strafeUntil = 0;
  stuck = { x: 0, z: 0, t: 0 }; stuckCount = 0;
  holdAlt = 0; holdFire = 0; flyUntil = 0;
  swoopExit: '' | 'fwd' | 'up' = '';      // Mirei: how to leave the current swoop (slingshot / superjump / ride it in)
  aimAt: V3 | null = null;
  snap = false;
  goal: V3 = { x: 0, y: 0, z: 0 };
  mode: 'fight' | 'objective' | 'retreat' | 'support' | 'patrol' = 'objective';
  react: number;
  aimErr: number;

  constructor(public w: World, public a: Actor, public nav: Nav, public skill = 0.7) {
    this.react = 0.35 - skill * 0.25;
    this.aimErr = 0.09 * (1 - skill) + 0.012;
  }

  think(dt: number) {
    const w = this.w, a = this.a, t = w.time, i = a.input;
    i.a1 = i.a2 = i.ult = i.jump = i.reload = i.swoop = false;
    if (a.isRobot) return this.robot(dt);
    if (t >= this.thinkAt) { this.thinkAt = t + 0.12 + Math.random() * 0.05; this.decide(); }
    if (t >= this.abilityAt) { this.abilityAt = t + this.react + Math.random() * 0.2; this.abilities(); }
    this.moveAlong(dt);
    this.aim(dt);
    this.shoot();
    // Gantetsu mid-rush: jump is the Shiko Stomp's leap and nothing else (no hop over a kerb, no unsticking jump), and it
    // is judged every tick - at the rush's speed the 2.5m heart of the slam is crossed between two ability thinks
    if (a.has('tachiai', t)) i.jump = a.grounded && this.stompNow();
    // Mirei mid-swoop: slingshot onward or superjump out, the way a guardian-angel player chains her mobility
    if (a.has('swoop', t)) {
      const prog = a.sv.swoopProg ?? 0;
      if (this.swoopExit === 'up' && prog > 0.7) i.descend = true;
      else if (this.swoopExit === 'fwd' && prog > 0.6) i.jump = true;
    }
  }

  // ------------------------------------------------------------------ decisions
  private decide() {
    const w = this.w, a = this.a, t = w.time;
    const foes = w.enemies(a).filter(x => w.perceivable(a, x) && !x.isRobot || (x.isRobot && x.def.id !== 'bot_dummy'));
    // (a phased body - Enra's effigy - can't be hit: no shots at it)
    const vis = foes.filter(x => dist3(x.pos, a.pos) < 55 && w.visible(a, x) && !x.has('phased', t));
    // target: close + low + visible, sticky
    const score = (x: Actor) => dist3(x.pos, a.pos) + x.health / x.maxHp * 12 - (x === this.target ? 8 : 0) - (x.def.id === a.def.rival ? 5 : 0) - (x.has('marked', t) ? 4 : 0)
      + (x.isSummon ? 10 : 0)                  // a puppet only when it is much closer than any hero
      - (a.def.id === 'gantetsu' && x.has('knockdown', t) ? 10 : 0);      // Gantetsu: whoever his stomp has put on the ground
    this.target = vis.sort((p, q) => score(p) - score(q))[0] ?? null;
    // the objective: the capture point, or (Mikoshi Rush) wherever the float is now
    const P: [number, number, number] = w.rules === 'push' ? [w.push.pos.x, w.push.pos.y, w.push.pos.z] : w.map.point;
    const campaign = w.mode === 'campaign';
    const pointOpen = w.mode !== 'training' && w.mode !== 'tutorial' && !campaign && t > (w.rules === 'push' ? w.push.unlockAt : w.point.unlockAt) - 4;
    const hurt = a.health / a.maxHp;
    const role = a.def.role;
    // low with no healer close: detour to the nearest health pack that's up (the way players use them)
    const medic = w.allies(a, false).some(x => x.def.role === 'support' && dist3(x.pos, a.pos) < 12);
    const pack = hurt < 0.45 && !medic ? w.packs.filter(p => p.readyAt <= t && dist3(p, a.pos) < 28).sort((p, q) => dist3(p, a.pos) - dist3(q, a.pos))[0] : undefined;
    if (role === 'support') {
      const allies = w.allies(a, false).filter(x => !x.isRobot);
      this.ally = allies.filter(x => dist3(x.pos, a.pos) < 30).sort((p, q) => p.health / p.maxHp - q.health / q.maxHp)[0] ?? null;
      if (this.ally && this.ally.health / this.ally.maxHp > 0.93) {
        this.ally = allies.find(x => x.def.role === 'tank') ?? this.ally;
      }
    }
    // goal selection
    if (pack && !(this.target && dist3(this.target.pos, a.pos) < 4)) {
      this.mode = 'retreat';
      this.goal = { x: pack.x, y: pack.y, z: pack.z };
    } else if (hurt < 0.3 && role !== 'tank' && this.target && dist3(this.target.pos, a.pos) < 14) {
      this.mode = 'retreat';
      const sup = w.allies(a, false).find(x => x.def.role === 'support' && x !== a);
      this.goal = sup ? { ...sup.pos } : { x: a.spawn[0], y: 0, z: a.spawn[1] };
    } else if (role === 'support' && this.ally && this.ally !== a) {
      this.mode = 'support';
      const al = this.ally.pos, tg = this.target;
      const away = tg ? norm2(al.x - tg.pos.x, al.z - tg.pos.z) : norm2(a.spawn[0] - al.x, a.spawn[1] - al.z);
      this.goal = { x: al.x + away.x * 5, y: al.y, z: al.z + away.z * 5 };
    } else if (this.target && (!pointOpen || dist3(this.target.pos, { x: P[0], y: P[1], z: P[2] }) < 22 || dist3(this.target.pos, a.pos) < 12)) {
      this.mode = 'fight';
      const tg = this.target.pos, d = dist3(tg, a.pos);
      const want = this.preferredRange();
      const k = d > 0.1 ? (d - want) / d : 0;
      this.goal = { x: a.pos.x + (tg.x - a.pos.x) * k, y: tg.y, z: a.pos.z + (tg.z - a.pos.z) * k };
      if (t > this.strafeUntil) { this.strafe = Math.random() < 0.5 ? -1 : 1; this.strafeUntil = t + 0.6 + Math.random() * 1.2; }
    } else if (campaign) {
      // companions escort the human squad
      this.mode = 'objective';
      const lead = w.actors.find(x => x.alive && x.team === a.team && (x.isPlayer || x.netId));
      const wp = (w.director as any)?.waypoint?.() as V3 | undefined;
      if (!lead && wp) {
        const ang = (a.id * 2.4) % (Math.PI * 2);
        this.goal = { x: wp.x + Math.cos(ang) * 3, y: wp.y, z: wp.z + Math.sin(ang) * 3 };
      } else if (lead) {
        const ang = (a.id * 2.4) % (Math.PI * 2);
        this.goal = { x: lead.pos.x - Math.sin(lead.yaw) * 3 + Math.cos(ang) * 3, y: lead.pos.y, z: lead.pos.z - Math.cos(lead.yaw) * 3 + Math.sin(ang) * 3 };
      }
    } else if (pointOpen) {
      this.mode = 'objective';
      const ang = (a.id * 2.4) % (Math.PI * 2), r = w.rules === 'push' ? 2.5 : 3;
      this.goal = { x: P[0] + Math.cos(ang) * r, y: P[1], z: P[2] + Math.sin(ang) * r };
    } else {
      this.mode = 'objective';
      const f = a.team === 'zenith' ? 1 : -1;
      this.goal = { x: P[0] - f * 14, y: P[1], z: P[2] + ((a.id % 5) - 2) * 3 };
    }
    // goals must sit on walkable ground (never in the void next to an island)
    const gk = this.nav.nearest(this.goal, 10);
    if (gk >= 0) { const c = this.nav.center(gk); this.goal = { x: c.x, y: c.y, z: c.z }; }
    // repath when the goal moved or on schedule
    if (!this.pathGoal || dist3(this.pathGoal, this.goal) > 2.5 || t > this.repathAt) {
      this.repathAt = t + 1.2 + Math.random() * 0.6;
      this.pathGoal = { ...this.goal };
      this.path = this.nav.find(a.pos, this.goal) ?? [];
    }
  }

  private preferredRange() {
    const a = this.a, P = a.def.primary;
    if (a.def.id === 'tenkai') return 3.5;         // hammer reach is 5m: stand just inside it
    if (a.def.id === 'gantetsu') return 8;          // chainguns: brawling range
    if (a.def.id === 'tomoe') return 6;             // scattergun and axe: in their faces
    if (P.kind === 'melee') return 1.5;
    if (a.def.id === 'enra') return 4;
    if (a.def.id === 'gorgoth') return 7;
    if (a.def.id === 'tenkai') return 9;
    if (a.def.id === 'yuzu') return 26;
    if (a.def.id === 'kagemaru') return 11;
    if (a.def.id === 'hibiki') return 10;          // inside his team's 12m aura, close enough to scratch divers off them
    return 15;
  }

  // ------------------------------------------------------------------ movement
  private moveAlong(dt: number) {
    const w = this.w, a = this.a, t = w.time, i = a.input;
    while (this.path.length && Math.hypot(this.path[0].x - a.pos.x, this.path[0].z - a.pos.z) < (this.path.length > 1 ? 0.7 : 0.4)) this.path.shift();
    let dir = { x: 0, z: 0 };
    const wp = this.path[0];
    if (wp) dir = norm2(wp.x - a.pos.x, wp.z - a.pos.z);
    else if (Math.hypot(this.goal.x - a.pos.x, this.goal.z - a.pos.z) > 1.2 && (a.def.frame === 'flyer' || a.def.frame === 'drone')) dir = norm2(this.goal.x - a.pos.x, this.goal.z - a.pos.z);
    // combat strafe
    if (this.mode === 'fight' && this.target && dist3(this.target.pos, a.pos) < 30) {
      const tx = this.target.pos.x - a.pos.x, tz = this.target.pos.z - a.pos.z, l = Math.hypot(tx, tz) || 1;
      const sx = -tz / l * this.strafe, sz = tx / l * this.strafe;
      const k = wp ? 0.55 : 1;
      dir = norm2(dir.x * (1 - k) + sx * k, dir.z * (1 - k) + sz * k);
      if (Math.random() < 0.004 && a.grounded) i.jump = true;
    }
    // wall avoidance: don't strafe off a ledge into the void
    const ahead = { x: a.pos.x + dir.x * 1.2, z: a.pos.z + dir.z * 1.2 };
    if (a.def.frame !== 'drone' && !a.flying) {
      const g = w.level.groundAt(ahead.x, ahead.z, a.pos.y + 0.3);
      if (g === -Infinity || g < a.pos.y - 5) { dir = wp ? norm2(wp.x - a.pos.x, wp.z - a.pos.z) : { x: 0, z: 0 }; this.strafe *= -1; }
    }
    // brake if momentum is carrying us over an edge
    if (a.grounded && a.def.frame !== 'drone') {
      const sp = Math.hypot(a.vel.x, a.vel.z);
      if (sp > 1) {
        const px = a.pos.x + a.vel.x / sp * (a.radius + 0.5), pz = a.pos.z + a.vel.z / sp * (a.radius + 0.5);
        const g = w.level.groundAt(px, pz, a.pos.y + 0.3);
        if (g === -Infinity || g < a.pos.y - 5) {
          const k = this.nav.nearest(a.pos, 4);
          const c = k >= 0 ? this.nav.center(k) : a.pos;
          dir = norm2(c.x - a.pos.x - a.vel.x * 0.3, c.z - a.pos.z - a.vel.z * 0.3);
        }
      }
    }
    // world dir -> local input
    const fx = Math.sin(a.yaw), fz = Math.cos(a.yaw), rx = -Math.cos(a.yaw), rz = Math.sin(a.yaw);
    i.mz = dir.x * fx + dir.z * fz;
    i.mx = dir.x * rx + dir.z * rz;
    // step-ups the nav allows but that need a hop (pads are walked onto)
    if (wp && wp.y - a.pos.y > 0.6 && a.grounded && Math.hypot(wp.x - a.pos.x, wp.z - a.pos.z) < 2.5) i.jump = true;
    // flyers: take to the air in fights and to reach high goals
    if (a.def.frame === 'flyer') {
      const hGoal = (this.pathGoal?.y ?? 0) - a.pos.y;
      const wantAir = (this.mode === 'fight' || this.mode === 'support') && a.flight > 30 && !a.has('grounded', t);
      if (wantAir && t > this.flyUntil) this.flyUntil = t + 1.5 + Math.random() * 1.5;
      const gnd = w.level.groundAt(a.pos.x, a.pos.z, a.pos.y);
      const alt = a.pos.y - (gnd === -Infinity ? a.pos.y - 5 : gnd);
      i.jumpHeld = (t < this.flyUntil && alt < 4.5 && a.flight > 10) || (hGoal > 1.2 && a.flight > 10) || (gnd === -Infinity && a.flight > 5);
      if (i.jumpHeld && a.grounded) i.jump = true;
      i.descend = false;
    } else if (a.def.jets) {
      // thruster mechs: burn up to meet an airborne target in hammer range (drones hovering out of reach)
      const tg = this.target, up = tg ? tg.pos.y - a.pos.y : 0, near = tg ? Math.hypot(tg.pos.x - a.pos.x, tg.pos.z - a.pos.z) : 99;
      const want = !!tg && tg.alive && up > 2.2 && near < 9 && a.flight > 12 && (a.flying || a.flight > 55);
      i.jumpHeld = want ? up > 0.8 : i.jump;
      if (want && a.grounded) i.jump = true;
    } else i.jumpHeld = i.jump || t < (a.sv.botGrind ?? 0);
    // unstick
    if (t - this.stuck.t > 1.2) {
      const moved = Math.hypot(a.pos.x - this.stuck.x, a.pos.z - this.stuck.z);
      const wanted = Math.hypot(i.mx, i.mz) > 0.3 && !a.has('root', t) && !a.has('stun', t) && !a.barrier.up;
      if (wanted && moved < 0.35) {
        this.stuckCount++; i.jump = true; this.strafe *= -1; this.repathAt = 0;
        this.path = this.nav.find(a.pos, this.goal) ?? [];
      }
      this.stuck = { x: a.pos.x, z: a.pos.z, t };
    }
    void dt;
  }

  // ------------------------------------------------------------------ aiming / firing
  private aimPoint(): V3 | null {
    const a = this.a, w = this.w;
    if (this.aimAt) return this.aimAt;
    const S = a.def.secondary;
    if (this.mode === 'support' && this.ally && this.ally !== a && this.ally.health < this.ally.maxHp * 0.97 && !isAbility(S) && S.heal) {
      const c = this.ally.center;
      return { x: c.x, y: c.y, z: c.z };
    }
    const tg = this.target;
    if (!tg) {
      if (this.path[0]) { const p = this.path[Math.min(2, this.path.length - 1)]; return { x: p.x, y: a.eye.y, z: p.z }; }
      return null;
    }
    const W = a.def.primary;
    const c = tg.center;
    const sp = W.speed ?? (W.kind === 'charge' ? 100 : 0);
    const tt = sp ? dist3(a.eye, c) / sp : 0;
    const e = this.aimErr * dist3(a.eye, c);
    return { x: c.x + tg.vel.x * tt + (Math.random() - 0.5) * e, y: c.y + tg.vel.y * tt * 0.5 + (Math.random() - 0.5) * e * 0.6, z: c.z + tg.vel.z * tt + (Math.random() - 0.5) * e };
  }

  private aim(dt: number) {
    const a = this.a, i = a.input;
    const p = this.aimPoint();
    if (!p) return;
    const e = a.eye;
    const yaw = Math.atan2(p.x - e.x, p.z - e.z);
    const pitch = Math.atan2(p.y - e.y, Math.hypot(p.x - e.x, p.z - e.z));
    if (this.snap) { i.yaw = yaw; i.pitch = pitch; this.snap = false; return; }
    const rate = (4 + this.skill * 8) * dt;
    const dy = wrap(yaw - i.yaw), dp = pitch - i.pitch;
    i.yaw = wrap(i.yaw + Math.max(-rate, Math.min(rate, dy * Math.min(1, dt * 12))));
    i.pitch += Math.max(-rate, Math.min(rate, dp * Math.min(1, dt * 12)));
  }

  private onTarget(deg = 6) {
    const a = this.a, tg = this.target;
    if (!tg) return false;
    const e = a.eye, c = tg.center;
    const yaw = Math.atan2(c.x - e.x, c.z - e.z), pitch = Math.atan2(c.y - e.y, Math.hypot(c.x - e.x, c.z - e.z));
    const tol = deg * Math.PI / 180 + Math.atan2(tg.radius, dist3(e, c));
    return Math.abs(wrap(yaw - a.input.yaw)) < tol && Math.abs(pitch - a.input.pitch) < tol + 0.1;
  }

  private shoot() {
    const w = this.w, a = this.a, t = w.time, i = a.input, tg = this.target;
    const P = a.def.primary, S = a.def.secondary;
    i.fire = false; i.melee = false;
    i.alt = t < this.holdAlt;
    // supports heal first
    if (!isAbility(S) && S.heal && this.ally && this.ally !== a && this.ally.health < this.ally.maxHp * 0.97 && dist3(this.ally.pos, a.pos) < S.range + 2 && w.visible(a, this.ally)) {
      i.alt = true;
      if (S.kind === 'beam') return;
      if (!this.aimAtAlly()) i.alt = false;
      return;
    }
    if (!tg || !w.visible(a, tg)) { if (P.ammo && a.ammo < P.ammo * 0.4 && !tg) i.reload = true; if (P.kind === 'charge') i.fire = false; return; }
    const d = dist3(tg.pos, a.pos);
    if (P.kind === 'charge') {
      // hold to charge, release when full and on target
      if (a.charging && a.charge >= 0.95 && this.onTarget(2.5)) i.fire = false;
      else i.fire = d < P.range;
      return;
    }
    const inRange = d < P.range * (P.kind === 'hitscan' ? 0.8 : 1) + tg.radius;
    if (inRange && this.onTarget(P.kind === 'melee' ? 35 : P.kind === 'beam' ? 14 : 5)) i.fire = true;
    // quick melee when an enemy is in arm's reach (ranged heroes finish low targets / fight off divers this way)
    if (d < 1.2 + a.radius * 1.3 + tg.radius && t >= a.nextMelee && this.onTarget(30) && (P.kind !== 'melee' || Math.random() < 0.15)) i.melee = true;
    // twin chainguns: both triggers down together once on target - and emptied into anyone the stomp has knocked flat
    if (a.def.dualGuns && inRange && this.onTarget(7)) i.alt = true;
    if (a.def.dualGuns && inRange && tg.has('knockdown', t) && this.onTarget(12)) i.fire = i.alt = true;
    // melee secondaries / ranged secondaries
    if (!isAbility(S) && !S.heal && !a.def.dualGuns) {
      if (S.kind === 'melee' && d < S.range + tg.radius && this.onTarget(35)) i.alt = true;
      if (S.kind === 'projectile' && d > 4 && d < S.range && this.onTarget(4) && Math.random() < 0.25) i.alt = true;
    }
    if (a.def.id === 'raijin' && d > P.range + 1) i.fire = false;
  }

  private aimAtAlly() {
    const a = this.a, al = this.ally!;
    const e = a.eye, c = al.center;
    const yaw = Math.atan2(c.x - e.x, c.z - e.z);
    return Math.abs(wrap(yaw - a.input.yaw)) < 0.12;
  }

  /** Gantetsu's Shiko Stomp: would a slam landing here catch a crowd (2+ within a metre of its edge), or anyone in
   *  its heart? Only those the shockwave can reach count: on his level, nothing solid in between */
  private stompNow() {
    const w = this.w, a = this.a, eye = { x: a.pos.x, y: a.pos.y + 0.6, z: a.pos.z };
    let crowd = 0;
    for (const x of w.enemies(a)) {
      if (x.isRobot && x.def.id === 'bot_dummy') continue;
      const d = Math.hypot(x.pos.x - a.pos.x, x.pos.z - a.pos.z) - x.radius;
      if (d > STOMP_R - 1 || Math.abs(x.pos.y - a.pos.y) > STOMP_H || !w.level.lineOfSight(eye, x.center)) continue;
      if (d < STOMP_CORE || ++crowd >= 2) return true;
    }
    return false;
  }

  /** look at a point and fire an ability on the next tick */
  private castAt(slot: 'a1' | 'a2' | 'ult' | 'alt' | 'swoop', p?: V3) {
    const i = this.a.input;
    if (p) { this.aimAt = p; this.snap = true; this.aim(0); this.aimAt = null; }
    if (slot === 'alt') { this.holdAlt = this.w.time + 0.1; i.alt = true; }
    else i[slot] = true;
  }

  // ------------------------------------------------------------------ per-hero abilities (incl. rival counters)
  private abilities() {
    const w = this.w, a = this.a, t = w.time, tg = this.target;
    if (a.has('silence', t) || a.has('stun', t)) return;
    const foes = w.enemies(a).filter(x => !x.isRobot || x.def.id !== 'bot_dummy');
    const allies = w.allies(a);
    const d = tg ? dist3(tg.pos, a.pos) : 99;
    const near = (p: V3, r: number, list: Actor[]) => list.filter(x => dist3(x.pos, p) < r);
    const ultReady = a.ult >= a.def.ult.charge;
    // (bound by the Grand Dohyo's chains, castAbility refuses the dashes and teleports: don't spend the think on them)
    const rdy = (id: string) => a.ready(id, t) && !(LEASHED.has(id) && a.has('chained', t));
    const rival = foes.find(x => x.def.id === a.def.rival);
    const lowAllies = allies.filter(x => x.health / x.maxHp < 0.5 && dist3(x.pos, a.pos) < 20);
    const vis = (x: Actor) => w.visible(a, x);
    switch (a.def.id) {
      case 'tenkai': {
        // COUNTER: meet Gorgoth's Abyss Charge head-on with a Dawn Charge
        if (rival && rival.forced?.kind === 'abysscharge' && dist3(rival.pos, a.pos) < 20 && vis(rival) && rdy('dawncharge')) { this.castAt('a1', rival.center); break; }
        // Solar Shatter: grounded foes bunched in the cone toward the target
        if (tg && rdy('shatter')) {
          const ang = Math.atan2(tg.pos.x - a.pos.x, tg.pos.z - a.pos.z);
          const cone = foes.filter(x => vis(x) && !x.flying && Math.abs(x.pos.y - a.pos.y) < 1.5 && dist3(x.pos, a.pos) < 14
            && Math.abs(wrap(Math.atan2(x.pos.x - a.pos.x, x.pos.z - a.pos.z) - ang)) < 0.4);
          if (cone.length >= 2 || (cone.length === 1 && d < 7 && Math.random() < 0.25)) { this.castAt('a2', tg.pos); break; }
        }
        // Dawn Charge: a visible target on flat, solid ground in charge range (never charge over a drop)
        if (tg && d > 7 && d < 20 && vis(tg) && rdy('dawncharge') && Math.abs(tg.pos.y - a.pos.y) < 1.2 && Math.random() < 0.3) {
          let solid = true;
          for (let k = 1; k <= 5 && solid; k++) { const u = k / 5; solid = w.level.groundAt(a.pos.x + (tg.pos.x - a.pos.x) * u, a.pos.z + (tg.pos.z - a.pos.z) * u, a.pos.y + 1) > a.pos.y - 1.5; }
          if (solid) { this.castAt('a1', tg.center); break; }
        }
        // Dawn Colossus: wake up the giant when a fight is on (two foes close, or a duel going badly)
        if (ultReady && tg && d < 12 && (near(a.pos, 14, foes).length >= 2 || a.health / a.maxHp < 0.6)) { this.castAt('ult', tg.pos); break; }
        // Solar Bulwark: raise when under fire
        if (t - a.lastDamagedAt < 0.8 && a.barrier.hp > 350 && tg && d > 5) this.holdAlt = t + 1.2 + Math.random();
        break;
      }
      case 'haruto': {
        // pilot on foot: call the mech back the moment the gauge is full, roll out of trouble meanwhile
        if (ultReady) { this.castAt('ult'); break; }
        if (t - a.lastDamagedAt < 0.4 && rdy('pilotroll') && Math.random() < 0.3) { this.castAt('a1'); break; }
        break;
      }
      case 'mirei': {
        const noct = foes.find(x => x.def.id === 'nocturne');
        const ccd = allies.some(x => ['silence', 'grounded', 'root', 'tethered'].some(s => x.has(s, t)) && dist3(x.pos, a.pos) < 15);
        // COUNTER: pre-empt Silence Aria when Nocturne closes in on the team
        if (rdy('constellation') && (ccd || (noct && near(noct.pos, 15, allies).length >= 2) || lowAllies.length >= 2)) { this.castAt('a1'); break; }
        const dying = allies.filter(x => x.health / x.maxHp < 0.4 && t - x.lastDamagedAt < 1 && dist3(x.pos, a.pos) < 28 && vis(x))[0];
        if (dying && rdy('wish')) { this.castAt('a2', dying.center); break; }
        if (ultReady && a.def.ult.id === 'rebirth') {
          // Stellar Rebirth: two souls in reach with time left on their respawn (one, if she's the last one standing)
          const souls = soulsOf(w, a).filter(x => x.respawnAt - t > 1.2);
          if (souls.length >= 2 || (souls.length === 1 && !allies.some(x => x.alive && x !== a))) { this.castAt('ult'); break; }
        } else if (ultReady && lowAllies.length >= 2) { this.castAt('ult'); break; }
        // Starwing Swoop, the way a guardian-angel player uses it: escape a diver toward the safest teammate, or close the
        // gap to a hurt ally who is out of beam range - then slingshot / superjump out (never a joyride into the front line)
        if (rdy('swoop') && !a.has('swoop', t) && !a.has('grounded', t)) {
          const threatened = t - a.lastDamagedAt < 0.6 && a.health / a.maxHp < 0.65;
          const beam = !isAbility(a.def.secondary) ? a.def.secondary.range : 18;
          const cand = allies.filter(x => x !== a && !x.isRobot && vis(x) && dist3(x.pos, a.pos) < 29 && (threatened ? dist3(x.pos, a.pos) > 6 && near(x.pos, 8, foes).length === 0 : dist3(x.pos, a.pos) > beam - 2 && x.health / x.maxHp < 0.6))
            .sort((p, q) => (threatened ? dist3(q.pos, a.pos) - dist3(p.pos, a.pos) : p.health / p.maxHp - q.health / q.maxHp));
          const to = cand[0];
          if (to) {
            const r = Math.random();
            this.swoopExit = r < 0.35 ? 'up' : r < 0.6 ? 'fwd' : '';
            this.castAt('swoop', to.center); break;
          }
        }
        break;
      }
      case 'kaien': {
        const kage = foes.find(x => x.def.id === 'kagemaru');
        // COUNTER: seal the Shade Fang (the AI knows roughly where he lurks even when veiled)
        if (kage && rdy('seal') && dist3(kage.pos, a.pos) < 18 && (kage.has('stealth', t) || dist3(kage.pos, a.pos) < 10)) { this.castAt('a2', { ...kage.pos }); break; }
        if (tg && rdy('seal') && near(tg.pos, 7, foes).length >= 2 && d < 20) { this.castAt('a2', { ...tg.pos }); break; }
        // Divine Seal Storm: a fight around him (two or more foes inside its reach), or him being dived
        if (ultReady && (near(a.pos, 15, foes).length >= 2 || (tg && d < 9 && t - a.lastDamagedAt < 0.8 && a.health / a.maxHp < 0.7))) { this.castAt('ult'); break; }
        if (rdy('spiritstep') && a.health / a.maxHp < 0.4 && tg && d < 8) this.castAt('a1');
        break;
      }
      case 'raijin': {
        const enra = foes.find(x => x.def.id === 'enra');
        const chainIncoming = w.projs.some(p => p.special === 'chain' && p.team !== a.team && dist3(p.pos, a.pos) < 12);
        // COUNTER: parry the chain / the oni's fists
        if (rdy('parry') && (chainIncoming || (enra && dist3(enra.pos, a.pos) < 4.5 && vis(enra)) || w.projs.filter(p => p.team !== a.team && dist3(p.pos, a.pos) < 6).length >= 3)) { this.castAt('a2'); break; }
        const land = tg ? { x: a.pos.x + (tg.pos.x - a.pos.x) / d * 12, z: a.pos.z + (tg.pos.z - a.pos.z) / d * 12 } : null;
        const safe = land && w.level.groundAt(land.x, land.z, a.pos.y + 1) > a.pos.y - 3 && w.level.groundAt((a.pos.x + land.x) / 2, (a.pos.z + land.z) / 2, a.pos.y + 1) > a.pos.y - 3;
        if (tg && safe && rdy('flashstep') && d > 5 && d < 13 && vis(tg) && !a.has('sealed', t)) { this.castAt('a1', tg.center); a.input.mz = 1; a.input.mx = 0; break; }
        if (a.def.ult.id === 'susanoo') {
          // Storm Sovereign: three enemies under open sky within its reach (two if one is a tank), and not from the brink
          const under = near(a.pos, 10, foes).filter(x => skyOpen(w, x));
          if (ultReady && (under.length >= 3 || (under.length >= 2 && under.some(x => x.def.role === 'tank'))) && a.health / a.maxHp > 0.3) this.castAt('ult');
        } else if (ultReady && tg && d < 8 && a.health / a.maxHp > 0.45) this.castAt('ult');
        break;
      }
      case 'hayate': {
        const seiran = foes.find(x => x.def.id === 'seiran');
        // COUNTER: turn his brother's arrows (and any volley) back - the blade only covers his front, so he faces the shots
        const volley = w.projs.filter(p => p.team !== a.team && dist3(p.pos, a.pos) < 7);
        if (rdy('mirrorwater') && ((seiran && vis(seiran) && dist3(seiran.pos, a.pos) < 40 && t - seiran.anim.attackAt < 0.3) || volley.length >= 3)) { this.castAt('a2', seiran && vis(seiran) ? seiran.center : volley[0]?.pos); break; }
        const land = tg ? { x: a.pos.x + (tg.pos.x - a.pos.x) / d * 15, z: a.pos.z + (tg.pos.z - a.pos.z) / d * 15 } : null;
        const safe = land && w.level.groundAt(land.x, land.z, a.pos.y + 1) > a.pos.y - 3;
        if (tg && safe && rdy('currentdash') && d > 4 && d < 15 && vis(tg) && (tg.health / tg.maxHp < 0.5 || Math.random() < 0.02)) { this.castAt('a1', tg.center); a.input.mz = 1; a.input.mx = 0; break; }
        if (ultReady && tg && d < 14 && near(tg.pos, 10, foes).length >= 2) this.castAt('ult');
        break;
      }
      case 'seiran': {
        const hayate = foes.find(x => x.def.id === 'hayate');
        if (hayate && rdy('echoarrow') && dist3(hayate.pos, a.pos) < 30 && !vis(hayate)) { this.castAt('a2', hayate.center); break; }
        if (rdy('riverstep') && tg && d < 6) { this.castAt('a1'); break; }
        if (ultReady && tg && near(tg.pos, 6, foes).length >= 2) { this.castAt('ult', tg.center); break; }
        break;
      }
      case 'yuzu': {
        const hex = foes.find(x => x.def.id === 'hex');
        const strung = allies.find(x => x.has('tethered', t) || x.has('antiheal', t));
        // COUNTER: sever Hex's strings / hexes on allies
        if (strung && rdy('reveal') && dist3(strung.pos, a.pos) < 45) { this.castAt('a2', strung.center); break; }
        const kage = foes.find(x => x.def.id === 'kagemaru' && x.has('stealth', t) && allies.some(al => dist3(al.pos, x.pos) < 10));
        if (kage && rdy('reveal')) { this.castAt('a2', kage.center); break; }
        if (rdy('sunhop') && tg && d < 7) { this.castAt('a1'); break; }
        if (ultReady && tg && near(tg.pos, 8, foes).length >= 2) { this.castAt('ult', { ...tg.pos }); break; }
        if (hex && hex.has('tethered', t)) void 0;
        break;
      }
      case 'gorgoth': {
        const ten = foes.find(x => x.def.id === 'tenkai');
        // COUNTER: Null Lance straight into the Solar Bulwark
        if (ten && ten.barrier.up && dist3(ten.pos, a.pos) < 9 && rdy('nulllance')) { this.castAt('a2', ten.center); break; }
        const wished = foes.find(x => x.shields.some(s => s.kind === 'wish') && dist3(x.pos, a.pos) < 8);
        if (wished && rdy('nulllance')) { this.castAt('a2', wished.center); break; }
        if (tg && d < 8 && rdy('nulllance') && Math.random() < 0.5) { this.castAt('a2', tg.center); break; }
        if (tg && d > 5 && d < 14 && rdy('abysscharge') && vis(tg) && Math.abs(tg.pos.y - a.pos.y) < 1.5) { this.castAt('a1', tg.center); break; }
        if (rdy('plating') && t - a.lastDamagedAt < 0.5 && a.health / a.maxHp < 0.7) { this.castAt('alt'); break; }
        if (ultReady && tg && d < 16 && near(tg.pos, 9, foes).length >= 2) this.castAt('ult', tg.center);
        break;
      }
      case 'nocturne': {
        const mirei = foes.find(x => x.def.id === 'mirei' && x.flying && dist3(x.pos, a.pos) < 12 && vis(x));
        const rai = foes.find(x => x.def.id === 'raijin' && dist3(x.pos, a.pos) < 11 && vis(x));
        // COUNTER: ground the Starweaver
        if (rdy('silence') && (mirei || rai)) { this.castAt('a1', (mirei ?? rai)!.center); break; }
        if (rdy('silence') && tg && d < 10 && near(tg.pos, 5, foes).length >= 2) { this.castAt('a1', tg.center); break; }
        const fighter = allies.find(x => x !== a && x.def.role !== 'support' && this.target && dist3(x.pos, this.target.pos) < 10 && dist3(x.pos, a.pos) < 25 && vis(x));
        if (fighter && rdy('bloodpact')) { this.castAt('a2', fighter.center); break; }
        if (ultReady && lowAllies.length >= 2) this.castAt('ult');
        break;
      }
      case 'hex': {
        const heals = foes.filter(x => x.def.role === 'support');
        const healed = foes.find(x => heals.some(h => h.beamTarget === x || (h.def.id === 'kaien' && dist3(h.pos, x.pos) < 20)) && dist3(x.pos, a.pos) < 22 && vis(x));
        // COUNTER: curse whoever the Zenith healers are keeping alive
        if (rdy('grievous') && healed && healed.health / healed.maxHp < 0.8) { this.castAt('a2', healed.pos); break; }
        const yuzu = foes.find(x => x.def.id === 'yuzu' && dist3(x.pos, a.pos) < 19 && vis(x));
        if (rdy('marionette') && (yuzu || (tg && d < 19 && vis(tg)))) { this.castAt('a1', (yuzu ?? tg)!.center); break; }
        // Grand Puppet Theater: raise the army when a fight is on - two or more of them close, or one on top of him
        const heroes = foes.filter(x => !x.isSummon);
        if (ultReady && (near(a.pos, 18, heroes).length >= 2 || (tg && !tg.isSummon && d < 9 && a.health / a.maxHp < 0.7))) this.castAt('ult');
        break;
      }
      case 'kagemaru': {
        // COUNTER: slice Kaien's seals apart
        const seal = w.zones.find(z => z.team !== a.team && (z.kind === 'seal' || z.kind === 'sanctuary') && Math.hypot(z.x - a.pos.x, z.z - a.pos.z) < z.r + 9);
        if (seal) {
          this.goal = { x: seal.x, y: seal.y, z: seal.z }; this.path = this.nav.find(a.pos, this.goal) ?? [];
          if (Math.hypot(seal.x - a.pos.x, seal.z - a.pos.z) < seal.r + 3.5) { this.castAt('alt', { x: seal.x, y: seal.y + 1, z: seal.z }); break; }
        }
        if (tg && d > 16 && rdy('veil') && !a.has('stealth', t)) { this.castAt('a2'); break; }
        if (tg && d > 5 && d < 15 && rdy('shadowstep') && vis(tg)) { this.castAt('a1', tg.pos); break; }
        if (ultReady && (near(a.pos, 14, foes).length >= 2 || (tg && tg.health < 130 && d < 14))) this.castAt('ult');
        break;
      }
      case 'hibiki': {
        // the track: heal when anyone near is hurt, tempo when the team is healthy and on the move (or chasing / escaping)
        const inAura = allies.filter(x => dist3(x.pos, a.pos) < 12);
        const hurt = inAura.filter(x => x.health / x.maxHp < 0.7);
        const wantHeal = hurt.length > 0 || a.health / a.maxHp < 0.6;
        if (rdy('crossmix') && (wantHeal ? a.sv.track === 1 : a.sv.track !== 1 && (!tg || d > 18) && inAura.length >= 2)) { this.castAt('a1'); break; }
        // Max Volume: a burst of healing when several are low, or a sprint when the whole team is pushing in
        if (rdy('maxvolume') && ((!a.sv.track && hurt.filter(x => x.health / x.maxHp < 0.5).length >= 2) || (a.sv.track === 1 && tg && d < 16 && inAura.length >= 3))) { this.castAt('a2'); break; }
        // Scratch Wave: knock divers off him and his healers, or off a ledge
        const diver = foes.find(x => dist3(x.pos, a.pos) < 5.5 && vis(x));
        if (rdy('scratch') && diver) { this.castAt('alt', diver.center); break; }
        // Bass Drop: the team is taking a beating together, or an enemy ultimate just went up close by
        const enemyUlt = foes.some(x => t - x.anim.castAt < 1.5 && x.anim.castId === x.def.ult.id && dist3(x.pos, a.pos) < 25);
        if (ultReady && (near(a.pos, 25, allies).filter(x => x.health / x.maxHp < 0.55).length >= 2 || (enemyUlt && near(a.pos, 25, allies).length >= 2))) { this.castAt('ult'); break; }
        // Mag-Grind: moving between fights with a wall alongside, jump on it and ride
        if (!tg && a.grounded && Math.hypot(a.vel.x, a.vel.z) > 4 && t > (a.sv.botGrind ?? 0) + 3 && Math.random() < 0.05) {
          const hs = Math.hypot(a.vel.x, a.vel.z), vx = a.vel.x / hs, vz = a.vel.z / hs;
          const wall = [[-vz, vx], [vz, -vx]].some(([x, z]) => { const h = w.level.ray({ x: a.pos.x, y: a.pos.y + 1, z: a.pos.z }, { x, y: 0, z }, 1.6); return h && Math.abs(h.ny) < 0.3; });
          if (wall) { a.input.jump = true; a.sv.botGrind = t + 1.2 + Math.random() * 1.5; }
        }
        break;
      }
      case 'tomoe': {
        const st = a.sv.fang ?? 0, since = t - (a.sv.fangAt ?? t);
        // the Fang is out: yank its victim in once the wound has bitten (at once for a flyer - COUNTER), call it off a wall
        if (st === 3) {
          const stuck = w.actors.find(x => x.id === a.sv.fangTgt);
          if (stuck && (stuck.flying || (since > 0.5 && dist3(stuck.pos, a.pos) > 5) || since > 2.5)) { this.castAt('alt'); break; }
        } else if (st === 2 && since > 0.8) { this.castAt('alt'); break; }
        // Crescent Warpath: fly through a crowd (the mark is worth most with the team there to use it), or run down a
        // wounded target; never from so close that the flight carries her far past the fight and out of it
        if (ultReady && tg && vis(tg) && d > 3 && d < 16 && Math.abs(tg.pos.y - a.pos.y) < 2.5
          && (near(tg.pos, 5, foes).length >= 2 || tg.health / tg.maxHp < 0.4 || (near(tg.pos, 14, allies).length >= 2 && near(tg.pos, 6, foes).length >= 1 && d > 8))) { this.castAt('ult', tg.center); break; }
        // Horagai War Call: under fire, or the team diving in together
        if (rdy('warcall') && ((t - a.lastDamagedAt < 0.6 && a.health / a.maxHp < 0.7) || (tg && d < 12 && near(a.pos, 15, allies).length >= 3))) { this.castAt('a1'); break; }
        // Crescent Reaping: everyone inside axe reach
        if (rdy('reaping') && tg && d < 5 && vis(tg)) { this.castAt('a2', tg.center); break; }
        // Crescent Fang: at range, and the Diva out of the sky first
        const noc = foes.find(x => x.def.id === 'nocturne' && x.flying && dist3(x.pos, a.pos) < 25 && vis(x));
        if (!st && rdy('crescent') && (noc || (tg && d > 6 && d < 24 && vis(tg)))) { this.castAt('alt', (noc ?? tg)!.center); break; }
        break;
      }
      case 'gantetsu': {
        const ten = foes.find(x => x.def.id === 'tenkai');
        const rushing = a.has('tachiai', t);
        // in the rush (the leap out of it is decided every tick, in think) or in the air over the slam: nothing else -
        // SHIFT again would end the rush with no leap
        if (rushing || a.has('stompair', t)) break;
        // COUNTER: rush straight through the Solar Bulwark (it can't stop him, and it cracks), or meet a Dawn Charge head-on
        if (ten && vis(ten) && rdy('tachiai') && ((ten.barrier.up && dist3(ten.pos, a.pos) < 13) || (ten.forced?.kind === 'dawncharge' && dist3(ten.pos, a.pos) < 18))) { this.castAt('a1', ten.center); break; }
        // Grand Dohyo: chain a crowd inside the ring (8 s, no dashes or flight out of it) - or a duel he's winning
        const ring = foes.filter(x => Math.hypot(x.pos.x - a.pos.x, x.pos.z - a.pos.z) < 8 && Math.abs(x.pos.y - a.pos.y) < 6);
        if (ultReady && (ring.length >= 2 || (tg && d < 7 && tg.health / tg.maxHp < 0.5 && a.health / a.maxHp > 0.5))) { this.castAt('ult', tg?.center); break; }
        // Taiko Heartbeat (3 s: 40% less damage taken, the guns' damage comes back as health): under fire, the team
        // brawling around him, or the guns on someone his stomp has just laid out
        const downed = tg && tg.has('knockdown', t) && d < 12 && vis(tg);
        if (rdy('taiko') && ((t - a.lastDamagedAt < 0.6 && a.health / a.maxHp < 0.8) || (downed && a.health / a.maxHp < 0.9)
          || near(a.pos, 12, allies).filter(x => x !== a && t - x.lastDamagedAt < 1).length >= 2)) { this.castAt('a2'); break; }
        // a target on the ground is there to be shot: no rushing past it
        if (downed) break;
        // Tachiai Rush: close the gap on a visible target across solid ground
        if (tg && vis(tg) && rdy('tachiai') && d > 6 && d < 18 && Math.abs(tg.pos.y - a.pos.y) < 1.5 && Math.random() < 0.35) {
          let solid = true;
          for (let k = 1; k <= 5 && solid; k++) { const u = k / 5; solid = w.level.groundAt(a.pos.x + (tg.pos.x - a.pos.x) * u, a.pos.z + (tg.pos.z - a.pos.z) * u, a.pos.y + 1) > a.pos.y - 1.5; }
          if (solid) { this.castAt('a1', tg.center); break; }
        }
        break;
      }
      case 'enra': {
        const rai = foes.find(x => x.def.id === 'raijin' && dist3(x.pos, a.pos) < 17 && vis(x));
        // COUNTER: chain Raijin (especially mid Flash Step)
        if (rdy('chain') && rai && (rai.forced?.kind === 'flashstep' || dist3(rai.pos, a.pos) > 5)) { this.castAt('a1', rai.center); break; }
        if (rdy('chain') && tg && d > 7 && d < 17 && vis(tg)) { this.castAt('a1', tg.center); break; }
        if (rdy('brand') && tg && d < 6) { this.castAt('a2', tg.center); break; }
        // Crimson Effigy: a fight in his perimeter - two or more within 12 m, or the rival close and him still standing
        if (ultReady && ((near(a.pos, 12, foes).length >= 2) || (tg && d < 8 && a.health / a.maxHp > 0.4))) this.castAt('ult');
        break;
      }
    }
  }

  // ------------------------------------------------------------------ training robots
  private robot(dt: number) {
    const w = this.w, a = this.a, t = w.time, i = a.input;
    const players = w.enemies(a).filter(x => !x.isRobot);
    const tg = players.filter(x => dist3(x.pos, a.pos) < 35 && w.visible(a, x)).sort((p, q) => dist3(p.pos, a.pos) - dist3(q.pos, a.pos))[0];
    i.fire = false; i.mx = 0; i.mz = 0;
    if (a.def.id === 'bot_sentry') {
      // patrol along Z in its lane
      const base = a.spawn;
      const dir = Math.sin(t * 0.35 + a.id) > 0 ? 1 : -1;
      const f = { x: 0, z: dir };
      const fx = Math.sin(a.yaw), fz = Math.cos(a.yaw), rx = -Math.cos(a.yaw), rz = Math.sin(a.yaw);
      i.mz = f.x * fx + f.z * fz; i.mx = f.x * rx + f.z * rz;
      if (Math.abs(a.pos.z - base[1]) > 7 && Math.sign(a.pos.z - base[1]) === dir) { i.mz = 0; i.mx = 0; }
      if (tg) {
        this.target = tg;
        const c = tg.center, e = a.eye;
        i.yaw = Math.atan2(c.x - e.x, c.z - e.z); i.pitch = Math.atan2(c.y - e.y, Math.hypot(c.x - e.x, c.z - e.z));
        i.fire = Math.sin(t * 1.3 + a.id) > -0.2;
      }
    } else if (a.def.id === 'bot_drone') {
      const r = 6, ang = t * 0.5 + a.id;
      const gx = a.spawn[0] + Math.cos(ang) * r, gz = a.spawn[1] + Math.sin(ang) * r;
      const d = norm2(gx - a.pos.x, gz - a.pos.z);
      const fx = Math.sin(a.yaw), fz = Math.cos(a.yaw), rx = -Math.cos(a.yaw), rz = Math.sin(a.yaw);
      i.mz = d.x * fx + d.z * fz; i.mx = d.x * rx + d.z * rz;
      a.sv.hoverY = 3 + Math.sin(t * 0.9 + a.id) * 1.5;
    }
    void dt;
  }
}

function norm2(x: number, z: number) { const l = Math.hypot(x, z) || 1; return { x: x / l, z: z / l }; }
