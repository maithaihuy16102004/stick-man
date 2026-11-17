import pathlib

def replace(path, old, new, count=1):
    p = pathlib.Path(path)
    text = p.read_text()
    assert text.count(old) == count, (path, text.count(old), old[:80])
    p.write_text(text.replace(old, new))

AD = "ai_clip_studio/studio_script_v1_adapter.py"
PR = "ai_clip_studio/product_renderer.py"

# 1. Adapter: compute the signature prop in the cast loop.
replace(AD,
"""        description = " ".join(p for p in (role, appearance) if p).strip()
        cast.append({""",
"""        # A declared SIGNATURE_PROP names the prop this character
        # habitually carries (e.g. Poseidon's trident). The renderer
        # seeds such a prop into the owner's hand when no compiled
        # event ever stages it; every other prop keeps event-only
        # presence. Stored raw (script token); the renderer matches
        # it against the prop id and name.
        signature_prop = _field_text(fields, "SIGNATURE_PROP").strip() or None
        description = " ".join(p for p in (role, appearance) if p).strip()
        cast.append({""")

# 2. Adapter: main character entry carries signature_prop.
replace(AD,
"""            "eye_count": render_traits["eye_count"],""",
"""            "eye_count": render_traits["eye_count"],
            "signature_prop": signature_prop,""")

# 3. Adapter: fallback speaker entry carries signature_prop: None.
replace(AD,
"""                "eye_count": traits.get("eye_count", 2),""",
"""                "eye_count": traits.get("eye_count", 2),
                "signature_prop": None,""")

# 4. Renderer: docstring records the signature-seed rule.
replace(PR,
"""    ``rests`` maps prop id -> (x, y) rest position; ``rest_kinds``
    maps prop id -> "pocket"|"surface"; ``pocket_anchors`` maps prop
    id -> owner character id for pocket rests. Incoming holds (from
    the full event history, or plan_shots holder tracking when there
    is no history) seed a HOLD event at the shot start so a prop
    grasped earlier stays in hand. Returns (machine, pids,
    prop_kinds, rest_kinds, diagnostics) or (None, [], {}, {}, [])
    when the shot has no compiled events or no props.
    \"\"\"""",
"""    ``rests`` maps prop id -> (x, y) rest position; ``rest_kinds``
    maps prop id -> "pocket"|"surface"; ``pocket_anchors`` maps prop
    id -> owner character id for pocket rests. Incoming holds (from
    the full event history, or plan_shots holder tracking when there
    is no history) seed a HOLD event at the shot start so a prop
    grasped earlier stays in hand. An adapter-declared OWNER (ID
    form) seeds a HOLD only for a declared SIGNATURE_PROP that no
    compiled event ever stages: owner-held signature props must be
    visible, while a pocket prop must never appear in hand before
    its take-out shot. Returns (machine, pids, prop_kinds,
    rest_kinds, diagnostics) or (None, [], {}, {}, []) when the shot
    has no compiled events or no props.
    \"\"\"""")

# 5. Renderer: precompute signature map + event prop ids before seeding.
replace(PR,
"""    machine_events = list(shot_events)
    holders = shot.get("prop_holders") or {}
    for pid in pids:""",
"""    machine_events = list(shot_events)
    holders = shot.get("prop_holders") or {}
    # Declared signature props (adapter: SIGNATURE_PROP field) by
    # character id, and every prop id any compiled event stages.
    signature_by_char: dict[str, str] = {}
    for _c in package.get("characters") or []:
        if not isinstance(_c, dict):
            continue
        _sig = str(_c.get("signature_prop") or "").strip()
        _cid = _c.get("id") or _c.get("identity_id")
        if _sig and _cid:
            signature_by_char[str(_cid)] = _sig
    event_pids = {str(e.get("prop_id")) for e in all_events
                  if isinstance(e, dict) and e.get("prop_id")}
    for pid in pids:""")

# 6. Renderer: resolve ID-form owners (gated) instead of dropping them.
replace(PR,
"""        holder_id = _incoming_holder(all_events, pid, t0)
        if holder_id is None:
            holder_name = holders.get(pid)
            if holder_name is None and shot.get("props") \\
                    and pid == str(shot["props"][0]):
                holder_name = shot.get("prop_holder")
            holder_id = name_to_id.get(str(holder_name)) \\
                if holder_name else None""",
"""        holder_id = _incoming_holder(all_events, pid, t0)
        if holder_id is None:
            holder_name = holders.get(pid)
            if holder_name is None and shot.get("props") \\
                    and pid == str(shot["props"][0]):
                holder_name = shot.get("prop_holder")
            if holder_name:
                holder_str = str(holder_name)
                if holder_str in id_to_name:
                    # Adapter-declared owner (ID form). The old code
                    # looked the ID up in name_to_id and always got
                    # None, so owner-held signature props were never
                    # seeded and never drawn. Seed ONLY a declared
                    # signature prop that no compiled event stages.
                    if pid in event_pids:
                        continue
                    _sig = signature_by_char.get(holder_str)
                    _pname = str(prop_dicts[pid].get("name") or "")
                    if _sig is None or _sig.strip().lower() not in (
                            pid.lower(), _pname.lower()):
                        continue
                    holder_id = holder_str
                else:
                    holder_id = name_to_id.get(holder_str)""")

print("OK: 6 edits applied")
