"""Test updates for RicksClips loop round 1 (face). Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    ("ai_clip_studio/tests/test_character_v3.py",
     '''    def test_neutral_face_has_no_brows_like_reference(self):
        """The reference face is two eyes + a mouth, no brows. In the
        neutral render, the strip where brows would sit (just above
        the eyes, below the hair chord) must contain no ink."""''',
     '''    def test_neutral_face_has_brows_like_ricksclips(self):
        """RicksClips loop round 1 (2026-11-14, Mai: full scope incl.
        character) SUPERSEDES the old browless neutral: brows are
        always drawn, short and thick -- the reference's primary
        expression carrier. The strip above the eyes must carry brow
        ink in the neutral render too."""'''),
    ("ai_clip_studio/tests/test_character_v3.py",
     """        ink_px = np.sum(np.all(np.abs(strip - np.array(INK)) < 12, axis=2))
        self.assertEqual(int(ink_px), 0,
                         f"neutral face has brow ink: {ink_px}px")""",
     """        ink_px = np.sum(np.all(np.abs(strip - np.array(INK)) < 12, axis=2))
        self.assertGreater(int(ink_px), 20,
                           "neutral face lost its brows")"""),
    ("ai_clip_studio/tests/test_testc_phase2.py",
     """    def test_brows_present_except_neutral(self):
        # The fix must clamp brows, not delete them: every expression
        # that moves the brows still shows brow ink in the brow band.
        for expr in EXPRESSIONS:
            arr, J, r = self._render_face(expr, "profile", 1)
            hx, hy = J["head"]
            dark = arr.sum(axis=2) < 400
            x0, x1 = int(hx - 0.6 * r), int(hx + 0.6 * r)
            # Band between the hairline (-0.72r) and the tallest eye
            # top (-0.341r for surprised): brows live here, nothing
            # else does (eyes stay below -0.341r, hair above -0.72r).
            y0, y1 = int(hy - 0.60 * r), int(hy - 0.38 * r)
            n = int(dark[y0:y1, x0:x1].sum())
            if expr == "neutral":
                # <=3 px is anti-aliasing noise; a real brow is 20+ px.
                self.assertLessEqual(n, 3,
                                     f"neutral grew brows ({n}px)")
            else:
                self.assertGreater(n, 5, f"{expr} lost its brows")""",
     """    def test_brows_present_in_every_expression(self):
        # RicksClips loop round 1 (2026-11-14): brows are drawn in
        # EVERY state including neutral (flat). The clamp fix must
        # keep brows, not delete them.
        for expr in EXPRESSIONS:
            arr, J, r = self._render_face(expr, "profile", 1)
            hx, hy = J["head"]
            dark = arr.sum(axis=2) < 400
            x0, x1 = int(hx - 0.6 * r), int(hx + 0.6 * r)
            # Band between the hairline (-0.72r) and the tallest eye
            # top (-0.341r for surprised): brows live here, nothing
            # else does (eyes stay below -0.341r, hair above -0.72r).
            y0, y1 = int(hy - 0.60 * r), int(hy - 0.38 * r)
            n = int(dark[y0:y1, x0:x1].sum())
            self.assertGreater(n, 5, f"{expr} lost its brows")"""),
    ("ai_clip_studio/tests/test_trait_derivation.py",
     """            # visual_profile (2026-11-13): the generic, species-neutral
            # feature contract is part of every render_traits object.
            {"description", "voice_hint", "template", "body_variant",
             "costume", "hair_style", "hat", "moustache_style",
             "glasses", "jacket_color", "height_px",
             "visual_profile"})""",
     """            # visual_profile (2026-11-13): the generic, species-neutral
            # feature contract is part of every render_traits object.
            # eye_count (RicksClips loop round 1, 2026-11-14): the
            # general one-eye face trait is part of every object.
            {"description", "voice_hint", "template", "body_variant",
             "costume", "hair_style", "hat", "moustache_style",
             "glasses", "jacket_color", "height_px", "eye_count",
             "visual_profile"})"""),
]


def main():
    touched = set()
    for rel, old, new in EDITS:
        path = BASE + rel
        text = open(path, encoding="utf-8").read()
        n = text.count(old)
        if n != 1:
            print(f"ABORT: {rel}: match count {n} for {old[:60]!r}")
            sys.exit(1)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        touched.add(path)
        print(f"OK {rel}")
    for path in sorted(touched):
        py_compile.compile(path, doraise=True)
    print("COMPILE_OK", len(touched), "files,", len(EDITS), "edits")


if __name__ == "__main__":
    main()
