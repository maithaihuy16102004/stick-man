"""Gemini API client for the planners (provider seam).

The credential lives ONLY in the registered ``custom.gemini``
connection. This module never reads, logs, stores, or prints any key
material. Credential resolution order for generate_json():

1. An explicitly passed ``api_key`` (constructor/injectable: tests on
   other machines, callers that already hold a key). Used only for the
   direct HTTPS call, never written anywhere.
2. The connector helper subprocess (this VM's path): the helper
   resolves the credential itself via an hsurr: surrogate and calls
   only generativelanguage.googleapis.com. Helper path defaults to
   ``~/workspace/custom-connectors/custom.gemini/bin/gemini.py`` and
   is overridable via the constructor (unit tests inject a fake
   helper returning canned JSON -- no live calls in the test suite).
3. The process-local ``GEMINI_API_KEY`` / ``GEMINI_API_KEYS`` key ring
   (the Windows path). Keys are tried in order and never logged.
4. Otherwise ``NoGeminiAvailable`` is raised; the planner catches it
   and falls back with a label.

Retry policy: one retry on timeout/503. HTTP 429 raises
RateLimitedError immediately with NO retry -- the caller must stop
and surface the error (the planner falls back, labelled).

Responses are checked before use: finishReason must be "STOP" and
usageMetadata token counts are returned with the text. Prompts and
raw responses are never logged.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest")
DEFAULT_HELPER_PATH = (
    Path.home() / "workspace" / "custom-connectors" / "custom.gemini"
    / "bin" / "gemini.py"
)
REQUEST_TIMEOUT = 60


class GeminiError(RuntimeError):
    """Any Gemini failure that is not a missing credential."""


class NoGeminiAvailable(GeminiError):
    """No credential path resolved (no key, no helper, no env var)."""


class RateLimitedError(GeminiError):
    """HTTP 429. Callers must NOT retry; fall back and surface it."""


def _split_key_ring(value: str) -> list[str]:
    """Parse a JSON array or comma/newline-delimited process-local key ring."""
    value = str(value or "").strip()
    if not value:
        return []
    if value.startswith("["):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError:
            decoded = []
        if isinstance(decoded, list):
            return [str(item).strip() for item in decoded if str(item).strip()]
    return [item.strip() for item in value.replace("\r", "\n").replace(",", "\n").split("\n")
            if item.strip()]


def api_key_ring(explicit: str | None = None) -> list[str]:
    """Return ordered unique keys without exposing any key material."""
    candidates: list[str] = []
    if explicit:
        candidates.append(str(explicit).strip())
    candidates.append(os.environ.get("GEMINI_API_KEY", "").strip())
    candidates.extend(_split_key_ring(os.environ.get("GEMINI_API_KEYS", "")))
    return list(dict.fromkeys(item for item in candidates if item))


def request_json_with_key_ring(url: str, *, data: bytes | None = None,
                               timeout: int = REQUEST_TIMEOUT,
                               method: str | None = None,
                               headers: dict | None = None,
                               explicit_key: str | None = None) -> tuple[dict, int]:
    """Make one JSON request while rotating credentials; return payload and slot."""
    keys = api_key_ring(explicit_key)
    if not keys:
        raise NoGeminiAvailable("no Gemini API key configured")
    failures: list[str] = []
    for index, key in enumerate(keys, start=1):
        request_headers = dict(headers or {})
        request_headers["x-goog-api-key"] = key
        request = urllib.request.Request(url, data=data, headers=request_headers,
                                         method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8")), index
        except urllib.error.HTTPError as exc:
            failures.append(f"key_{index}=HTTP_{exc.code}")
        except (urllib.error.URLError, TimeoutError):
            failures.append(f"key_{index}=transport")
    raise GeminiError(f"Gemini request exhausted {len(keys)} key(s): " + ", ".join(failures))


def _parse_response(payload, model: str) -> tuple[str, dict]:
    """Extract (text, usage) from a generateContent payload.

    finishReason must be "STOP" before the text is trusted.
    """
    if not isinstance(payload, dict):
        raise GeminiError(f"Gemini {model} returned a non-object payload")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiError(
            f"Gemini {model} returned no candidates: "
            f"{str(payload)[:200]}")
    first = candidates[0] if isinstance(candidates[0], dict) else {}
    finish_reason = first.get("finishReason")
    if finish_reason != "STOP":
        raise GeminiError(
            f"Gemini {model} finishReason={finish_reason!r} "
            "(text is not trustworthy unless STOP)")
    try:
        text = first["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError(
            f"Gemini {model} returned no text: {str(payload)[:200]}") from exc
    usage_meta = payload.get("usageMetadata") or {}
    usage = {
        "prompt_tokens": int(usage_meta.get("promptTokenCount") or 0),
        "candidates_tokens": int(usage_meta.get("candidatesTokenCount") or 0),
        "total_tokens": int(usage_meta.get("totalTokenCount") or 0),
    }
    return text, usage


class GeminiClient:
    """One Gemini caller with the credential resolution above."""

    def __init__(self, *, api_key: str | None = None,
                 helper_path=None, timeout: int = REQUEST_TIMEOUT):
        self._api_key = api_key or None
        self._helper_explicit = helper_path is not None
        self._helper_path = (Path(helper_path) if helper_path is not None
                             else DEFAULT_HELPER_PATH)
        self.timeout = timeout

    # -- availability -------------------------------------------------

    def helper_available(self) -> bool:
        try:
            return self._helper_path.is_file()
        except OSError:
            return False

    def available(self) -> bool:
        """True when some credential path exists (no network call)."""
        return bool(api_key_ring(self._api_key)) or self.helper_available()

    # -- main entry ---------------------------------------------------

    def generate_json(self, prompt: str, *, model: str = DEFAULT_MODEL,
                      max_tokens: int = 4096,
                      timeout: int | None = None,
                      attempts: int = 2) -> tuple[str, dict, str]:
        """Generate JSON text. Returns (text, usage, model_used).

        ``usage`` is {prompt_tokens, candidates_tokens, total_tokens}.
        Raises NoGeminiAvailable, RateLimitedError, or GeminiError.
        """
        effective_timeout = self.timeout if timeout is None else timeout
        keys = api_key_ring(self._api_key)
        if keys:
            return self._generate_direct(
                prompt, model, keys, max_tokens, effective_timeout, attempts)
        if self.helper_available():
            return self._generate_via_helper(
                prompt, model, max_tokens, effective_timeout)
        if self._helper_explicit:
            raise GeminiError(
                f"Gemini helper not found at {self._helper_path}")
        raise NoGeminiAvailable(
            "no Gemini credential: no explicit key, no connector "
            f"helper at {self._helper_path}, GEMINI_API_KEY not set")

    def generate_json_with_tools(self, prompt: str, *, declarations: list[dict],
                                 executor, model: str = DEFAULT_MODEL,
                                 max_tokens: int = 4096, max_tool_calls: int = 4,
                                 timeout: int | None = None) -> tuple[str, dict, str, list[dict]]:
        """Run a bounded real function-calling loop, then return strict JSON text.

        The first turn is forced to call one registered tool. Later turns may
        call another tool or produce the final JSON. Arbitrary shell/code tools
        cannot appear because only ``declarations`` are sent and every call is
        dispatched through the supplied allow-listed executor.
        """
        keys = api_key_ring(self._api_key)
        if not keys:
            raise NoGeminiAvailable("direct API key required for Gemini function calling")
        effective_timeout = self.timeout if timeout is None else timeout
        url = f"{GEMINI_API_URL}/{model}:generateContent"
        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        trace: list[dict] = []
        usage_total = {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}
        for turn in range(max(1, int(max_tool_calls)) + 1):
            config = {"temperature": .25, "maxOutputTokens": max_tokens}
            body = {"contents": contents,
                    "tools": [{"functionDeclarations": declarations}],
                    "toolConfig": {"functionCallingConfig": {
                        "mode": "ANY" if turn == 0 else "AUTO",
                        **({"allowedFunctionNames": [item["name"] for item in declarations]} if turn == 0 else {}),
                    }},
                    "generationConfig": config}
            encoded = json.dumps(body).encode("utf-8")
            payload = None
            failures: list[str] = []
            for key_index, key in enumerate(keys, start=1):
                for attempt in (1, 2):
                    request = urllib.request.Request(url, data=encoded,
                                                     headers={"Content-Type": "application/json",
                                                              "x-goog-api-key": key}, method="POST")
                    try:
                        with urllib.request.urlopen(request, timeout=effective_timeout) as response:
                            payload = json.loads(response.read().decode("utf-8"))
                        break
                    except urllib.error.HTTPError as exc:
                        failures.append(f"key_{key_index}=HTTP_{exc.code}")
                        if exc.code in {429, 503} and attempt == 1:
                            time.sleep(2)
                            continue
                        break
                    except (urllib.error.URLError, TimeoutError):
                        failures.append(f"key_{key_index}=transport")
                        if attempt == 1:
                            time.sleep(2)
                            continue
                        break
                if payload is not None:
                    break
            if payload is None:
                raise GeminiError(
                    f"Gemini {model} function calling exhausted {len(keys)} key(s): "
                    + ", ".join(failures[-len(keys):]))
            candidates = payload.get("candidates") or []
            if not candidates:
                raise GeminiError(f"Gemini {model} function loop returned no candidates")
            content = candidates[0].get("content") or {}
            parts = content.get("parts") or []
            meta = payload.get("usageMetadata") or {}
            usage_total["prompt_tokens"] += int(meta.get("promptTokenCount") or 0)
            usage_total["candidates_tokens"] += int(meta.get("candidatesTokenCount") or 0)
            usage_total["total_tokens"] += int(meta.get("totalTokenCount") or 0)
            calls = [part["functionCall"] for part in parts if isinstance(part, dict) and part.get("functionCall")]
            if not calls:
                text_parts = [str(part.get("text", "")) for part in parts if isinstance(part, dict) and part.get("text")]
                text = "".join(text_parts).strip()
                if not text:
                    raise GeminiError(f"Gemini {model} function loop returned neither tool call nor JSON text")
                return text, usage_total, model, trace
            contents.append({"role": "model", "parts": parts})
            responses = []
            for call in calls:
                name = str(call.get("name", ""))
                arguments = call.get("args") or {}
                result = executor(name, arguments)
                trace.append({"name": name, "arguments": arguments, "result": result})
                responses.append({"functionResponse": {"name": name, "response": {"result": result}}})
            contents.append({"role": "user", "parts": responses})
        raise GeminiError(f"Gemini {model} exceeded bounded function-call loop ({max_tool_calls})")

    # -- transports ---------------------------------------------------

    def _generate_direct(self, prompt: str, model: str, api_keys: list[str],
                         max_tokens: int, timeout: int, attempts: int = 2):
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }).encode("utf-8")
        models_to_try = [model]
        if model in FALLBACK_MODELS or model == DEFAULT_MODEL:
            for fallback in FALLBACK_MODELS:
                if fallback not in models_to_try:
                    models_to_try.append(fallback)
        last_error = ""
        attempts = max(1, min(2, int(attempts)))
        key_failures: list[str] = []
        for idx, candidate_model in enumerate(models_to_try):
            url = f"{GEMINI_API_URL}/{candidate_model}:generateContent"
            has_fallback = idx + 1 < len(models_to_try)
            for key_index, api_key in enumerate(api_keys, start=1):
                for attempt in range(1, attempts + 1):
                    req = urllib.request.Request(
                        url, data=body,
                        headers={"Content-Type": "application/json",
                                 "x-goog-api-key": api_key},
                        method="POST")
                    try:
                        with urllib.request.urlopen(req, timeout=timeout) as resp:
                            payload = json.loads(resp.read().decode("utf-8"))
                    except urllib.error.HTTPError as exc:
                        key_failures.append(f"{candidate_model}/key_{key_index}=HTTP_{exc.code}")
                        last_error = f"Gemini API HTTP {exc.code} (model {candidate_model}, key_{key_index})"
                        if exc.code in {429, 503} and attempt < attempts:
                            time.sleep(2 if exc.code == 429 else 5)
                            continue
                        break
                    except (urllib.error.URLError, TimeoutError):
                        key_failures.append(f"{candidate_model}/key_{key_index}=transport")
                        last_error = f"Gemini API unreachable (model {candidate_model}, key_{key_index})"
                        if attempt < attempts:
                            time.sleep(2)
                            continue
                        break
                    text, usage = _parse_response(payload, candidate_model)
                    usage["credential_slot"] = key_index
                    return text, usage, candidate_model
            if has_fallback:
                continue
        detail = ", ".join(key_failures[-12:])
        if key_failures and all("HTTP_429" in item for item in key_failures):
            raise RateLimitedError(
                f"Gemini exhausted {len(api_keys)} key(s) and {len(models_to_try)} model(s): {detail}")
        raise GeminiError((last_error or f"Gemini {model} call failed") + (f"; {detail}" if detail else ""))

    def _generate_via_helper(self, prompt: str, model: str,
                             max_tokens: int, timeout: int):
        argv = [
            sys.executable, str(self._helper_path), "generate",
            "--model", model, "--prompt", prompt, "--json",
            "--max-tokens", str(max_tokens),
        ]
        last_error = ""
        for attempt in (1, 2):
            try:
                proc = subprocess.run(
                    argv, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                # First call after setup can time out on the egress
                # handshake; one retry, then it works in ~1s.
                last_error = f"Gemini helper timed out: {exc}"
                if attempt == 1:
                    continue
                raise GeminiError(last_error) from exc
            if proc.returncode != 0:
                detail = (proc.stderr or "").strip()[:300]
                if "429" in detail:
                    raise RateLimitedError(
                        f"Gemini API HTTP 429 (model {model}): {detail}")
                last_error = (f"Gemini helper failed (exit "
                              f"{proc.returncode}): {detail}")
                if "503" in detail and attempt == 1:
                    time.sleep(2)
                    continue
                raise GeminiError(last_error)
            try:
                payload = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                raise GeminiError(
                    "Gemini helper returned non-JSON output: "
                    f"{proc.stdout[:200]}") from exc
            text, usage = _parse_response(payload, model)
            return text, usage, model
        raise GeminiError(last_error or f"Gemini {model} call failed")
