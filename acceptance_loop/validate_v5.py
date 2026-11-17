"""Read-only validation of WUKONG_EP001_V5 against the V1 parser/adapter/compiler."""
import json, sys, traceback
sys.path.insert(0, "/home/hatch/workspace/agent")

text = open("/home/hatch/workspace/acceptance_loop/wukong_check/WUKONG_EP001_V5.studio.md").read()

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

doc = parse_studio_script_v1(text, strict=False)
errs = getattr(doc, "validation_errors", [])
print("PARSE errors:", len(errs))
for e in errs[:20]:
    print("  ERR:", str(e)[:300])

pkg = adapt_document(doc)
print("PKG keys:", sorted(pkg.keys()))
print("scenes:", len(pkg.get("scenes", [])), "| shot_directives:", len(pkg.get("shot_directives", [])),
      "| shots(synth):", len(pkg.get("shots", [])))
lines = []
for s in pkg.get("scenes", []):
    lines.extend(s.get("lines", []))
narr = [l for l in lines if str(l.get("kind", "")).upper().startswith("NARR")]
dial = [l for l in lines if str(l.get("kind", "")).upper().startswith("DIAL")]
print("lines:", len(lines), "narration:", len(narr), "dialogue:", len(dial))
print("line kinds seen:", sorted({str(l.get("kind")) for l in lines}))
print("speakers:", sorted({l.get("speaker") for l in lines}))
print("characters:", len(pkg.get("characters", [])), "| locations:", len(pkg.get("locations", [])),
      "| props:", len(pkg.get("v1_props", pkg.get("props", []))))
print("meta/project:", json.dumps(pkg.get("project", pkg.get("meta", {})) , ensure_ascii=False)[:500])

# LOC_015 forbidden forwarding (declared locations live in v1_locations;
# pkg["locations"] is the per-scene location-name list of strings)
for loc in pkg.get("v1_locations", []):
    if not isinstance(loc, dict):
        continue
    lid = loc.get("id") or loc.get("location_id") or loc.get("key")
    if lid == "LOC_015":
        print("LOC_015:", json.dumps(loc, ensure_ascii=False)[:600])

# sample shot directive SC02_SH01 + SC06_SH02 + SC05_SH02
for d in pkg.get("shot_directives", []):
    sid = d.get("shot_id") or d.get("id")
    if sid in ("SC02_SH01", "SC06_SH02", "SC05_SH02", "SC18_SH03"):
        print("DIRECTIVE", sid, ":", json.dumps(d, ensure_ascii=False)[:700])

# costume resolution
try:
    from ai_clip_studio.costume_system import resolve_package_costumes
    res = resolve_package_costumes(pkg)
    print("COSTUMES gaps:", res.get("gaps"), "| chars:", len(res.get("by_name", {})),
          "| transitions:", len(res.get("transitions", [])))
    print("CHAR_001 states:", json.dumps(res.get("by_name", {}).get("CHAR_001", res.get("by_name", {}).get("Tôn Ngộ Không", {})), ensure_ascii=False)[:400])
except Exception:
    print("COSTUME check failed:"); traceback.print_exc(limit=2)

# action compile
try:
    from ai_clip_studio.action_compiler import compile_actions
    out = compile_actions(pkg)
    evs = out if isinstance(out, list) else out.get("events", out.get("actions", []))
    print("ACTIONS events:", len(evs))
    from collections import Counter
    print("status counts:", Counter(str(e.get("status", e.get("kind", "?"))) for e in evs if isinstance(e, dict)))
    uns = [e for e in evs if isinstance(e, dict) and str(e.get("status", "")).upper() in ("GAP", "ROUTED", "UNCLEAR", "UNSUPPORTED")]
    print("unsupported:", len(uns))
    for e in uns[:25]:
        print("  UNS:", e.get("shot_id") or e.get("shot"), "|", str(e.get("text", e.get("sentence", "")))[:110], "|", e.get("status"))
    covered = {e.get("shot_id") or e.get("shot") for e in evs if isinstance(e, dict)}
    print("shots with events:", len(covered))
except Exception:
    print("ACTION compile failed:"); traceback.print_exc(limit=3)

# SFX cue resolution
try:
    from ai_clip_studio import audio_events
    fn = getattr(audio_events, "resolve_v1_cues", None)
    print("resolve_v1_cues present:", bool(fn))
    if fn:
        try:
            rep = fn(pkg)
            print("cue report type:", type(rep).__name__)
            print(json.dumps(rep, ensure_ascii=False)[:800] if not isinstance(rep, str) else rep[:800])
        except TypeError:
            print("resolve_v1_cues signature differs; introspecting SYNTHESIS_MAP only")
    sm = getattr(audio_events, "SYNTHESIS_MAP", {})
    print("SYNTHESIS_MAP kinds:", len(sm))
except Exception:
    print("SFX check failed:"); traceback.print_exc(limit=2)
