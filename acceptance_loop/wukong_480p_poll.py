"""Poll the Wukong 480p review-draft job until a terminal state,
then downscale the 1080p draft to 854x480, upload ONLY the 480p
file to the Drive TEST folder, and trash the auto-uploaded 1080p
Drive file (the local draft.mp4 stays in the job dir as the
record). Prints a summary JSON last. Terminal states: the
CREATIVE_REVIEW_REQUIRED / QA_FAILED / FAILED set."""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8788"
TEST_FOLDER = "1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu"
TERMINAL = {"CREATIVE_REVIEW_REQUIRED", "QA_FAILED", "FAILED"}
JOB_ID = Path("/home/hatch/workspace/acceptance_loop/"
              "wukong_480p_job_id.txt").read_text().strip()
JOB_DIR = Path("/home/hatch/workspace/agent/jobs") / JOB_ID


def get_job():
    req = urllib.request.Request(f"{BASE}/api/production/jobs/{JOB_ID}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ffprobe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=120)
    return json.loads(out.stdout)


def main():
    deadline = time.time() + 3 * 3600
    last = ""
    while time.time() < deadline:
        try:
            job = get_job()
        except Exception as exc:  # server gone (VM restart?)
            print(f"poll error: {exc}", flush=True)
            time.sleep(60)
            continue
        status = job.get("status", "")
        stages = job.get("stages", [])
        cur = stages[-1].get("name", "") if stages else ""
        if (status, cur) != last:
            print(f"{status} stage={cur}", flush=True)
            last = (status, cur)
        if status in TERMINAL:
            break
        time.sleep(60)
    else:
        print("TIMEOUT after 3h", flush=True)
        sys.exit(3)

    job = get_job()
    status = job.get("status")
    print("terminal:", status, flush=True)
    summary = {"job_id": JOB_ID, "status": status,
               "errors": job.get("errors", [])}
    if status != "CREATIVE_REVIEW_REQUIRED":
        print(json.dumps(summary, ensure_ascii=False), flush=True)
        return
    draft = JOB_DIR / "draft.mp4"
    probe = ffprobe(draft)
    vs = [s for s in probe["streams"] if s["codec_type"] == "video"][0]
    summary["draft_1080p"] = {
        "path": str(draft), "width": vs["width"],
        "height": vs["height"], "duration_s": float(probe["format"]["duration"]),
        "size_bytes": int(probe["format"]["size"])}
    print("draft1080:", json.dumps(summary["draft_1080p"]), flush=True)

    out480 = JOB_DIR / "draft_480p.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(draft),
         "-vf", "scale=854:480:flags=lanczos",
         "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
         "-c:a", "copy", str(out480)],
        check=True, timeout=3600)
    probe480 = ffprobe(out480)
    vs480 = [s for s in probe480["streams"] if s["codec_type"] == "video"][0]
    summary["draft_480p"] = {
        "path": str(out480), "width": vs480["width"],
        "height": vs480["height"],
        "duration_s": float(probe480["format"]["duration"]),
        "size_bytes": int(probe480["format"]["size"])}
    print("draft480:", json.dumps(summary["draft_480p"]), flush=True)

    up = subprocess.run(
        ["/opt/hatch/bin/hatch_gws_cli", "drive", "+upload",
         str(out480), "--parent", TEST_FOLDER],
        capture_output=True, text=True, timeout=900)
    print("upload stdout:", up.stdout[:500], flush=True)
    print("upload stderr:", up.stderr[:300], flush=True)
    summary["upload_rc"] = up.returncode
    # Verify by listing the TEST folder for the file name.
    lst = subprocess.run(
        ["/opt/hatch/bin/hatch_gws_cli", "drive", "files", "list",
         "--params", json.dumps({
             "q": f"'{TEST_FOLDER}' in parents and "
                  "name = 'draft_480p.mp4' and trashed = false",
             "fields": "files(id,name,size)", "pageSize": 5})],
        capture_output=True, text=True, timeout=120)
    print("list:", lst.stdout[:400], flush=True)
    summary["drive_list"] = lst.stdout[:400]

    # Reference pop-ups actually rendered?
    rp = JOB_DIR / "reference_popups.json"
    if rp.exists():
        recs = json.loads(rp.read_text(encoding="utf-8"))
        summary["reference_popups"] = [
            {"query": r.get("query"), "window": r.get("window"),
             "line_index": r.get("line_index")} for r in recs]
    print("popups:", json.dumps(summary.get("reference_popups"),
                                ensure_ascii=False), flush=True)

    # Trash the auto-uploaded 1080p Drive file: Mai reviews 480p only.
    drive = job.get("drive", {}) or {}
    fid = (drive.get("file_id") or
           (drive.get("artifacts", {}) or {}).get("draft", {}).get("file_id"))
    summary["drive_1080p_file_id"] = fid
    if fid:
        tr = subprocess.run(
            ["/opt/hatch/bin/hatch_gws_cli", "drive", "files", "update",
             "--params", json.dumps({"fileId": fid}),
             "--json", json.dumps({"trashed": True})],
            capture_output=True, text=True, timeout=120)
        print("trash1080 rc=", tr.returncode, tr.stdout[:200], flush=True)
        summary["trash1080_rc"] = tr.returncode
    print("SUMMARY " + json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
