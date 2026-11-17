"""R22 probe: standard gates for both R22 jobs + R21 controls.

- ffprobe: resolution, fps, duration, audio stream presence.
- subtitles.json: cue counts, max chars/line, line counts.
- Timeline identity R21 vs R22 (shot ids/durations).
- Audio: voices manifest cache hits, mix.wav presence/size,
  per-stem byte-identity R21->R22.
- QA report status lines.
"""
import json
import subprocess
from pathlib import Path
import hashlib

BASE = Path("/home/hatch/workspace/agent/jobs")
PAIRS = [("req_92bfac980854", "req_51209f418a59"),
         ("req_7fb12d9d28be", "req_d9fba13153f5")]
OUT = Path(__file__).resolve().parent / "gates_r22.json"


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def probe_mp4(job):
    p = BASE / job / "draft.mp4"
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate,duration,"
         "sample_rate,channels", "-show_entries",
         "format=duration", "-of", "json", str(p)],
        capture_output=True, text=True).stdout
    return json.loads(out)


def main():
    res = {}
    for old, new in PAIRS:
        r = {}
        r["mp4"] = probe_mp4(new)
        # timeline identity
        t_old = json.load(open(BASE / old / "timeline.json"))
        t_new = json.load(open(BASE / new / "timeline.json"))
        r["timeline_shots"] = (len(t_old["shots"]), len(t_new["shots"]))
        same = [(s.get("directive_shot_id"), s.get("duration"),
                 s.get("shot_type")) for s in t_old["shots"]] == \
               [(s.get("directive_shot_id"), s.get("duration"),
                 s.get("shot_type")) for s in t_new["shots"]]
        r["timeline_identical"] = same
        # subtitles: list of {line_index, phrases[], windows[]}
        for tag, job in (("old", old), ("new", new)):
            sj = json.load(open(BASE / job / "subtitles.json"))
            cues = sj if isinstance(sj, list) else sj.get("cues", [])
            phrases = [p for c in cues for p in c.get("phrases", [])]
            mx = max((len(p) for p in phrases), default=0)
            r[f"subs_{tag}"] = {"n_cues": len(cues),
                                "n_phrases": len(phrases),
                                "max_chars_phrase": mx,
                                "md5": md5(BASE / job / "subtitles.json")}
        # audio
        ad_old, ad_new = BASE / old / "audio", BASE / new / "audio"
        files_old = sorted(p.name for p in ad_old.iterdir()
                           if p.is_file()) if ad_old.exists() else []
        files_new = sorted(p.name for p in ad_new.iterdir()
                           if p.is_file()) if ad_new.exists() else []
        r["audio_files"] = {"old": files_old, "new": files_new}
        ident = []
        for fn in files_new:
            if fn in files_old:
                ident.append((fn, md5(ad_old / fn) == md5(ad_new / fn)))
        r["audio_byte_identical"] = ident
        # voices manifest / cache
        for tag, job in (("old", old), ("new", new)):
            for cand in ("voices_manifest.json", "audio/voices_manifest.json"):
                p = BASE / job / cand
                if p.exists():
                    vm = json.load(open(p))
                    r[f"voices_{tag}"] = vm if not isinstance(vm, dict) else {
                        k: vm[k] for k in vm if k in (
                            "hits", "misses", "cache", "cached", "lines")}
                    break
        # QA report
        qa = (BASE / new / "QA_REPORT.md").read_text(errors="replace")
        r["qa_head"] = qa.split("\n")[:12]
        res[new] = r
        print(new, "mp4 streams:", [(s.get("codec_type"), s.get("width"),
              s.get("height"), s.get("r_frame_rate")) for s in
              r["mp4"]["streams"]], "dur:", r["mp4"]["format"]["duration"])
        print("  timeline identical:", same, "subs:", r["subs_new"],
              "audio files:", len(files_new),
              "identical:", sum(1 for _, b in ident if b), "/", len(ident))
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
