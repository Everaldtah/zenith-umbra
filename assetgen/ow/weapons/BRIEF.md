# ZENITH//UMBRA weapon upgrade - shared brief for the weapon builders

The user asked for every playable hero's weapon to be rebuilt in Blender in the Overwatch style (stylised PBR: chunky,
readable silhouettes, bevelled edges, clean colour blocks, painted light), replacing the Tripo/TRELLIS image-to-3D props and
procedural primitives the games use today. No AI 3D generators (no Tripo, TRELLIS, TripoSG): model it yourself in Blender
with Python. Designs must be ORIGINAL (no copying any existing game's weapon), true to the hero's art and palette.

## Template - study it first
`~/Projects/zu-haruto-upgrade/blender/blaster.py` builds Haruto's Sunspark Blaster (already done, approved look):
palette dict -> per-part materials, profile prisms / boxes / cylinders / tori, booleans, bevel modifiers, join, auto-smooth
by angle, smart UV, Cycles EMIT bakes of a painted albedo (base x (0.80 + 0.16 * up-facing + 0.08 * height) x AO, plus a
screen-style edge highlight from Bevel-vs-geometry normal), a roughness/metal map (glTF: G = roughness, B = metallic) and an
emission map, then ONE Principled material with those maps, GLB export and an EEVEE/Cycles preview render.
Its render: `~/Projects/zu-haruto-upgrade/after/blaster_preview.png`. Run it the same way:
`blender -b --factory-startup -P <script.py> -- <out.glb> <preview.png>` (Blender 5.1 is on PATH).

Copy its helpers into your own scripts (one script per weapon, or one shared helper module + a script per weapon), in
`~/Projects/zu-haruto-upgrade/blender/weapons/`. Outputs go to `~/Projects/zu-haruto-upgrade/weapons/<prop id>/`:
`<prop id>.glb`, `preview.png` (3/4 view on a dark grey background) and `preview_side.png` (orthographic side view).

## Budgets
- 3k-15k triangles per weapon (a shuriken or a paper talisman far less), ONE material, baked textures 1024 (small items)
  or 2048 (big ones), texture images exported as WebP if the exporter allows (`export_image_format="WEBP"`), else AUTO.
- Emission only on the parts that really glow (energy cells, ember vents, runes). Gold = metal 1; lacquer/paint = metal 0.
- Run Blender under LoadGuard so the shared PC stays responsive:
  `~/.loadguard/lg.exe run --slot <your slot> --mem 6G --cpu 40 -- blender -b --factory-startup -P ...`
  (use the slot name given in your task; it only caps you, it does not queue you behind the others).

## References (read / look at them)
- Hero art: `~/Projects/zenith-umbra/public/img/key_<hero>.webp` (key art, shows the weapon), `portrait_<hero>.webp`.
- The current prop you replace: `~/Projects/zenith-umbra/public/models/<prop id>.glb` (Draco-compressed: import with
  Blender's glTF importer, render it to see the existing design idea - keep the idea, raise the quality).
- The procedural builders (sizes, colours, glow colours, what each part means):
  `~/Projects/zenith-umbra/src/render/Hammer.ts`, `TomoeProps.ts`, `HeldProps.ts`.
- Hero descriptions + weapon names: `~/Projects/zenith-umbra/src/data/heroes.ts`.
- The hero's own model for palette matching: `~/Projects/zenith-umbra/assetgen/out/models_hd/<hero>.glb`
  (or `public/models/<hero>.glb` for tenkai / gorgoth).
- Read-only: never edit anything under ~/Projects/zenith-umbra or the Unity repos. Write only under ~/Projects/zu-haruto-upgrade.

## Frames - IMPORTANT (the games will mount your model exactly as authored, no automatic re-orientation)
All axes below are glTF axes (+Y up, +Z forward; in Blender: glTF +Y = Blender +Z, glTF +Z = Blender -Y, glTF +X = Blender +X).
Units: metres at the hero's real scale (the game rescales by length, so proportions matter more than absolute size).
- **blade** (katana, nodachi, chain-blade, crescent fang): long axis on +Z, pommel / grip end at -Z, tip at +Z. The cutting
  edge faces -Y, the spine +Y (chudan hold: blade forward and up, edge down). Flat of the blade in the YZ plane (thin on X).
  The game centres the bounding box on Z and slides it forward by 0.38 x length, so the fist sits 12 % of the length from the
  pommel end: the handle must cover at least 0 .. 25 % of the length from the pommel.
- **card** (paper talisman): long axis +Z, width on +Y, paper-thin on X.
- **bow**: limbs along +Z / -Z (the long axis), symmetric about the grip at the bbox centre; the string side (belly) faces
  +Y, the back of the bow (the target side) faces -Y; thin on X. No string (the game draws the string).
- **arrow**: shaft along +Z, head at +Z, nock at -Z.
- **gun** (shotgun, chaingun, subwoofer blaster): muzzle forward on +Z, top of the gun +Y, the pistol grip hanging down -Y.
  Chainguns: the front 38 % of the total length (from the muzzle back) must be ONLY the rotating six-barrel cluster with its
  rings (everything there spins about the cluster's own axis); receiver, drum magazine, grip and handle all behind it.
  Name the barrel cluster's objects `spin*` before joining is NOT needed - the game cuts by length - but keep that rule.
- **axe** (great axe): pommel at the origin, haft up +Y, the head at the top with its cutting edge on +X.
- **hammer** (Dawnbreaker rocket hammer): pommel at the origin, haft up +Y, head across the top: the octagonal striking
  face on +X, the rocket nozzle on -X (the game puts the thruster flame at the -X end, 12 % of the height below the top).
- **shuriken**: lying flat (thinnest axis on +Y), centred, unit-free.
- **skate** (mag-skate): worn under the foot - the sole plate on Y = 0 facing up (+Y), toe toward +Z, heel -Z, centred on X.

## Quality bar
Look at the blaster preview: every part bevelled, colour blocks with a painted top light, gold trims, a few emissive
accents, readable at game distance. Check your previews (Read the PNGs) and iterate until they look like a hero-shooter
weapon, not a primitive kit. Mirror-symmetric where the design is. Make sure nothing is floating, inside-out or z-fighting.

## Report back
For each prop: path of the GLB, triangle count, texture size, bbox in glTF axes (min/max x,y,z), the preview paths, and one
line on the design. Mention anything the integrator must know (e.g. the barrel-cluster fraction for a chaingun).
