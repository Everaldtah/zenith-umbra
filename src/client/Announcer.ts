// Minerva, the announcer (docs/minerva_intro_guide.md §2, the user 2026-11-29: "just like Athena in Overwatch"): which
// line the match calls for, read from edges in the World's state - the objective and its unlock countdown, the clock,
// rounds and match point, Stadium and Spar phases, the campaign director, humans dropping out of an online match. Pure:
// `say` is the voice (Soundscape -> VoiceDirector.announce, which keeps one announcer line at a time with a 4 s same-key
// cooldown) or a test's recorder; `hero` is the local hero's own call that follows some lines. Team-relative lines use
// the local player's team. The Unity edition's MatchAudio.Objective() keeps the same table.
import type { Actor } from '../game/Actor';
import type { Spar } from '../game/spar';
import type { TeamId } from '../data/heroes';
import { ROUNDS_TO_WIN, type World } from '../game/World';

/** the campaign Director as far as the announcer reads it */
type Dir = { state: string };

export class Announcer {
  private O: Record<string, any> = {};
  constructor(public say: (key: string, delayMs?: number) => void, public hero: (key: string, delayMs: number) => void = () => {}) {}
  reset() { this.O = {}; }

  /** the line a match opens with: the Training Grounds and campaign levels have their own; the Intro Guide (it has its
   *  own script) and the hero gallery none */
  static opening(w: World): string | null {
    if (w.mode === 'tutorial' || w.mode === 'gallery') return null;
    return w.mode === 'training' ? 'training_welcome' : w.mode === 'campaign' ? 'camp_start' : 'match_start';
  }

  update(w: World, me: Actor | null, spar?: Spar | null) {
    const O = this.O, my: TeamId = me?.team ?? 'zenith', foe: TeamId = my === 'zenith' ? 'umbra' : 'zenith', t = w.time, say = this.say;
    const once = (k: string, v: unknown, fn: () => void) => { if (O[k] !== undefined && O[k] !== v) fn(); O[k] = v; };
    this.humans(w);
    // modes with a match objective and clock (not the Training Grounds, the guide, the hero gallery or the campaign)
    const arena = !['training', 'tutorial', 'gallery', 'campaign'].includes(w.mode);
    // (followed every frame, so the first winner is an edge: victory / defeat)
    once('win', w.winner ?? '', () => say(w.mode === 'campaign' ? (w.winner === 'zenith' ? 'camp_victory' : 'camp_wipe') : w.winner === my ? 'victory' : 'defeat'));
    if (w.winner) return;
    const dir = w.director as unknown as Dir | null;
    if (dir) {
      // campaign: the first fight of the level, the colossus, a squad wipe (regroup - the campaign has no defeat)
      once('camp', dir.state, () => {
        if (dir.state === 'fight' && !O.fought) { O.fought = true; say('camp_fight'); }
        else if (dir.state === 'boss') say('camp_boss');
        else if (dir.state === 'wipe') say('camp_wipe');
      });
    }
    const S = w.stadium;
    if (S) {
      once('swins', `${S.wins.zenith}-${S.wins.umbra}`, () => { say(S.wins[my] > (O.smine ?? 0) ? 'round_won' : 'round_lost'); O.smine = S.wins[my]; });
      once('sphase', S.phase, () => {
        if (S.phase === 'fight') say('round_start');
        // (after the round's result: that gets a moment to itself first)
        else if (S.phase === 'armory' && S.round >= 2) say('armory_open', 2500);
      });
    }
    if (spar) {
      once('spar', spar.phase, () => {
        if (spar.phase === 'fight') say('spar_start');
        else if (spar.phase === 'done') say(spar.wins.you > spar.wins.them ? 'spar_won' : 'spar_lost');
      });
    }
    if (w.rules === 'control') {
      const P = w.point, C = w.control, fight = C.phase === 'fight';
      this.countdown(P.unlockAt, t, fight, true);
      once('open', t >= P.unlockAt && fight, () => { if (t >= P.unlockAt && fight) { say('point_open'); this.hero('attack_point', 1600); } });
      this.point(w, my);
      once('ot', C.overtime, () => { if (C.overtime) say('overtime'); });
      once('wins', `${C.wins.zenith}-${C.wins.umbra}`, () => { const mine = C.wins[my]; say(mine > (O.mine ?? 0) ? 'round_won' : 'round_lost'); O.mine = mine; });
      // a round that one team can win the match in is match point; the decider stays "Final round"
      once('round', C.round, () => {
        const R = ROUNDS_TO_WIN - 1;
        say(C.round >= 3 ? 'round_3' : C.wins[my] === R ? 'match_point_us' : C.wins[foe] === R ? 'match_point_them' : 'round_2');
      });
    } else if (w.rules === 'push') {
      const M = w.push;
      this.countdown(M.unlockAt, t, true, false);
      once('open', t >= M.unlockAt, () => { if (t >= M.unlockAt) { say('float_unlock'); this.hero('push', 2600); } });
      once('owner', M.owner, () => { if (M.owner) say(M.owner === my ? 'float_moving' : 'float_enemy'); });
      once('con', M.contested, () => { if (M.contested) say('float_contested'); });
      once('cp', M.checkpoint, () => { if (M.checkpoint > 0) say('float_checkpoint'); });
      once('ot', M.overtime, () => { if (M.overtime) say('overtime'); });
      // the lead: whoever has pushed furthest, with 1 m of hysteresis; quiet for the first 10 s after the unlock
      const lead: TeamId | null = M.best.zenith > M.best.umbra + 1 ? 'zenith' : M.best.umbra > M.best.zenith + 1 ? 'umbra' : O.lead ?? null;
      if (lead !== (O.lead ?? null)) { O.lead = lead; if (t > M.unlockAt + 10) say(lead === my ? 'float_lead_us' : 'float_lead_them'); }
    } else if (arena) {
      // the single-round point (the web edition's match, Stadium's rounds): the same calls as Control's point
      const P = w.point, open = t >= P.unlockAt && (!S || S.phase === 'fight');
      once('open', open, () => { if (open) { say('point_open'); this.hero('attack_point', 1600); } });
      this.point(w, my);
    }
    // the clock, where it ends the match (Stadium plays timed rounds instead)
    if (arena && !S) {
      const left = w.timeLimit - t;
      if (w.timeLimit > 90) once('minute', left < 60, () => { if (left < 60 && left > 0) say('one_minute'); });
      once('thirty', left < 30, () => { if (left < 30 && left > 0) say('thirty'); });
    }
  }

