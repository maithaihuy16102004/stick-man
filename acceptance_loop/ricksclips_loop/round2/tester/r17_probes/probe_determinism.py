"""R17 probe: R12-D2 determinism. Synthesise the same SFX specs
twice via _synth_segment and compare sha256; distinct specs
must stay distinct. Read-only use of product code (no edits).
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.audio_events import SYNTHESIS_MAP  # noqa: E402
from ai_clip_studio.product_flow import _synth_segment  # noqa: E402

OUT = Path(__file__).resolve().parent


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    res = {"specs": {}, "seeded_inputs": {}}
    # Code evidence: every anoisesrc input carries an explicit seed.
    for kind, spec in SYNTHESIS_MAP.items():
        for lavfi in spec["inputs"]:
            if "anoisesrc" in lavfi:
                res["seeded_inputs"][kind] = ("seed=" in lavfi)
    n_noise = len(res["seeded_inputs"])
    n_seeded = sum(res["seeded_inputs"].values())
    print(f"noise specs: {n_noise}, seeded: {n_seeded}")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        hashes = {}
        for kind in ("stone_crack", "street_bed", "room_tone",
                     "wind_bed", "soft_rustle"):
            a = _synth_segment(SYNTHESIS_MAP[kind], 1.5, tmp / f"{kind}_a.wav")
            b = _synth_segment(SYNTHESIS_MAP[kind], 1.5, tmp / f"{kind}_b.wav")
            ha, hb = sha(a), sha(b)
            hashes[kind] = ha
            res["specs"][kind] = {"identical": ha == hb,
                                  "sha256": ha[:16]}
            print(f"{kind}: identical={ha == hb} sha={ha[:16]}")
        res["distinct_specs_differ"] = (
            hashes["stone_crack"] != hashes["soft_rustle"])
        print("distinct differ:", res["distinct_specs_differ"])
    res["all_noise_seeded"] = (n_noise == n_seeded)
    (OUT / "determinism.json").write_text(json.dumps(res, indent=1))
    print("wrote determinism.json")


if __name__ == "__main__":
    main()
