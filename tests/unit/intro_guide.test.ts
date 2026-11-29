// The Intro Guide (docs/minerva_intro_guide.md §3): the gate (new player / grandfathered / done) and a headless run of the
// whole guide - the player's inputs driven through all twelve steps in order, the lines it asks for, the flag at the end.
import { createTutorial } from '../../src/game/setup';
import { introState, markIntroDone, INTRO_KEY, STEPS, MARK_A, MARK_B, ZONE, FAR_DUMMY, GUIDE_START, HINT_AFTER, BUDDY_SIDE, RELOAD_LEFT, type GuideDialog, type GuideVoice } from '../../src/game/tutorial';
import type { World } from '../../src/game/World';
import type { Actor } from '../../src/game/Actor';

const DT = 1 / 60;
const kv = (init: Record<string, string> = {}) => {
  const m = new Map(Object.entries(init));
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, m };
};

describe('Intro Guide gate', () => {
  it('locks a new player: no flag and no matches on record', () => {
    expect(introState(() => false, kv())).toBe('new');
  });
  it('grandfathers a player whose career already holds matches, silently marking the guide done', () => {
    const s = kv();
    expect(introState(() => true, s)).toBe('done');
    expect(s.m.get(INTRO_KEY)).toBe('done');
  });
  it('stays open once the guide is done, matches or not', () => {
    const s = kv({ [INTRO_KEY]: 'done' });
    expect(introState(() => false, s)).toBe('done');
    const s2 = kv(); markIntroDone(s2);
    expect(introState(() => false, s2)).toBe('done');
  });
  it('never locks when there is no storage to remember the guide in', () => {
    expect(introState(() => false, null)).toBe('done');
    const broken = { getItem: () => { throw new Error('denied'); }, setItem: () => { throw new Error('denied'); } };
    expect(introState(() => false, broken)).toBe('done');
  });
});

/** a dialog that plays one line per tick, in order (the client's DialogQueue keeps them apart the same way) */
function fakeDialog() {
  const said: string[] = [], queue: { line: string; done?: () => void }[] = [];
  let chimes = 0;
  const io: GuideDialog = { say: (v: GuideVoice, k: string, done?: () => void) => { said.push(`${v === 'announcer' ? 'M' : 'Y'}:${k}`); queue.push({ line: k, done }); }, chime: () => { chimes++; } };
  return { io, said, pump: () => { const l = queue.shift(); l?.done?.(); }, get chimes() { return chimes; }, get idle() { return !queue.length; } };
}

function aimAt(me: Actor, p: { x: number; y: number; z: number }) {
  const e = me.eye, dx = p.x - e.x, dy = p.y - e.y, dz = p.z - e.z;
  me.input.yaw = Math.atan2(dx, dz); me.input.pitch = Math.atan2(dy, Math.hypot(dx, dz));
}
function walkTo(me: Actor, p: { x: number; z: number }) { aimAt(me, { x: p.x, y: me.eye.y, z: p.z }); me.input.mz = Math.hypot(p.x - me.pos.x, p.z - me.pos.z) > 0.6 ? 1 : 0; }

