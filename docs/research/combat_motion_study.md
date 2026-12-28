# Run, dodge and melee: how shooters animate them, and what we built (2026-12-28)

Code: `src/render/CombatMotion.ts` (web) and `Assets/ZU/Game/Anim/CombatMotion.cs` (Unity); the same numbers in both.
Bench: `node tests/e2e/motion_strip.mjs` (web), `ZU.EditorTools.MotionStrip.Batch` (Unity). Both step the real hero at a
fixed 60 Hz, render strips and measure foot slide. Neither opens a window.

## What the sources say
- **Stride and orientation warping** ([Epic, Pose Warping](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-warping-in-unreal-engine)):
  the stride is scaled by body speed / clip speed, clamped; the lower body turns toward the travel and the spine unwinds it.
  Too much play rate or too much stride both look wrong, so the two share the difference.
- **Pose first** ([80.lv, David Gibson on Mei](https://80.lv/articles/david-gibson-animating-mei-in-overwatch)): push the pose off balance,
  keep the exaggeration simple, let secondary motion follow.
- **Quick melee** ([Blizzard, Animation Station](https://news.blizzard.com/en-us/article/24239492/weekly-recall-animation-station)):
  a fixed time and range, a readable silhouette, moves that flow into one another.
- **Clips**: Quaternius Universal Animation Library [1](https://quaternius.com/packs/universalanimationlibrary.html) and
  [2](https://quaternius.com/packs/universalanimationlibrary2.html), CC0.
- Our own frame study of Overwatch: ~0.77 s run cycle, ~15 degree lean, level head, feet near the centre line.

## What we do
| | before | now |
|---|---|---|
| Run | clip sped up, feet slid | need^0.35 goes to the stride, the rest to cadence; planted feet locked |
| Diagonals | 50/50 mix of run and strafe | the run turned toward the travel, spine unwound to the aim |
| Sprint | the run, faster | its own loop, blended in from 1.08x to 1.38x the hero's speed |
| Turns, starts, stops | roll into turns | banking, lean into acceleration, brace out of it |
| Dodge | a random dash clip | thrown along its real direction, lead foot reaching, then a 0.34 s brace |
| Quick melee | one left jab | hips, chest, fist in turn; contact on the 4th frame, 50 ms hold; straight, hook, backfist |
| Sword combo | clip squeezed to the attack rate | contact pinned to 60-100 ms after the press, a hold, decelerating recovery |
| First person | none | camera tips ~3 degrees into a dodge, hands trail it; hands ride lower in a sprint |

The simulation (damage, range, timing, speed) is unchanged.

## Licences
The website serves only `lite_*.glb`, cut by `scripts/build-lite-anim.mjs` from CC0 packs and our own Tripo clips. Mixamo and Kevin
Iglesias clips stay in the desktop builds.
