"""Combat aims skip the prop-rest branch of _target() (Round 22).

_target()'s first branch returns the event prop's rest position --
right for manipulation primitives (aim at the prop), wrong for
combat: a strike aims at the TARGET, and the held weapon's rest
sits at the attacker's own hand. The Zeus FIRE event carries
prop_id prop_lightning, so fire_ranged aimed at Zeus's own hand
and the arm never extended (verified on the shot-66 frame). Combat
primitives now skip the prop branch; the contact / target /
other-name / facing chain below still applies.
"""
import pathlib

p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/product_renderer.py")
src = p.read_text(encoding="utf-8")
old = '''    def _target():
        pid = event.get("prop_id")
        if pid and str(pid) in ctx["rests"]:
            return ctx["rests"][str(pid)]'''
new = '''    def _target():
        if primitive not in ("punch", "kick", "slash", "thrust",
                             "throw_prop", "fire_ranged", "dodge",
                             "hit_react"):
            pid = event.get("prop_id")
            if pid and str(pid) in ctx["rests"]:
                return ctx["rests"][str(pid)]'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")
print("combat _target gate applied")