describe('Intro Guide', () => {
  it('runs all twelve steps in order from the player\'s inputs (Haruto on foot, Yuzu alongside) and marks the guide done', () => {
    const d = fakeDialog(), store = kv();
    const m = createTutorial(d.io, () => markIntroDone(store));
    const w: World = m.world, me = m.player!, g = m.guide, yuzu = g.buddy;
    // the guide's own world: Haruto on foot (the mech his base), Yuzu at his right; no Training robots, consoles or ult packs
    expect(w.mode).toBe('tutorial');
    expect([me.def.id, me.baseDef.id]).toEqual(['haruto', 'tenkai']);
    expect([me.pos.x, me.pos.z, me.yaw]).toEqual([GUIDE_START.x, GUIDE_START.z, GUIDE_START.yaw]);
    expect(w.actors).toEqual([me, yuzu]);
    expect([yuzu.def.id, yuzu.team, yuzu.isPlayer]).toEqual(['yuzu', 'zenith', false]);
    // (right = (-cos yaw, sin yaw): facing +x, the right is +z)
    expect(yuzu.pos.x).toBeCloseTo(GUIDE_START.x, 5); expect(yuzu.pos.z).toBeCloseTo(GUIDE_START.z + BUDDY_SIDE, 5);
    expect(w.ultPacks).toEqual([]);
    expect(m.range).toBeUndefined(); expect(m.spar).toBeUndefined();
    expect(w.events.some(e => e.t === 'demech' || e.t === 'msg')).toBe(false);       // (stepped out quietly)
    me.clear('spawnprot');

    const order: string[] = [];
    let i = 0, buddyToB = Infinity, buddyShots = 0, buddyJumps = 0, lastBuddyJump = yuzu.anim.jumpAt, reloadPressed = false;
    w.taps.push(e => { if (e.t === 'sfx' && e.actor === yuzu && /bow|arrow/.test(e.id)) buddyShots++; });
    const tick = () => {
      const inp = me.input, S = g.current, id = g.stage === 'active' ? S?.id : '';
      inp.mx = 0; inp.mz = 0; inp.sprint = false; inp.jump = inp.jumpHeld = false; inp.a1 = inp.a2 = inp.ult = inp.melee = inp.alt = inp.reload = false;
      inp.fire = false;
      if (id && order[order.length - 1] !== id) order.push(id);
      if (id === 'look') { inp.yaw += 0.04; inp.pitch = Math.sin(i * 0.05) * 0.3; }
      else if (id === 'move') walkTo(me, MARK_A);
      else if (id === 'sprint') { walkTo(me, MARK_B); inp.sprint = true; buddyToB = Math.min(buddyToB, Math.hypot(yuzu.pos.x - MARK_B.x, yuzu.pos.z - MARK_B.z)); }
      else if (id === 'jump') { if (me.grounded && i % 20 === 0) inp.jump = inp.jumpHeld = true; if (yuzu.anim.jumpAt !== lastBuddyJump) { buddyJumps++; lastBuddyJump = yuzu.anim.jumpAt; } }
      else if (id === 'shoot' || id === 'alt' || id === 'final') {
        // the blaster on the nearest target in sight (the Flare Round for the far one); walk in while it's far (~10 m) or
        // behind something (the barriers by the marker hide one dummy from it)
        const dist = (a: Actor) => Math.hypot(a.pos.x - me.pos.x, a.pos.z - me.pos.z), seen = (a: Actor) => w.level.lineOfSight(me.eye, a.center);
        const tg = g.bots.filter(b => b.alive).sort((a, b) => (seen(a) ? 0 : 100) + dist(a) - (seen(b) ? 0 : 100) - dist(b))[0];
        if (tg) {
          if (dist(tg) > 11 || !seen(tg)) walkTo(me, tg.pos);
          aimAt(me, tg.center);
          if (id === 'alt') inp.alt = true; else inp.fire = true;
        }
      }
      else if (id === 'reload') { if (!reloadPressed) { inp.reload = true; reloadPressed = true; } }
      else if (id === 'a1') { inp.mz = 1; inp.a1 = i % 2 === 0; }
      else if (id === 'ult') inp.ult = i % 2 === 0;
      else if (id === 'melee') inp.melee = i % 2 === 0;
      else if (id === 'obj') walkTo(me, ZONE);
      w.step(DT); w.events.length = 0;
      d.pump();
      i++;
    };
    for (; i < 60 * 400 && !(g.complete && d.idle); ) tick();

    expect(order).toEqual(STEPS.map(s => s.id));
    expect(order).toEqual(['look', 'move', 'sprint', 'jump', 'shoot', 'alt', 'reload', 'a1', 'melee', 'obj', 'final', 'ult']);
    expect(g.complete).toBe(true);
    expect(store.m.get(INTRO_KEY)).toBe('done');
    // the finale called Tenkai-Oh down: the recruit is the mech now
    expect(me.def.id).toBe('tenkai');
    // Yuzu ran ahead to marker B during the sprint, showed off a jump (the step is short here), never fired, still stands
    expect(buddyToB).toBeLessThan(6);
    expect(buddyJumps).toBeGreaterThanOrEqual(1);
    expect(buddyShots).toBe(0);
    expect(yuzu.alive).toBe(true); expect(yuzu.shots).toBe(0);
    // Minerva opens, Yuzu answers; every step's instruction then its ack; the close
    expect(d.said.slice(0, 2)).toEqual(['M:tut_start', 'Y:tut_hello']);
    for (const S of STEPS) {
      const a = d.said.indexOf(`M:${S.line}`), b = d.said.indexOf(`${S.ack[0] === 'announcer' ? 'M' : 'Y'}:${S.ack[1]}`, a);
      expect([S.id, a >= 0, b > a]).toEqual([S.id, true, true]);
    }
    expect(d.said.indexOf('Y:tut_final')).toBeGreaterThan(d.said.indexOf('M:tut_final'));
    expect(d.said.slice(-2)).toEqual(['M:tut_complete', 'Y:tut_bye']);
    expect(d.chimes).toBe(STEPS.length);
    // nothing of the guide's targets is left standing at the end
    expect(w.actors.filter(a => a !== me && a !== yuzu && a.alive)).toEqual([]);
  });

  it('places each drill where the spec says, hints once after 25 s, keeps Haruto on foot until the finale and Yuzu safe', () => {
    const d = fakeDialog();
    const m = createTutorial(d.io, () => {});
    const w = m.world, me = m.player!, g = m.guide, yuzu = g.buddy;
    const run = (secs: number, each?: () => void) => { for (let k = 0; k < Math.round(secs / DT); k++) { each?.(); w.step(DT); w.events.length = 0; d.pump(); } };
    run(0.5);
    expect(g.current?.id).toBe('look');
    run(HINT_AFTER + 1);
    expect(d.said.filter(x => x === 'M:tut_hint')).toHaveLength(1);
    run(HINT_AFTER + 1);
    expect(d.said.filter(x => x === 'M:tut_hint')).toHaveLength(1);
    // on foot, Call Tenkai-Oh's gauge (20/s for a pilot) waits for the finale: the mech can't be called mid-drill
    expect(me.def.id).toBe('haruto'); expect(me.ult).toBe(0);
    // with nothing up Yuzu walks at the recruit's right shoulder, looking where he looks
    me.input.yaw = me.yaw = 0;
    run(3);
    expect(Math.hypot(yuzu.pos.x - (me.pos.x - BUDDY_SIDE), yuzu.pos.z - (me.pos.z + 0.6))).toBeLessThan(1.3);
    expect(yuzu.yaw).toBeCloseTo(0, 5);
    // skip ahead: the far target (and the recruit's shots in the air when a step ends go with it)
    const jump = (id: string) => { while (g.current?.id !== id) { (g as any).begin(g.step + 1); } };
    jump('alt');
    expect(g.bots.map(b => [b.def.id, b.pos.x, b.pos.z])).toEqual([['bot_dummy', FAR_DUMMY[0], FAR_DUMMY[1]]]);
    expect(g.bots[0].team).toBe('umbra'); expect(g.bots[0].controller).toBeNull();
    me.input.alt = true; run(0.1); me.input.alt = false;
    expect(w.projs.some(p => p.owner === me)).toBe(true);
    jump('reload');
    expect(w.projs.some(p => p.owner === me)).toBe(false);
    expect(w.actors.filter(a => a.def.id === 'bot_dummy')).toHaveLength(0);
    expect(me.ammo).toBeLessThanOrEqual(RELOAD_LEFT); expect(me.reloadUntil).toBe(0);
    // the magazine running dry counts as the reload too
    run(0.6, () => { me.input.fire = true; });          // (three shots at 7 a second)
    me.input.fire = false;
    expect(me.reloadUntil).toBeGreaterThan(w.time);
    jump('final');
    expect(g.bots.map(b => b.def.id)).toEqual(['bot_drone', 'bot_drone', 'bot_sentry']);
    expect(g.bots.every(b => b.controller && b.noRespawn)).toBe(true);
    // a fallen target lies a moment, then is gone - and never comes back
    w.damage(me, g.bots[2], 9999, { kind: 'hitscan' });
    run(0.5); expect(w.actors).toContain(g.bots[2]);
    run(2); expect(w.actors).not.toContain(g.bots[2]);
    run(5); expect(g.bots[2].alive).toBe(false);
    // Yuzu is never in danger
    w.damage(g.bots[0], yuzu, 190, { kind: 'hitscan' }); run(DT);
    expect(yuzu.alive).toBe(true); expect(yuzu.health).toBeGreaterThanOrEqual(yuzu.maxHp * 0.6 - 1e-6);
    // the recruit going down in the final exercise: Minerva says so, and he's back on foot (not in the mech) after
    me.clear('spawnprot');
    w.kill(me, g.bots[0]);
    expect(d.said).toContain('M:tut_down');
    run(7);
    expect(me.alive).toBe(true); expect(me.def.id).toBe('haruto');
    // the finale: the ultimate is full, the card names it from the def the step began with
    jump('ult');
    expect(me.ult).toBe(me.def.ult.charge);
    expect(g.card()!.hero.ult.name).toBe('Call Tenkai-Oh');
    me.input.ult = true; run(DT); me.input.ult = false;
    expect(me.def.id).toBe('tenkai');
    expect(g.card()!.hero.id).toBe('haruto');
    run(0.5);
    expect(g.stage).not.toBe('active');
  });
});

