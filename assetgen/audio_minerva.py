#!/usr/bin/env python3
"""Minerva (the announcer) + Yuzu's Intro Guide lines -> bank-ready .ogg files and a bank patch, WITHOUT rebuilding the
whole voice bank (audio_finish.py --only voice re-encodes every voice).

    python assetgen/audio_minerva.py <out_dir> [--minerva ~/Projects/zu-youtube/minerva/game]

- Minerva: game/lines/<key>__<take>.wav (already -18 LUFS, true-peak limited, 48 kHz, from minerva_game.py) -> the same
  voice chain as the bank (90 Hz high-pass, gentle compression, the voice level) but kept whole (no 6 s cut) and at 48 kHz.
- Yuzu: work/audio/voice/yuzu/tut_*_<i>_<take>_<score>.wav (modal_voice.py --only yuzu --keys tut_...) -> the best take
  per line exactly as audio_finish.finish_voice picks and processes it.
Writes <out_dir>/vo/<voice>/<key>_<i>.ogg and <out_dir>/bank_patch.json = {"vo": {voice: {key: takes}}, "subs": {voice:
{key: [text...]}}, "replace": ["announcer"]} - the announcer voice is replaced whole; yuzu's keys are added.
"""
import argparse, glob, json, os, re, sys
import soundfile as sf
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audio_finish as F                       # noqa: E402  (its chain: load / trim / declick / compress / level / encode)
from audio_lpc import find_clicks              # noqa: E402
sys.path.insert(0, os.path.join(HERE, "audio"))
from voice_lines import LINES                  # noqa: E402


def chain(a, sr, cut=None):
    if cut: a = F.trim(a, sr, cut)
    a, _ = F.declick(a, sr)
    a = sosfilt(butter(2, 90, "highpass", fs=sr, output="sos"), a)
    a = F.compress(a, sr)
    a = F.fades(a, sr, 0.004, 0.03)
    return F.level(a, sr, F.CAT["voice"])


def minerva(src, out, patch):
    table = json.load(open(os.path.join(src, "lines.json"), encoding="utf-8"))
    vo, subs = patch["vo"].setdefault("announcer", {}), patch["subs"].setdefault("announcer", {})
    for e in table:
        key, take = e["id"].rsplit("__", 1); take = int(take)
        sr = 48000
        a = F.load(os.path.join(src, e["file"]), sr)
        o = os.path.join(out, "vo", "announcer", f"{key}_{take}.ogg")
        os.makedirs(os.path.dirname(o), exist_ok=True)
        m = F.encode_checked(chain(a, sr), sr, o, q=5)
        vo[key] = max(vo.get(key, 0), take + 1)
        lst = subs.setdefault(key, [])
        while len(lst) <= take: lst.append("")
        lst[take] = e["text"]
        print(f"  announcer {key}_{take}  {m}")


def yuzu(work, out, patch):
    d = os.path.join(work, "voice", "yuzu")
    best = {}
    for p in glob.glob(os.path.join(d, "tut_*.wav")):
        m = re.match(r"(.+)_(\d+)_(\d+)_([\d.]+)\.wav$", os.path.basename(p))
        if not m: continue
        key, i, sc = m.group(1), int(m.group(2)), float(m.group(4))
        text = LINES["yuzu"][key][i][0]
        if sf.info(p).duration > F.max_len(key, text): continue
        x, r = sf.read(p); x = x if x.ndim == 1 else x.mean(1)
        sc -= 0.06 * len(find_clicks(x, r))
        best.setdefault((key, i), []).append((sc, p))
    vo, subs = patch["vo"].setdefault("yuzu", {}), patch["subs"].setdefault("yuzu", {})
    for (key, i), takes in sorted(best.items()):
        takes.sort(reverse=True)
        sc, p = takes[0]
        text = LINES["yuzu"][key][i][0]
        if sc < 0.42: print("  low-confidence line kept out:", key, i, round(sc, 3)); continue
        sr = 24000
        o = os.path.join(out, "vo", "yuzu", f"{key}_{i}.ogg")
        os.makedirs(os.path.dirname(o), exist_ok=True)
        pick = None
        for tsc, tp in takes[:3]:
            if tsc < sc - 0.25: break
            mm = F.encode_checked(chain(F.load(tp, sr), sr, cut=6.0), sr, o, q=5)
            if pick is None or mm["clicks"] < pick[0]["clicks"]: pick = (mm, tp)
            if mm["clicks"] <= 2 and mm["tp"] <= -1.0: pick = None; break
        if pick is not None: F.encode_checked(chain(F.load(pick[1], sr), sr, cut=6.0), sr, o, q=5)
        vo[key] = max(vo.get(key, 0), i + 1)
        lst = subs.setdefault(key, [])
        while len(lst) <= i: lst.append("")
        lst[i] = text
        print(f"  yuzu {key}_{i} score {sc:.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--minerva", default=os.path.expanduser("~/Projects/zu-youtube/minerva/game"))
    a = ap.parse_args()
    patch = {"vo": {}, "subs": {}, "replace": ["announcer"]}
    minerva(a.minerva, a.out, patch)
    yuzu(F.WORK, a.out, patch)
    json.dump(patch, open(os.path.join(a.out, "bank_patch.json"), "w", encoding="utf-8"), indent=1)
    print("patch ->", os.path.join(a.out, "bank_patch.json"))
