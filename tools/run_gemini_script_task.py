"""Send a Studio final prompt to Gemini and keep the exact request body with the episode."""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.script_preflight import build_chatgpt_prompt_pack, sanitize_authored_script, validate_script_preflight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=lambda s: s if re.fullmatch(r"EP_[A-Z0-9_]+", s) else parser.error("Invalid episode ID"))
    parser.add_argument("topic")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--focus", default="")
    args = parser.parse_args()
    pack = build_chatgpt_prompt_pack(root=ROOT, project_id=args.episode, topic=args.topic,
        focus_notes=args.focus, duration_sec=args.seconds, style="vebay_signature")
    key = os.environ["GEMINI_API_KEY"]
    folder = ROOT / "episodes" / args.episode
    folder.mkdir(exist_ok=False)
    reports = folder / "reports"
    reports.mkdir()
    data = json.dumps({
        "systemInstruction": {"parts": [{"text": pack["system_prompt"]}]},
        "contents": [{"role": "user", "parts": [{"text": pack["user_prompt"]}]}],
    }, ensure_ascii=False).encode("utf-8")
    (reports / "gemini_request.json").write_bytes(data)
    model = "gemini-3.5-flash-lite"
    request = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=data, headers={"Content-Type":"application/json", "x-goog-api-key":key})
    try:
        with urllib.request.urlopen(request, timeout=150) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        error = json.load(exc).get("error", {})
        status = {"http": exc.code, "status": error.get("status"), "details": error.get("details", [])}
        (reports / "gemini_error.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        raise SystemExit(f"Gemini HTTP {exc.code}: {error.get('status')}") from None
    (reports / "gemini_response.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    candidate = result["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        raise RuntimeError("Incomplete Gemini response")
    answer = "\n".join(p["text"] for p in candidate["content"]["parts"] if "text" in p and not p.get("thought")).strip()
    script = re.sub(r"^\x60{3}(?:markdown|md)?\s*|\s*\x60{3}$", "", answer).strip()
    script, fixes = sanitize_authored_script(script, args.episode, root=ROOT)
    (reports / "normalization.json").write_text(json.dumps(fixes, ensure_ascii=False), encoding="utf-8")
    (folder / "script.md").write_text(script + "\n", encoding="utf-8")
    (folder / "episode_config.json").write_text(json.dumps({
        "preset":"vebay_signature", "rules_version":"6.4", "render_pipeline":"CINEMATIC_EARTH_MAP_ONLY",
        "character_render_mode":"DISABLED","audio":{"auto_original_bgm":True}
    }), encoding="utf-8")
    report = validate_script_preflight(folder, script, root=ROOT)
    (reports / "script_preflight.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"model":result.get("modelVersion"), "responseId":result.get("responseId"),
        "request_sha256":hashlib.sha256(data).hexdigest(), "valid":report["valid"]}))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    sys.exit(main())
