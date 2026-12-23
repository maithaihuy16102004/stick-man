"""Generate and cache Vietnamese Fenrir narration by shot for V6.4 finals."""
import base64
import hashlib
import io
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

MODEL = "gemini-3.8-flash-tts"


def _atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def synthesize(folder, shots):
    audio = Path(folder) / "audio"
    audio.mkdir(exist_ok=True)
    manifest = audio / "fenrir.json"
    rows = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    for shot in shots:
        sid, voice = shot["id"], shot["voice"].strip()
        if not voice:
            raise ValueError(f"{sid}: missing VOICE")
        path = audio / f"{sid}.wav"
        request_body = {"contents":[{"parts":[{"text":voice}]}],
                        "generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{
                            "voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Fenrir"}}}}}
        data = json.dumps(request_body, ensure_ascii=False).encode()
        fingerprint = hashlib.sha256(MODEL.encode()+data).hexdigest()
        prev = rows.get(sid, {})
        if path.exists() and prev.get("input_sha256") == fingerprint and hashlib.sha256(path.read_bytes()).hexdigest() == prev.get("wav_sha256"):
            continue
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
            data=data, headers={"Content-Type":"application/json","x-goog-api-key":os.environ["GEMINI_API_KEY"]})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=150) as response:
                    result = json.load(response)
                break
            except urllib.error.HTTPError as exc:
                info = json.loads(exc.read()).get("error", {})
                details = info.get("details", [])
                violations = [v.get("quotaId", "") for d in details for v in d.get("violations", [])]
                print(f"Fenrir {sid}: HTTP {exc.code}, {info.get('status')}, {', '.join(violations)}", flush=True)
                if exc.code not in (429, 503) or attempt == 3 or any("perday" in v.lower() for v in violations):
                    raise RuntimeError(f"{sid}: Fenrir HTTP {exc.code}: {info.get('message')}") from None
                delay = next((float(d["retryDelay"].rstrip("s")) for d in details
                              if d.get("retryDelay")), 20 * (attempt + 1))
                if delay > 300:
                    raise RuntimeError(f"{sid}: Fenrir retry after {delay:.0f}s: {info.get('message')}") from None
                print(f"Fenrir {sid}: retry in {delay + 1:.0f}s", flush=True)
                time.sleep(max(1, delay + 1))
        candidate = result["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise RuntimeError(f"{sid}: incomplete Fenrir response")
        part = next(p["inlineData"] for p in candidate["content"]["parts"] if "inlineData" in p)
        wav = base64.b64decode(part["data"], validate=True)
        if part["mimeType"].startswith("audio/L16") and "rate=24000" in part["mimeType"]:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                w.writeframes(wav)
            wav = buf.getvalue()
        with wave.open(io.BytesIO(wav), "rb") as w:
            if w.getsampwidth() != 2 or w.getnframes() == 0:
                raise ValueError(f"{sid}: expected nonempty PCM16 WAV")
            seconds = w.getnframes()/w.getframerate()
        _atomic(path, wav)
        rows[sid] = dict(input_sha256=fingerprint, wav_sha256=hashlib.sha256(wav).hexdigest(),
                         model=result.get("modelVersion", MODEL), voice="Fenrir", seconds=seconds)
        _atomic(manifest, json.dumps(rows, indent=2).encode())
        print(f"Fenrir {sid}: {seconds:.2f}s", flush=True)
