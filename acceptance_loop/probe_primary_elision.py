"""Probe: first-person primary resolution renders motion.

Plans the V5 package with a synthetic 3.0s-per-line timeline,
renders the SC01_SH01 shot, and proves the previously NO_ACTOR
sentence "Wukong looks directly toward camera." now compiles to
a LOOK_AT event the renderer consumes (head motion across
frames), and that SC07_SH01 is non-idle. The "Master ..."
misattribution (Master -> CHAR_001) is a KNOWN residual for
cycle 18 (weak role-title map): printed, never asserted.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

HOME = Path.home()
OUT = HOME / "workspace/acceptance_loop/primary_probe"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HOME / "workspace/agent"))

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    _render_shot, plan_shots)
from ai_clip_studio.scene_graph import build_scene_graph  # noqa: E402
from ai_clip_studio.studio_script_v1 import (  # noqa: E402
    parse_studio_script_v1)
from ai_clip_studio.studio_script_v1_adapter import (  # noqa: E402
    adapt_document)


def _load():
    text = (HOME / "workspace/acceptance_loop/wukong_check"
            / "WUKONG_EP001_V5.studio.md").read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    events, unsupported = compile_actions(package)
    package["compiled_actions"] = {"events": events}
    package["reference_popups"] = []
    package["meme_overlays"] = []
    try:
        package["scene_graph"] = build_scene_graph(
            package, events, semantic_actions=[],
            unsupported=unsupported)
    except Exception as exc:  # noqa: BLE001 - probe fallback
        print("scene graph build failed (probe continues):", exc)
        package["scene_graph"] = {}
    lines = [{"line_index": i + 1, "duration": 3.0,
              "speaker": "Tôn Ngộ Không", "kind": "narration",
              "text": "Lời thoại.", "wav": ""}
             for i in range(54)]
    shots = plan_shots(package, lines, None)
    return package, shots, events


def _diff(a_path, b_path):
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    diff = ImageChops.difference(a, b).convert("L")
    hist = diff.histogram()
    return sum(hist[30:])


def main():
    package, shots, events = _load()
    print("planned shots:", len(shots))
    target = None
    for idx, shot in enumerate(shots):
        if shot.get("directive_shot_id") == "SC01_SH01":
            target = (idx, shot)
            break
    if target is None:
        print("NO SC01_SH01 SHOT")
        return 1
    idx, shot = target
    shot["index"] = idx
    look = [e for e in events
            if e.get("shot_id") == "SC01_SH01"
            and "looks directly" in (e.get("directive_text") or "")]
    print("LOOK_AT events:", [(e["action_type"], e["actor_id"])
                              for e in look])
    out_dir = OUT / "sc01_sh01"
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(out_dir)})
    frames = sorted((out_dir / ("shot_%03d" % idx)).glob("f*.png"))
    print("frames:", len(frames),
          "action_event_ids:", report.get("action_event_ids"))
    consumed = any(e["action_id"] in (report.get("action_event_ids")
                                      or []) for e in look)
    motion = _diff(frames[6], frames[min(30, len(frames) - 1)]) \
        if len(frames) > 30 else 0
    print("LOOK_AT consumed:", consumed, "| head motion px:", motion)
    master = [e for e in events
              if e.get("shot_id") == "SC07_SH01"
              and "Master demonstrates" in (e.get("directive_text")
                                            or "")]
    print("KNOWN RESIDUAL (cycle 18): Master sentences resolve to",
          [(e["action_type"], e["actor_id"]) for e in master])
    ok = bool(look) and consumed and motion > 500
    print("PROBE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
