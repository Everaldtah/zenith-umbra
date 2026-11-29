# Minerva + the Intro Guide (spec v1, 2026-11-29)

The user's ask: Minerva (the game's original AI voice, already the YouTube narrator) becomes the announcer "just like Athena
in Overwatch", in every mode and gameplay function where Overwatch's announcer speaks; and new players get an Intro Guide
that Minerva hosts with **Yuzu** as the playable hero who talks back ("Minerva and Yuzu, like Athena and Tracer"). New
players must finish it before Quick Play and the other modes unlock. All platforms: Unity PC, iOS (Unity), the web game
(browser LITE + Electron desktop). Every line is original writing.

The Unity edition (`zenith-umbra-unity`, C#) and the web edition (`zenith-umbra`, TS) implement this identically. The sim is
shared maths, so coordinates below are the same in both.

## 1. Voices and the bank

- **announcer = Minerva.** Every `announcer` line is re-voiced (Qwen3-TTS clone of Minerva's reference, rendered by
  `~/Projects/zu-youtube/minerva/minerva_game.py` from `game/script.json`). Keys + takes = that script (an entry's take index
  is its order within its key). Subtitle text = the script text.
- **yuzu** gains the guide keys `tut_hello tut_look_ok tut_sprint_ok tut_jump_ok tut_shoot_ok tut_alt_ok tut_a1_ok tut_a2_ok
  tut_ult_ok tut_obj_ok tut_final tut_final_ok tut_bye` (same Chatterbox clone as her bank; `assetgen/audio/voice_lines.py`).
- Bank layout (unchanged): TS `public/sfx/bank.json` `vo.<voice>.<key> = takes`, `subs.<voice>.<key> = [text per take]`,
  files `public/sfx/vo/<voice>/<key>_<i>.ogg`; Unity mirror `Resources/ZUData/sfxbank.json` +
  `Resources/ZUAudio/vo/<voice>/<key>_<i>.ogg`. The audio integration is done once, separately from the code.
- The browser LITE edition strips `dist/sfx` (it synthesises sounds). It must KEEP `sfx/vo/announcer/**`,
  `sfx/vo/yuzu/tut_*` and the bank, and load only those, so Minerva speaks in the browser too.

## 2. Minerva as the announcer: triggers (Soundscape.ts `objective()` / MatchAudio.cs `Objective()`)

Team-relative wording uses the local player's team. A key with several takes picks one at random (the bank already does).
Existing behaviour stays: the 4 s same-key cooldown, one announcer line at a time, ducking, subtitles.

| key | when |
|---|---|
| `hero_select` | the hero select screen opens (offline hero select; online assemble) |
| `match_start` | match start (existing, 0.4 s in) - not in training / the guide |
| `training_welcome` | Training Grounds start (instead of match_start) |
| `point_soon` | control: the clock crosses `point.unlockAt - 10` (only when the unlock is > 12 s after the start) |
| `count_5 .. count_1` | control: each whole second of the last 5 before `point.unlockAt`; push: before `push.unlockAt` |
| `point_open` / `we_capture` / `they_capture` / `point_taken` / `point_lost` | existing |
| `point_contested` | control: both teams have a living hero on the point while it is capturable (edge, 6 s min gap) |
| `overtime` | control overtime (existing) and push overtime (`push.overtime`) |
| `round_won` / `round_lost` | existing (control) + Stadium round results |
| `round_2` / `round_3` | existing, but a round where one team is one win from the match says `match_point_us` / `match_point_them` instead of `round_2` (`round_3` = "Final round" stays) |
| `one_minute` | `timeLimit - t` crosses 60 (only if the match is longer than 90 s) |
| `thirty` | existing |
| `victory` / `defeat` / `draw` | existing; `draw` if the world reports a draw |
| `float_unlock` / `float_moving` / `float_enemy` / `float_contested` | existing |
| `float_checkpoint` | `push.checkpoint` increases |
| `float_lead_us` / `float_lead_them` | the team with the larger `push.best` changes (1 m hysteresis), not in the first 10 s after unlock |
| `armory_open` | Stadium phase -> `armory` for round 2+ |
| `round_start` | Stadium phase -> `fight` |
| `camp_start` / `camp_fight` / `camp_boss` / `camp_victory` / `camp_wipe` | campaign Director state: level start / first `fight` per level / `boss` / `victory` (replaces `victory`) / `wipe` (replaces `defeat`) |
| `spar_start` / `spar_won` / `spar_lost` | Spar phase -> `fight` / `done` (winner us / them) |
| `match_found` / `player_joined` / `player_left` | online: queue -> match found; a human joins / leaves mid-match |
| `potg` | the Play of the Game replay starts (where the edition has it) |

## 3. The Intro Guide

### 3.1 The gate
- Flag: Unity `Application.persistentDataPath/zu_intro.json` `{"done":true,"at":"<iso>"}`; web `localStorage["zu.intro"]`
  = `"done"`.
- **New player** = flag absent AND the career has no matches. A player whose career already holds matches is marked done
  silently (existing players are never locked out).
- While locked, the title menu leads with a primary **INTRO GUIDE · WITH MINERVA** button, and PLAY ONLINE, QUICK PLAY,
  COMPETITIVE, AI QUICK MATCH, STADIUM, CAMPAIGN, TRAINING GROUNDS, WATCH AI VS AI and AI TEST LAB are shown locked (dimmed,
  a lock and the sub-line "Complete the Intro Guide"); clicking one plays `intro_locked` and shows a toast. HERO VIEWER,
  CAREER, SETTINGS and QUIT stay open. Launcher / party auto-start flows are not gated.
- Once done: the locks go, and **REPLAY INTRO GUIDE** stays at the end of the menu.

### 3.2 Minerva's intro screen (first launch)
Shown over the title when the player is locked, once per launch. Left: Minerva's emblem - an original, procedural
hologram (concentric cyan rings, a gold owl-eye glyph, slow rotation) with a row of voice bars that move while she speaks.
Right: `MINERVA` + `TACTICAL INTELLIGENCE · ZENITH`, the spoken line typed out as she says it. Plays `intro_hello`, then
`intro_welcome`. Buttons: **BEGIN INTRO GUIDE** (primary) and **LATER** (to the locked title).

### 3.3 The guide match (v2 - the user, 2026-11-29: "the new user should use Haruto base mode with his guns ... Yuzu will
be the one walking the new user around just like Tracer does ... Minerva is still the main explainer")
Mode `tutorial`, map `training`. The player is **Haruto on foot**: the match spawns Tenkai-Oh and quietly sets the pilot
def (no ejection effects), so the mech stays the actor's base and **Call Tenkai-Oh is the finale**; a recruit who falls
before the finale comes back on foot. **Yuzu is an AI companion** (team zenith, never fires, kept above 60% health): she
runs ahead to each marker / the zone and waits there facing the recruit, double-jumps to show off on the jump step, and
otherwise walks at the recruit's right shoulder looking where they look. No Training robots, no Hero Range / Spar
consoles, no objective HUD, no ult packs. Player start **(-34, -4), yaw pi/2** (facing +x; the sim's forward is
(sin yaw, cos yaw)); Yuzu starts 2.2 m to the player's right ((-34, -6.2)). Steps run in order; each step: Minerva's
instruction line, the HUD card, the completion test, a success chime + the ack line, then 1.2 s to the next step. If a
step runs 25 s unfinished, `tut_hint` (once per step). Lines never overlap (a queue; 0.25 s between lines). When a step
ends its leftovers go: its targets, and the player's projectiles and zones.

| # | step | Minerva | done when | ack | world |
|---|---|---|---|---|---|
| - | start | `tut_start`, then Yuzu `tut_hello` | - | - | Yuzu joins |
| 1 | LOOK AROUND | `tut_look` | aim turned >= 2.0 rad in total (yaw + pitch) | Y `tut_look_ok` | - |
| 2 | MOVE | `tut_move` | within 1.5 m of marker A **(-24, -4)** | M `tut_good` | marker A |
| 3 | SPRINT | `tut_sprint` | at marker B **(-2, -4)** having reached sprint build-up >= 0.9 during the step | Y `tut_sprint_ok` | marker B |
| 4 | JUMP | `tut_jump` | 2 jumps (jump starts, ground or air) | Y `tut_jump_ok` | Yuzu double-jumps |
| 5 | PRIMARY FIRE | `tut_shoot` | the 3 dummies at **(4,-8) (6,-4) (4,0)** destroyed | Y `tut_shoot_ok` | 3 bot_dummy |
| 6 | SECONDARY FIRE | `tut_alt` (Flare Round) | the far dummy at **(30, 12)** destroyed | Y `tut_alt_ok` | 1 bot_dummy |
| 7 | RELOAD | `tut_reload` (magazine set to <= 3) | a reload starts (pressed, or the magazine runs dry) | Y `tut_reload_ok` | - |
| 8 | ABILITY | `tut_a1` (Combat Roll) | the player casts ability 1 | Y `tut_a1_ok` | - |
| 9 | QUICK MELEE | `tut_melee` | a quick melee | M `tut_good` | 1 bot_dummy 2.5 m ahead of the player |
| 10 | THE OBJECTIVE | `tut_obj` | 5 s (in total) inside the zone **(0, 0) r 4** | Y `tut_obj_ok` | zone ring |
| 11 | FINAL EXERCISE | `tut_final`, Y `tut_final` | all 3 hostiles dead: bot_drone (20, 6), bot_drone (12, 10), bot_sentry (16, -8), AI skill 0.3 | Y `tut_final_ok` | 3 bots; on the player's death M `tut_down` |
| 12 | ULTIMATE | `tut_ult` (ult set full at step start) | the player casts the ultimate the step began with (Call Tenkai-Oh: the def becomes the mech) | Y `tut_ult_ok` | Tenkai-Oh drops |
| - | done | `tut_complete`, then Y `tut_bye` | flag set | - | result card |

Re-voiced for v2 - Minerva: `tut_shoot` "Targets ahead. Open fire and take down all three. They will not fight back. Today.",
`tut_alt` "Now your secondary fire. Haruto carries flare rounds. Hit the far target.", new `tut_reload` "Every weapon runs
dry eventually. Reload before you need to, not after.", `tut_a1` "Now an ability. Haruto's is a combat roll. Abilities
recharge, so spend them freely.", `tut_ult` "One more thing. Your ultimate is charged; I took the liberty. Call down
Tenkai-Oh." Yuzu: `tut_shoot_ok` "Three for three! Nice shooting, recruit!", `tut_a1_ok` "Ooh, smooth roll!", new
`tut_reload_ok` "Fresh mag. Love that sound!", `tut_ult_ok` "Whoa! Now that is how you make an entrance!" (`tut_a2`,
`tut_a2_ok` stay in the bank, unused.) The guide's Yuzu lines are subtitled as Yuzu (the companion), not the player's hero.

Dummies: team umbra, no controller, never respawn (removed when they die; any left from a step are removed when the step
ends). The result card: **INTRO GUIDE COMPLETE** + "Quick Play, Competitive, Stadium and the Campaign are unlocked" +
CONTINUE -> the title, where Minerva says `unlocked` once. The pause menu in the guide offers LEAVE INTRO GUIDE (back to
the title, not completed).

**HUD card** (top centre, under the subtitles' area): small `INTRO GUIDE · n/12`, the step title, one instruction line
with the player's actual keys as key chips, and a progress readout where a step counts (`2/3`, the zone's bar). Keys come
from the bindings (the PC) or the pad's labels (iOS touch / controller). Instruction text per step:

1. Move the mouse to look around. (pad: Right stick or swipe to look around.)
2. Walk to the marker with [W][A][S][D]. (pad: Left stick to move.)
3. Hold [L-SHIFT] while moving forward to sprint to the marker. (pad: Push the left stick all the way forward to sprint.)
4. Press [SPACE] to jump - then again in the air. (pad: [X] to jump.)
5. Hold [LMB] to fire your <primary name>. Destroy the training dummies. (pad: [O].) Progress `n/3`.
6. Press [RMB] for <secondary name>, then hit the far target. (pad: [L2].)
7. Your magazine is nearly empty: press [R] to reload. (pad: [square].)
8. Move, and tap [L-SHIFT] for <ability 1 name>. Holding it sprints instead. (pad: [L1].)
9. Press [C] to quick melee the dummy. (pad: [R3].)
10. Stand in the zone until it is yours. Progress bar.
11. Destroy the hostile drones. They shoot back. Progress `n/3`.
12. Your ultimate is charged: press [Q] to <ultimate name>. (pad: [triangle].)

**World markers**: a glowing cyan ring on the floor (r 1.5, the zone r 4) with a soft vertical beam, gold when reached.

## 4. Edition notes
- The recruit's hero is Haruto in both editions (the same pilot kit). Yuzu, the companion, keeps each edition's own kit
  (Unity: the ninja double jump she shows off on step 4), but never fires in the guide.
- iOS: the Unity code with the pad labels; sprint = the stick pushed all the way.
