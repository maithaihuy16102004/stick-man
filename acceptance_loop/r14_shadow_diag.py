"""R14 diagnosis: log every cast_shadow_spec call during a #1 _render_shot."""
import runpy

import ai_clip_studio.lighting as L
import ai_clip_studio.environment_v2 as E
import ai_clip_studio.product_renderer as P

orig = L.cast_shadow_spec
LOG = []


def spy(ground_pos, height, half_width, light, camera, frame_size):
    r = orig(ground_pos, height, half_width, light, camera, frame_size)
    LOG.append((tuple(round(v, 2) for v in ground_pos), round(height, 2),
                round(half_width, 2),
                None if r is None else [tuple(round(v) for v in p)
                                        for p in r["polygon_px"]]))
    return r


L.cast_shadow_spec = spy
E.cast_shadow_spec = spy
P.cast_shadow_spec = spy

runpy.run_path("/home/hatch/workspace/acceptance_loop/r13_env_probe.py",
               run_name="__main__")

print("CALLS:", len(LOG))
for e in LOG[:14]:
    print(e)
print("nones:", sum(1 for e in LOG if e[3] is None))
