// Minerva as the announcer (docs/minerva_intro_guide.md §2): the triggers driven from real Worlds - the unlock countdown,
// match point, the clock, contested points, the Mikoshi's checkpoints and lead, Stadium and Spar phases, the campaign,
// humans dropping out - and the line each match opens with.
import { World } from '../../src/game/World';
import { Stadium, FIRST_ARMORY_SECS } from '../../src/game/stadium';
import { createMatch } from '../../src/game/setup';
import { ARENA, COUNTDOWN } from '../../src/game/spar';
import { Announcer } from '../../src/client/Announcer';
import type { Actor } from '../../src/game/Actor';

const DT = 1 / 60;
/** an announcer that writes down what it says (and a hero call as '@key') */
function rec() {
  const said: string[] = [];
  const a = new Announcer((k, ms) => { said.push(ms ? `${k}+` : k); }, k => { said.push(`@${k}`); });
  return { a, said };
}
/** step the World (no-one in it unless the test adds them), the announcer watching every frame */
function run(w: World, A: Announcer, secs: number, me: Actor | null = null, each?: () => void) {
  for (let i = 0; i < Math.round(secs / DT); i++) { each?.(); w.step(DT); w.events.length = 0; A.update(w, me); }
}
/** stand an actor at (x, z), on the floor there (the first under `from`: the point sits under a roof) */
const at = (a: Actor, x: number, z: number, w?: World, from = 2) => { const g = w ? w.level.groundAt(x, z, from) : 0; a.pos = { x, y: Number.isFinite(g) ? g : 0, z }; a.vel = { x: 0, y: 0, z: 0 }; };

