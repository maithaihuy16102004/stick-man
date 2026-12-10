import unittest

from pipeline.openrouter_video_reviewer import free_review_model


class FreeModelPolicyTest(unittest.TestCase):
    def test_defaults_to_free_router(self):
        self.assertEqual(free_review_model(None), "openrouter/free")

    def test_rejects_paid_model(self):
        with self.assertRaises(ValueError):
            free_review_model("openai/gpt-4o")

    def test_accepts_free_variant(self):
        self.assertEqual(free_review_model("provider/model:free"), "provider/model:free")
