"""OpenRouter free-only transport for the VEBAY production path.

The public interface mirrors the small part of the old Gemini client used by
the map pipeline. Credentials are read at call time and never persisted here.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import threading
import urllib.error
import urllib.request

API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS_URL = "https://openrouter.ai/api/v1/models"
DEFAULT_MODEL = "openrouter/free"
GEMINI_API_URL = API_URL  # Legacy callers pass a URL; transport ignores it.
_KEY_RING_LOCK = threading.RLock()


class GeminiError(RuntimeError):
    """Provider failure; name retained for existing exception handlers."""


def _registry_openrouter_key() -> str:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
                return str(winreg.QueryValueEx(handle, "OPENROUTER_API_KEY")[0] or "").strip()
        except (OSError, ImportError):
            pass
    return ""


def _parse_key_list(raw: str | None) -> list[str]:
    text = str(raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except ValueError:
            pass
    return [part.strip() for part in re.split(r"[,\n;]+", text) if part.strip()]


def set_runtime_api_keys(keys: list[str] | None) -> None:
    """Atomically update runtime OpenRouter credential env vars under the key-ring lock."""
    cleaned = list(dict.fromkeys(str(item).strip() for item in (keys or []) if str(item).strip()))
    with _KEY_RING_LOCK:
        if cleaned:
            os.environ["OPENROUTER_API_KEY"] = cleaned[0]
            os.environ["OPENROUTER_API_KEYS"] = json.dumps(cleaned)
        else:
            os.environ.pop("OPENROUTER_API_KEY", None)
            os.environ.pop("OPENROUTER_API_KEYS", None)


def api_key_ring(explicit: str | None = None) -> list[str]:
    with _KEY_RING_LOCK:
        values: list[str] = []
        for source in (
            explicit,
            os.environ.get("OPENROUTER_API_KEY", ""),
            os.environ.get("OPENROUTER_API_KEYS", ""),
            _registry_openrouter_key(),
        ):
            values.extend(_parse_key_list(source))
        return list(dict.fromkeys(values))


def free_model(model: str) -> str:
    model = str(model or DEFAULT_MODEL).strip()
    if model != DEFAULT_MODEL and not model.endswith(":free"):
        raise GeminiError("OpenRouter paid model rejected: only openrouter/free or :free is allowed")
    return model


_KEY_ROTATE_HTTP_CODES = {401, 402, 403, 429}
_TRANSIENT_HTTP_CODES = {408, 500, 502, 503, 504}


def _http_error_detail(exc: urllib.error.HTTPError) -> str:
    raw = b""
    try:
        raw = exc.read(1024) or b""
    except Exception:
        pass
    finally:
        try:
            exc.close()
        except Exception:
            pass
    text = raw.decode("utf-8", errors="replace").strip()
    if text:
        try:
            parsed = json.loads(text)
            err = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(err, dict) and err.get("message"):
                text = str(err["message"])
            elif isinstance(parsed, dict) and parsed.get("message"):
                text = str(parsed["message"])
        except ValueError:
            pass
    compact = " ".join((text or str(exc.reason or "")).split())
    return compact[:220] if compact else f"HTTP {exc.code}"


def _call(messages: list[dict], *, model: str = DEFAULT_MODEL,
          max_tokens: int = 4096, timeout: int = 90, tools: list[dict] | None = None,
          tool_choice: str | None = None, explicit_key: str | None = None) -> tuple[dict, int]:
    model = free_model(model)
    keys = api_key_ring(explicit_key)
    if not keys:
        raise GeminiError("OPENROUTER_KEY_REQUIRED: missing OPENROUTER_API_KEY")
    body: dict = {"model": model, "messages": messages,
                  "max_tokens": max_tokens, "temperature": .2}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = tool_choice or "auto"
    encoded = json.dumps(body).encode("utf-8")
    failures = []
    saw_key_or_quota_error = False
    saw_transient_error = False
    for slot, key in enumerate(keys, 1):
        request = urllib.request.Request(API_URL, data=encoded, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json",
            "HTTP-Referer": os.environ.get("VEBAY_PUBLIC_URL", "http://127.0.0.1:8788"), "X-Title": "VEBAY Studio",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw_body = response.read()
            payload = json.loads(raw_body.decode("utf-8"))
            msg = _choice_message(payload)
            if msg.get("tool_calls") is not None:
                _parse_tool_calls(msg)
            _usage(payload)
            return payload, slot
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            saw_transient_error = True
            failures.append(f"key_{slot}=InvalidJSON({type(exc).__name__})")
        except urllib.error.HTTPError as exc:
            detail = _http_error_detail(exc)
            if exc.code in _KEY_ROTATE_HTTP_CODES:
                saw_key_or_quota_error = True
                failures.append(f"key_{slot}=HTTP_{exc.code} ({detail})")
            elif exc.code in _TRANSIENT_HTTP_CODES:
                saw_transient_error = True
                failures.append(f"key_{slot}=HTTP_{exc.code} ({detail})")
            else:
                raise GeminiError(f"OpenRouter HTTP_{exc.code} ({model}): {detail}") from exc
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            saw_transient_error = True
            failures.append(f"key_{slot}={type(exc).__name__}")
    prefix = (
        "OPENROUTER_KEY_REQUIRED: free inference failed: "
        if (saw_key_or_quota_error and not saw_transient_error)
        else f"OpenRouter transient failure ({model}): "
    )
    raise GeminiError(prefix + ", ".join(failures))


def _choice_message(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise GeminiError("OpenRouter returned non-object JSON payload")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise GeminiError("OpenRouter returned invalid choices schema")
    msg = choices[0].get("message")
    if not isinstance(msg, dict):
        raise GeminiError("OpenRouter returned invalid message schema")
    return msg


def _parse_tool_calls(message: dict) -> list[tuple[str, str, dict]]:
    raw_calls = message.get("tool_calls")
    if raw_calls is None:
        return []
    if not isinstance(raw_calls, list):
        raise GeminiError("OpenRouter returned invalid tool_calls schema")
    parsed: list[tuple[str, str, dict]] = []
    for call in raw_calls:
        if not isinstance(call, dict):
            raise GeminiError("OpenRouter returned invalid tool call entry")
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id.strip():
            raise GeminiError("OpenRouter returned tool call without valid id")
        function = call.get("function")
        if not isinstance(function, dict):
            raise GeminiError("OpenRouter returned invalid tool function schema")
        name = function.get("name")
        if not isinstance(name, str) or not name.strip():
            raise GeminiError("OpenRouter returned tool call without function name")
        raw_args = function.get("arguments")
        if raw_args is None or raw_args == "":
            args: dict = {}
        elif isinstance(raw_args, dict):
            args = raw_args
        elif isinstance(raw_args, str):
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError as exc:
                raise GeminiError("OpenRouter returned invalid tool arguments") from exc
            if not isinstance(args, dict):
                raise GeminiError("OpenRouter returned non-object tool arguments")
        else:
            raise GeminiError("OpenRouter returned invalid tool arguments type")
        parsed.append((call_id, name, args))
    return parsed


def _text(payload: dict) -> str:
    msg = _choice_message(payload)
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(str(item.get("text", "")) for item in content if isinstance(item, dict))
    if not isinstance(content, str) or not content.strip():
        raise GeminiError("OpenRouter returned no text")
    return content.strip()


def _int_token(raw: dict, key: str) -> int:
    value = raw.get(key)
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise GeminiError(f"OpenRouter returned invalid {key}: {value!r}")
    return value


def _usage(payload: dict) -> dict:
    raw = payload.get("usage") if isinstance(payload, dict) else {}
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise GeminiError("OpenRouter returned invalid usage schema")
    return {
        "prompt_tokens": _int_token(raw, "prompt_tokens"),
        "candidates_tokens": _int_token(raw, "completion_tokens"),
        "total_tokens": _int_token(raw, "total_tokens"),
    }


def _messages_from_gemini_body(body: dict) -> list[dict]:
    if not isinstance(body, dict):
        raise GeminiError("OpenRouter request body must be a JSON object")
    contents = body.get("contents") or []
    if not isinstance(contents, list):
        raise GeminiError("OpenRouter request contents must be a list")
    content = []
    for entry in contents:
        if not isinstance(entry, dict):
            raise GeminiError("OpenRouter request content entry must be an object")
        parts = entry.get("parts") or []
        if not isinstance(parts, list):
            raise GeminiError("OpenRouter request parts must be a list")
        for part in parts:
            if not isinstance(part, dict):
                raise GeminiError("OpenRouter request part must be an object")
            if "text" in part:
                content.append({"type": "text", "text": str(part["text"])})
            elif "inline_data" in part:
                media = part["inline_data"]
                if not isinstance(media, dict):
                    raise GeminiError("OpenRouter inline_data must be an object")
                mime = str(media.get("mime_type") or "")
                if mime.startswith("image/"):
                    raw_data = media.get("data")
                    if not isinstance(raw_data, str) or not raw_data:
                        raise GeminiError("OpenRouter inline image missing base64 data")
                    content.append({"type": "image_url", "image_url": {
                        "url": f"data:{mime};base64,{raw_data}"}})
                elif mime.startswith("video/"):
                    # The caller also supplies a dense sheet sampled from this MP4.
                    content.append({"type": "text", "text": "Video motion is represented by the attached contact sheet."})
    return [{"role": "user", "content": content}]


def request_json_with_key_ring(url: str, *, data: bytes | None = None,
                               timeout: int = 90, method: str | None = None,
                               headers: dict | None = None,
                               explicit_key: str | None = None) -> tuple[dict, int]:
    """Adapter for existing multimodal reviewers; returns Gemini-shaped text only."""
    if not data:
        raise GeminiError("OpenRouter request requires a prompt body")
    try:
        body = json.loads(data.decode("utf-8")) if isinstance(data, (bytes, bytearray)) else json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        raise GeminiError("OpenRouter request body is invalid JSON") from exc
    if not isinstance(body, dict):
        raise GeminiError("OpenRouter request body must be a JSON object")
    gen_cfg = body.get("generationConfig") or {}
    if not isinstance(gen_cfg, dict):
        raise GeminiError("OpenRouter generationConfig must be an object")
    max_tokens = _int_token(gen_cfg, "maxOutputTokens") or 4096
    model_path = url.split("/chat/completions/", 1)[-1]
    model = free_model(model_path.split(":generateContent", 1)[0]
                       if ":generateContent" in model_path else DEFAULT_MODEL)
    payload, slot = _call(_messages_from_gemini_body(body), model=model,
                          max_tokens=max_tokens,
                          timeout=timeout, explicit_key=explicit_key)
    usage = _usage(payload)
    return {"candidates": [{"content": {"parts": [{"text": _text(payload)}]}}],
            "usageMetadata": {"promptTokenCount": usage["prompt_tokens"],
                              "candidatesTokenCount": usage["candidates_tokens"],
                              "totalTokenCount": usage["total_tokens"]},
            "provider_model": payload.get("model", model)}, slot


class GeminiClient:
    """Legacy class name for source compatibility; every request uses OpenRouter."""

    def __init__(self, *, api_key: str | None = None, timeout: int = 90, **_kwargs):
        self.api_key = api_key
        self.timeout = timeout

    def available(self) -> bool:
        return bool(api_key_ring(self.api_key))

    def generate_json(self, prompt: str, *, model: str = DEFAULT_MODEL,
                      max_tokens: int = 4096, timeout: int | None = None,
                      attempts: int = 1) -> tuple[str, dict, str]:
        payload, slot = _call([{"role": "user", "content": prompt}], model=model,
                              max_tokens=max_tokens, timeout=timeout or self.timeout,
                              explicit_key=self.api_key)
        usage = _usage(payload)
        usage["credential_slot"] = slot
        return _text(payload), usage, str(payload.get("model") or model)

    def generate_json_with_tools(self, prompt: str, *, declarations: list[dict],
                                 executor, model: str = DEFAULT_MODEL,
                                 max_tokens: int = 4096, max_tool_calls: int = 4,
                                 timeout: int | None = None) -> tuple[str, dict, str, list[dict]]:
        def json_schema(value):
            if isinstance(value, list):
                return [json_schema(item) for item in value]
            if isinstance(value, dict):
                return {key: (item.lower() if key == "type" and isinstance(item, str)
                              else json_schema(item)) for key, item in value.items()}
            return value

        tools = [{"type": "function", "function": {
            "name": item["name"], "description": item.get("description", ""),
            "parameters": json_schema(item.get("parameters") or {"type": "object", "properties": {}})}}
            for item in declarations]
        messages: list[dict] = [{"role": "user", "content": prompt}]
        trace = []
        usage = {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}
        for turn in range(max_tool_calls + 1):
            payload, _ = _call(messages, model=model, max_tokens=max_tokens,
                               timeout=timeout or self.timeout, tools=tools,
                               tool_choice="required" if turn == 0 else "auto",
                               explicit_key=self.api_key)
            for key, value in _usage(payload).items():
                usage[key] += value
            message = _choice_message(payload)
            calls = _parse_tool_calls(message)
            if not calls:
                if turn == 0:
                    raise GeminiError("OpenRouter free model did not call the required research tool")
                return _text(payload), usage, str(payload.get("model") or model), trace
            messages.append(message)
            for call_id, name, args in calls:
                result = executor(name, args)
                trace.append({"name": name, "arguments": args, "result": result})
                messages.append({"role": "tool", "tool_call_id": call_id,
                                 "content": json.dumps(result, ensure_ascii=False)})
        raise GeminiError("OpenRouter exceeded bounded tool loop")
