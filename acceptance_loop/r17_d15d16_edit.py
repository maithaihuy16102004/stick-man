"""R17 D15 + D16: rain-gate the puddle; Mediterranean windows use the lit rule."""
import pathlib

pr = pathlib.Path("ai_clip_studio/product_renderer.py")
src = pr.read_text()
old = '''        if "bend_pick" in cues and prop.get("x"):
            _draw_puddle(d, prop["x"], _prop_ground_y)'''
new = '''        # R17-D15: the puddle is a RAIN element, not a bend_pick
        # element -- without the rainy gate, the scene-leaked
        # bend_pick cue drew a rain puddle on sunny streets.
        if rainy and "bend_pick" in cues and prop.get("x"):
            _draw_puddle(d, prop["x"], _prop_ground_y)'''
assert src.count(old) == 1, src.count(old)
pr.write_text(src.replace(old, new))

ev = pathlib.Path("ai_clip_studio/environment_v2.py")
src = ev.read_text()
old = '''            (0.55, 0.7, 0.06), (40, 70, 120), "glass",'''
new = '''            # R17-D16: the lit-window rule (ambient < 0.40 -> warm
            # glass) via ctx, like every other facade -- the hardcoded
            # dark glass left the night huts' windows unlit.
            (0.55, 0.7, 0.06), ctx["window_color"], "glass",'''
assert src.count(old) == 1, src.count(old)
ev.write_text(src.replace(old, new))
print("D15+D16 OK")