describe('Minerva - the announcer', () => {
  it('opens each match with its own line: match start, Training Grounds, the campaign; nothing in the guide', () => {
    expect(Announcer.opening(new World('lantern', 'quickplay'))).toBe('match_start');
    expect(Announcer.opening(new World('training', 'training'))).toBe('training_welcome');
    expect(Announcer.opening(new World('training', 'tutorial'))).toBeNull();
    expect(Announcer.opening(new World('training', 'gallery'))).toBeNull();
    expect(Announcer.opening(new World('lantern', 'campaign'))).toBe('camp_start');
  });

  it('Control: counts the last five seconds to the unlock, then the point opens; "ten seconds" only for a long wait', () => {
    const w = new World('lantern', 'quickplay'), { a, said } = rec();
    expect(w.rules).toBe('control');
    run(w, a, w.point.unlockAt + 0.5);
    expect(said).toEqual(['count_5', 'count_4', 'count_3', 'count_2', 'count_1', 'point_open', '@attack_point']);
    // a 30 s wait (unlock > 12 s after the start) gets the warning ten seconds out
    const w2 = new World('lantern', 'quickplay'), r2 = rec();
    w2.point.unlockAt = 30;
    run(w2, r2.a, 21);
    expect(r2.said).toEqual(['point_soon']);
  });

  it('Control: the point contested (once per 6 s), match point instead of round two, the decider stays "Final round"', () => {
    const w = new World('lantern', 'quickplay'), { a, said } = rec();
    const me = w.addHero('raijin', 'zenith'), foe = w.addHero('enra', 'umbra');
    const [px, py, pz] = w.map.point;
    w.time = w.point.unlockAt + 1;
    for (const x of [me, foe]) x.clear('spawnprot');
    run(w, a, 0.2, me);
    said.length = 0;
    // both teams on the point: contested; a flicker off and back inside 6 s is not called again
    run(w, a, 0.5, me, () => { at(me, px, pz, w, py + 1); at(foe, px + 1, pz, w, py + 1); });
    run(w, a, 0.5, me, () => { at(me, px, pz, w, py + 1); at(foe, px + 20, pz, w, py + 1); });
    run(w, a, 0.5, me, () => { at(me, px, pz, w, py + 1); at(foe, px + 1, pz, w, py + 1); });
    expect(said.filter(k => k === 'point_contested')).toHaveLength(1);
    // round 1 won 1-0: round 2 is our match point; 1-1: round 3 is the final round
    const C = w.control;
    said.length = 0;
    C.wins.zenith = 1; a.update(w, me);
    C.round = 2; a.update(w, me);
    expect(said).toEqual(['round_won', 'match_point_us']);
    const w2 = new World('lantern', 'quickplay'), r2 = rec(), me2 = w2.addHero('raijin', 'zenith');
    r2.a.update(w2, me2);
    w2.control.wins.umbra = 1; r2.a.update(w2, me2);
    w2.control.round = 2; r2.a.update(w2, me2);
    w2.control.wins.zenith = 1; r2.a.update(w2, me2);
    w2.control.round = 3; r2.a.update(w2, me2);
    expect(r2.said).toEqual(['round_lost', 'match_point_them', 'round_won', 'round_3']);
  });

  it('the clock: one minute and thirty seconds remaining (one minute only in a match longer than 90 s)', () => {
    const w = new World('lantern', 'skirmish'), { a, said } = rec();
    expect(w.rules).toBe('legacy');
    w.point.unlockAt = 1e9;           // (nobody on the point: only the clock talks)
    a.update(w, null);
    w.time = w.timeLimit - 62; run(w, a, 3);
    w.time = w.timeLimit - 32; run(w, a, 3);
    expect(said).toEqual(['one_minute', 'thirty']);
    const short = new World('lantern', 'skirmish'), r2 = rec();
    short.point.unlockAt = 1e9; short.timeLimit = 80;
    run(short, r2.a, 52);
    expect(r2.said).toEqual(['thirty']);
    // no clock in the Training Grounds or the guide
    const tr = new World('training', 'training'), r3 = rec();
    tr.time = tr.timeLimit - 70; run(tr, r3.a, 45);
    expect(r3.said).toEqual([]);
  });

  it('Mikoshi Rush: countdown, unlock, moving, a checkpoint, the lead changing hands (1 m hysteresis), overtime', () => {
    const w = new World('mile', 'quickplay'), { a, said } = rec();
    expect(w.rules).toBe('push');
    const me = w.addHero('raijin', 'zenith'); me.clear('spawnprot');
    const M = w.push;
    run(w, a, M.unlockAt + 0.2, me, () => at(me, -60, 20));
    expect(said).toEqual(['count_5', 'count_4', 'count_3', 'count_2', 'count_1', 'float_unlock', '@push']);
    said.length = 0;
    // walk it to the first checkpoint (a sixth of the route): the lead changed in the first 10 s, so it's not called
    for (let k = 0; k < 60 * 60 && M.checkpoint < 1; k++) run(w, a, DT, me, () => at(me, M.pos.x, M.pos.z));
    expect(M.checkpoint).toBe(1);
    expect(said).toEqual(['float_moving', 'float_checkpoint']);
    said.length = 0;
    M.best.umbra = M.best.zenith + 0.5; a.update(w, me);
    expect(said).toEqual([]);
    M.best.umbra = M.best.zenith + 2; a.update(w, me);
    M.best.zenith = M.best.umbra + 2; a.update(w, me);
    M.overtime = true; a.update(w, me);
    expect(said).toEqual(['float_lead_them', 'float_lead_us', 'overtime']);
  });

  it('victory and defeat for the local team; the campaign has its own (start, first fight, the colossus, a wipe, the win)', () => {
    const w = new World('lantern', 'quickplay'), { a, said } = rec(), me = w.addHero('raijin', 'zenith');
    a.update(w, me); w.end('umbra'); a.update(w, me); a.update(w, me);
    expect(said).toEqual(['defeat']);
    const c = new World('lantern', 'campaign'), r2 = rec(), m2 = c.addHero('raijin', 'zenith');
    const dir = { state: 'explore', update() {} };
    c.director = dir;
    const st = (s: string) => { dir.state = s; r2.a.update(c, m2); };
    st('explore'); st('fight'); st('explore'); st('fight'); st('boss'); st('wipe'); st('boss');
    c.end('zenith'); r2.a.update(c, m2);
    expect(r2.said).toEqual(['camp_fight', 'camp_boss', 'camp_wipe', 'camp_boss', 'camp_victory']);
  });

  it('Stadium: round start when the Armory closes, the round results, the Armory opening for round 2', () => {
    const w = new World('lantern', 'stadium'), { a, said } = rec(), me = w.addHero('raijin', 'zenith');
    w.stadium = new Stadium(w);
    run(w, a, FIRST_ARMORY_SECS + 0.5, me);
    expect(said).toEqual(['round_start']);
    said.length = 0;
    (w.stadium as any).endRound('zenith', 'test'); a.update(w, me);
    expect(said).toEqual(['round_won', 'armory_open+']);
  });

  it('Spar Arena: the duel begins on FIGHT, won or lost when the spar is done', () => {
    const m = createMatch('training', 'training', 'raijin'), w = m.world, me = m.player!, s = m.spar!, { a, said } = rec();
    me.clear('spawnprot');
    const f = s.arm({ hero: 'kagemaru', diff: 'easy', firstTo: 1 })!;
    const go = (secs: number) => { for (let i = 0; i < Math.round(secs / DT); i++) { w.step(DT); w.events.length = 0; a.update(w, me, s); } };
    go(0.1);
    me.pos = { x: ARENA.x, y: 0, z: ARENA.z - ARENA.hz + 1.5 };
    go(COUNTDOWN + 0.3);
    expect(said).toEqual(['spar_start']);
    w.damage(me, f, 5000, { kind: 'hitscan' });
    go(4);
    expect(said).toEqual(['spar_start', 'spar_won']);
  });

  it('a human dropping out of a networked match (the AI takes their hero) is called', () => {
    const w = new World('lantern', 'quickplay'), { a, said } = rec(), me = w.addHero('raijin', 'zenith'), them = w.addHero('enra', 'umbra');
    them.netId = 'peer-1';
    w.time = 6; a.update(w, me); a.update(w, me);
    expect(said).toEqual([]);
    them.netId = ''; a.update(w, me);
    expect(said).toEqual(['player_left']);
  });
});