describe('the dialog queue (Voice.ts)', () => {
  it('plays lines one at a time; a line with no audio shows its subtitle for ~2.5 s and the script carries on', async () => {
    const { DialogQueue, DIALOG_GAP, DIALOG_TEXT_SECS, voice } = await import('../../src/audio/Voice');
    const { sfx } = await import('../../src/audio/Sfx');
    // (no AudioContext here, so nothing can play: every line falls back to its words from the bank's list)
    sfx.bank.info = { sfx: {}, vo: { announcer: { tut_look: 1 } }, subs: { announcer: { tut_look: ['First, look around.'] } }, banks: {} };
    const subs: string[] = [], done: string[] = [];
    voice.onLine = (name, _c, text, cat, secs) => subs.push(`${name}|${text}|${cat}|${secs}`);
    const q = new DialogQueue();
    q.push('announcer', 'tut_look', { done: () => done.push('look') });
    q.push('yuzu', 'tut_look_ok', { done: () => done.push('ok') });
    const tick = (secs: number) => { for (let k = 0; k < Math.round(secs * 60); k++) q.tick(1 / 60); };
    tick(0.1);
    expect(subs).toEqual([`Minerva|First, look around.|guide|${DIALOG_TEXT_SECS}`]);
    tick(DIALOG_TEXT_SECS - 0.2);
    expect(done).toEqual([]);
    tick(0.2 + DIALOG_GAP + 0.05);
    expect(done).toEqual(['look']);
    expect(subs).toHaveLength(2);
    expect(subs[1].startsWith('Yuzu||guide|')).toBe(true);
    tick(DIALOG_TEXT_SECS + 0.1);
    expect(done).toEqual(['look', 'ok']);
    expect(q.busy).toBe(false);
    // leaving the guide drops what's queued, callbacks and all
    q.push('announcer', 'tut_look', { done: () => done.push('never') });
    tick(0.1); q.clear(); tick(5);
    expect(done).toEqual(['look', 'ok']);
    sfx.bank.info = null; voice.onLine = null;
  });
});
