"""Record the HUMAN review gate for a V23 iteration (interactive console + Schnorr public-key signature).

An agent must never create an approved human_review.json. This helper:
  1. Verifies an actual OS console device (Windows CONIN$ GetConsoleMode / POSIX /dev/tty);
  2. Reads answers and the human's private passphrase directly from the console;
  3. Derives the 2048-bit Schnorr private key in memory only (NEVER stored on disk),
     stores ONLY the public key y in ~/.vebay_human_reviewer_pubkey.json, and writes
     signature_schnorr into human_review.json. Even a process running as the same OS
     user cannot mint a signature without the human's passphrase.

Usage (by a person, at a real terminal):
    python tools/record_human_review.py --run-dir reports/qa_runs/<run_id>/iter_02
Placeholder (agents may only do this):
    python tools/record_human_review.py --run-dir <iter> --pending
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as _dt
import getpass
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402


def pending_record(run_id: str, iteration: int) -> dict:
    return {
        "schema_version": C.SCHEMA_VERSION, "gate": "human_review", "run_id": run_id, "iteration": iteration,
        "status": "pending", "reviewer": "", "reviewer_kind": "placeholder", "video_sha256": None,
        "visual_reviewed": False, "audio_listened": False, "playback_device": "none",
        "checklist": {k: "not_checked" for k in C.HUMAN_CHECKLIST}, "notes": [], "reviewed_at": None,
        "signature_schnorr": None,
    }


def _open_real_console():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return None
    if os.name == "nt":
        try:
            con = open("CONIN$", "r", encoding="utf-8")
            import msvcrt

            handle = msvcrt.get_osfhandle(con.fileno())
            mode = ctypes.c_uint32()
            if not ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(handle), ctypes.byref(mode)):
                con.close()
                return None
            return con
        except OSError:
            return None
    try:
        return open("/dev/tty", "r", encoding="utf-8")
    except OSError:
        return None


def _prompt(con, label: str) -> str:
    sys.stdout.write(label)
    sys.stdout.flush()
    line = con.readline()
    if not line:
        raise EOFError("console closed")
    return line.strip()


def ask(con, prompt: str, choices: tuple[str, ...]) -> str:
    while True:
        value = _prompt(con, f"{prompt} [{'/'.join(choices)}]: ").lower()
        if value in choices:
            return value


def _sign_with_console_passphrase(payload: str, allow_test_override: bool) -> str:
    pub_file = C.human_pubkey_path(allow_test_override=allow_test_override)
    if pub_file.exists():
        pub_doc = C.load_json(pub_file)
        salt_hex = pub_doc["salt_hex"]
        expected_y = pub_doc["public_y_hex"]
        passphrase = getpass.getpass("Enter your human reviewer signing passphrase: ")
        priv_x, pub_y = C.derive_schnorr_keypair(passphrase, salt_hex)
        if pub_y.lower() != expected_y.lower():
            raise PermissionError("passphrase does not match registered ~/.vebay_human_reviewer_pubkey.json")
        return C.schnorr_sign(priv_x, pub_y, payload)
    passphrase = getpass.getpass("Initialize human reviewer signing passphrase (>=8 chars, never stored on disk): ")
    confirm = getpass.getpass("Confirm signing passphrase: ")
    if passphrase != confirm:
        raise PermissionError("passphrase confirmation mismatch")
    salt_hex = secrets.token_hex(16)
    priv_x, pub_y = C.derive_schnorr_keypair(passphrase, salt_hex)
    C.write_json(pub_file, {"algorithm": "schnorr-modp2048-sha256", "salt_hex": salt_hex, "public_y_hex": pub_y})
    return C.schnorr_sign(priv_x, pub_y, payload)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--pending", action="store_true", help="write a pending placeholder (no approval)")
    args = p.parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    manifest = C.load_json(run_dir / "artifact_pack" / "manifest.json")
    out = run_dir / "human_review.json"
    if args.pending:
        if out.exists() and C.load_json(out).get("status") != "pending":
            print("human_review.json already holds a human decision; not overwriting", file=sys.stderr)
            return 1
        C.write_json(out, pending_record(manifest["run_id"], manifest["iteration"]))
        print(f"pending placeholder written: {out}")
        return 0
    con = _open_real_console()
    if con is None:
        print("refused: human review must be recorded interactively at a real OS console", file=sys.stderr)
        return 1
    try:
        sha = manifest["video"]["sha256"]
        print(f"Video: {manifest['video']['path']}")
        print("Watch the WHOLE video on a phone-sized screen and listen with headphones or speakers first.")
        typed = _prompt(con, "Type the first 12 characters of the video SHA-256 (`certutil -hashfile <mp4> SHA256`): ")
        if typed.lower() != sha[:12]:
            print("SHA prefix mismatch; aborting", file=sys.stderr)
            return 1
        reviewer = _prompt(con, "Your full name: ")
        device = ask(con, "Playback device", ("headphones", "speakers", "phone_speaker"))
        checklist = {k: ask(con, f"{k.replace('_', ' ')}?", ("pass", "fail")) for k in C.HUMAN_CHECKLIST}
        notes = []
        while True:
            note = _prompt(con, "Note (empty line to finish): ")
            if not note:
                break
            notes.append(note)
    finally:
        con.close()
    status = "approved" if all(v == "pass" for v in checklist.values()) and notes else "rejected"
    record = {
        "schema_version": C.SCHEMA_VERSION, "gate": "human_review", "run_id": manifest["run_id"],
        "iteration": manifest["iteration"], "status": status, "reviewer": reviewer, "reviewer_kind": "human",
        "video_sha256": sha, "visual_reviewed": True, "audio_listened": True, "playback_device": device,
        "checklist": checklist, "notes": notes, "reviewed_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "signature_schnorr": None,
    }
    record["signature_schnorr"] = _sign_with_console_passphrase(
        C.human_attestation_payload(record), allow_test_override=bool(manifest.get("test_mode")))
    C.write_json(out, record)
    print(f"human review recorded: {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
