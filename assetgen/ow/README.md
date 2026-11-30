# Overwatch-style upgrade pipeline (2026-11-30)

Every playable hero's texture repainted in stylised PBR, every held weapon rebuilt in Blender, and the hero-select
portraits rendered from the upgraded models. Work folder: `~/Projects/zu-haruto-upgrade` (bakes, textures, previews).

Heroes (per hero, per tier: `hd` = assetgen/out/models_hd, `web` = public/models + models_hq, same UVs):
1. `bake_hero.py` (Blender): up / height / curvature / AO baked into the model's own UVs.
2. `compose_hero.py <id> <glb> <bakes> <out>`: the repaint - k-means paint zones, edge-preserving clean-up, masked
   flats, painted top light + occlusion + worn edges, roughness / metal per zone, glow mask (HERO table: per-hero glow
   colours, which gold is metal, face protection).
3. `apply_tex.py`: swaps the textures into a GLB in place (WebP, Draco untouched), adds the emissive map (the
   self-light hint + glow) and renames the material `*_ow` - CharacterView keeps a `_ow` material's roughness / metal map.
4. `install_web.py` / `install_unity_heroes.py`: all tiers of both games (Unity: LOD0 <- hd, LOD1 <- web, URP mask,
   `<id>_<lod>_ow_emissive.jpg` wired as the emission map).

Weapons: `weapons/BRIEF.md` (the frames every weapon is modelled in) + one Blender script per weapon (three kits:
`wkit.py` guns, `kit_blendB.py` blades, `wc_kit.py` heavy weapons / bows / arrows / talisman; `blaster.py` Haruto).
`integrate_weapons.py` installs them: web GLBs (WebP; manifest `frame: "authored"` = mounted as modelled, no PCA fit),
Unity FBX + `<id>_frame.json` (AuthoredProps) -> zu_import_props, zu_import_held, zu_bake_barrels.

Portraits: `render_portrait.py` (Blender: arms relaxed, head and shoulders, three-quarter view, warm key + cool rims)
then `compose_portrait.py` (the hero-colour backdrop) -> public/img (256), assetgen/out/hq/img (512), Unity ZUImg (512,
registered with tools/herophotos as `fallback` = a render of the game model).
