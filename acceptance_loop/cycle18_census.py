"""Census for the Cycle-18 carry-break rule: mid-sentence capitalized
tokens in action sentences (proper-name evidence) + Zeus/Ep1
carry-resolved events. Read-only; prints to stdout."""
import re
import sys
from collections import Counter
from pathlib import Path

HOME = Path.home()
sys.path.insert(0, str(HOME / "workspace/agent"))

from ai_clip_studio.action_compiler import (  # noqa: E402
    _iter_action_sentences, compile_actions)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

SCRIPTS = {
    "V4": "acceptance_loop/wukong_check/WUKONG_EP001_V4.studio.md",
    "V5": "acceptance_loop/wukong_check/WUKONG_EP001_V5.studio.md",
    "Zeus": "agent/examples/zeus_ep01_fall_of_cronus.studio.md",
    "Ep1": "agent/examples/hitler_ep01_munich_1914.studio.md",
}

_TOKEN_RE = re.compile(r"^[\(\[\"'“‘]+|[\)\]\.,;:!?\"'”’]+$")


def _clean(tok):
    tok = _TOKEN_RE.sub("", tok)
    low = tok.lower()
    if low.endswith("'s") or low.endswith("’s"):
        tok = tok[:-2]
    return tok


def census(pkg):
    cap_mid = Counter()
    low_mid = Counter()
    for _n, _sid, _shot, sentence, _line in _iter_action_sentences(pkg):
        toks = sentence.split()
        for tok in toks[1:]:
            c = _clean(tok)
            if len(c) < 2 or not c.isalpha():
                continue
            if c[0].isupper() and not c.isupper():
                cap_mid[c.lower()] += 1
            elif c[0].islower():
                low_mid[c.lower()] += 1
    return cap_mid, low_mid


for label, rel in SCRIPTS.items():
    text = (HOME / "workspace" / rel).read_text(encoding="utf-8")
    pkg = adapt_document(parse_studio_script_v1(text))
    cap_mid, low_mid = census(pkg)
    print(f"== {label}: mid-sentence capitalized tokens "
          f"(cap_count, lower_mid_count):")
    for tok, cnt in sorted(cap_mid.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"    {tok}: cap={cnt} low={low_mid.get(tok, 0)}")
    if label in ("Zeus", "Ep1"):
        events, _u = compile_actions(pkg)
        carry = [e for e in events
                 if any("carried over" in n for n in (e.get("notes") or []))]
        print(f"== {label}: events={len(events)} carry={len(carry)}")
        for e in carry:
            t = (e.get("directive_text") or "").strip()
            first = t.split()[0] if t.split() else ""
            print("   ", e.get("shot_id"), e.get("action_type"),
                  e.get("actor_id"), repr(first), "|", t[:70])