  /** the capture point's calls: capturing, taken / lost, contested (both teams on it while it's capturable, 6 s apart) */
  private point(w: World, my: TeamId) {
    const O = this.O, P = w.point, t = w.time;
    const once = (k: string, v: unknown, fn: () => void) => { if (O[k] !== undefined && O[k] !== v) fn(); O[k] = v; };
    once('cap', P.capTeam, () => { if (P.capTeam) this.say(P.capTeam === my ? 'we_capture' : 'they_capture'); });
    once('owner', P.owner, () => {
      if (P.owner) this.say(P.owner === my ? 'point_taken' : 'point_lost');
      if (P.owner && P.owner !== my) this.hero('contest', 1500);
    });
    const con = P.contested && t >= P.unlockAt;
    once('con', con, () => { if (con && t - (O.conAt ?? -99) >= 6) { O.conAt = t; this.say('point_contested'); } });
  }

  /** the unlock countdown: "ten seconds" when the wait is long enough to need it (Control), then 5..1 */
  private countdown(unlockAt: number, t: number, active: boolean, soon: boolean) {
    const O = this.O;
    // a new countdown (the match start, or a Control round's): measured from when it began
    if (O.unlockAt !== unlockAt) { O.unlockAt = unlockAt; O.unlockFrom = t; }
    const left = unlockAt - t, n = active && left > 0 ? Math.ceil(left) : 0;
    if (O.count !== undefined && O.count !== n && n >= 1 && n <= 5) this.say(`count_${n}`);
    O.count = n;
    const s = active && left > 0 && left <= 10;
    if (soon && O.soon !== undefined && s && !O.soon && unlockAt - O.unlockFrom > 12) this.say('point_soon');
    O.soon = s;
  }

  /** a human dropping out of (or into) a networked match: their hero changes hands (FastSync: the AI takes it over) */
  private humans(w: World) {
    const O = this.O, now = new Set(w.actors.filter(a => a.netId).map(a => a.id));
    // (the first few seconds a client is still learning who is who from the host's snapshots)
    const prev: Set<number> | undefined = O.humans;
    if (prev && w.time > 5) {
      if ([...prev].some(id => !now.has(id) && w.actors.some(a => a.id === id))) this.say('player_left');
      else if ([...now].some(id => !prev.has(id))) this.say('player_joined');
    }
    O.humans = now;
  }
}
