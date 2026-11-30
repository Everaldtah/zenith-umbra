"""Install the Overwatch-style hero repaint into the web game worktree (apply_tex.py on pristine copies, so it can rerun):
public/models/<id>.glb (the web match model) and assetgen/out/models_hq/<id>.glb (the desktop's) <- the game-rig repaint,
assetgen/out/models_hd/<id>.glb (desktop close-ups) and models_fp/<id>.glb (first-person arms: the same atlas) <- the HD one.

    python install_web.py <web worktree> [hero ...]
"""
import os, shutil, subprocess, sys

WEB = os.path.abspath(sys.argv[1])
MAIN = os.path.expanduser("~/Projects/zenith-umbra")
UP = os.path.expanduser("~/Projects/zu-haruto-upgrade")
ORIG = f"{UP}/orig"
HEROES = sys.argv[2:] or "tenkai mirei kaien raijin yuzu gorgoth nocturne hex kagemaru enra gantetsu hibiki tomoe hayate seiran haruto".split()
SELF = {"mirei": 0.04}                                               # (CharacterView BRIGHT_SUITS)


def pristine(kind, src):
    """the untouched source GLB, copied aside the first time"""
    dst = f"{ORIG}/{kind}/{os.path.basename(src)}"
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
    return dst


def apply(src, tier, hid, dst, q):
    tex = f"{UP}/work/heroes/{hid}/{tier}/tex"
    if not os.path.exists(f"{tex}/basecolor.png"): print("MISSING", hid, tier); return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = subprocess.run([sys.executable, f"{UP}/blender/apply_tex.py", src, tex, dst, str(SELF.get(hid, 0.16)), str(q)], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-300:])


for hid in HEROES:
    apply(pristine("web", f"{WEB}/public/models/{hid}.glb"), "web", hid, f"{WEB}/public/models/{hid}.glb", 84)
    for kind, tier in (("models_hq", "web"), ("models_hd", "hd"), ("models_fp", "hd")):
        src = f"{MAIN}/assetgen/out/{kind}/{hid}.glb"
        if os.path.exists(src): apply(pristine(kind, src), tier, hid, f"{WEB}/assetgen/out/{kind}/{hid}.glb", 88)
