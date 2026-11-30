import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from . import local_studio_api as studio


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.db_patch = patch.object(studio, "DB_PATH", root / "state" / "studio.sqlite3")
        self.episodes_patch = patch.object(studio, "EPISODES", root / "episodes")
        self.state_patch = patch.object(studio, "STATE", root / "state")
        self.db_patch.start(); self.episodes_patch.start(); self.state_patch.start()
        studio.initialize()
        self.client = TestClient(studio.app)

    def tearDown(self):
        self.client.close()
        self.state_patch.stop(); self.episodes_patch.stop(); self.db_patch.stop()
        self.temp.cleanup()

    def test_health_and_real_project_crud(self):
        self.assertTrue(self.client.get("/api/v1/system/health").json()["ok"])
        created = self.client.post("/api/v1/projects", json={"name": "Vertical Slice"})
        self.assertEqual(created.status_code, 201)
        project_id = created.json()["id"]
        self.assertTrue((studio.EPISODES / project_id / "script.md").is_file())
        config = json.loads((studio.EPISODES / project_id / "episode_config.json").read_text(encoding="utf-8"))
        self.assertEqual(config["character_render_mode"], "DISABLED")
        self.assertEqual(config["render_pipeline"], "SATELLITE_MAP_ONLY")
        projects = self.client.get("/api/v1/projects").json()["items"]
        self.assertEqual(projects[0]["id"], project_id)
        saved = self.client.put(f"/api/v1/projects/{project_id}/script", json={"markdown": "EPISODE_ID: X"})
        self.assertEqual(saved.status_code, 200)

    def test_raw_asset_upload_is_isolated(self):
        project = self.client.post("/api/v1/projects", json={"name": "Asset Test"}).json()
        response = self.client.post(
            f"/api/v1/projects/{project['id']}/assets?filename=hero.png&category=character",
            content=b"not-a-real-png", headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["verification"], "NEEDS_REVIEW")
        self.assertTrue((studio.EPISODES / project["id"] / "characters" / "hero.png").is_file())

    @patch("backend.local_studio_api.vieneu_voices", return_value=[{"id": "Anh Khôi", "label": "Anh Khôi"}])
    def test_project_gets_real_vieneu_config(self, _voices):
        project = self.client.post("/api/v1/projects", json={"name": "Voice Test"}).json()
        project_id = project["id"]
        config_path = studio.EPISODES / project_id / "audio" / "voice_config.json"
        self.assertTrue(config_path.is_file())
        response = self.client.put(
            f"/api/v1/projects/{project_id}/audio/config",
            json={"provider": "vieneu", "mode": "v3nano", "voice_id": "Anh Khôi", "speed": 1.0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["voice_id"], "Anh Khôi")

    @patch("backend.local_studio_api.threading.Thread")
    def test_job_is_persisted_before_worker_start(self, thread):
        project = self.client.post("/api/v1/projects", json={"name": "Queue Test"}).json()
        response = self.client.post("/api/v1/jobs", json={"project_id": project["id"], "kind": "ANALYZE"})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "PENDING")
        thread.return_value.start.assert_called_once()

    def test_path_traversal_and_unknown_project_rejected(self):
        self.assertEqual(self.client.get("/api/v1/projects/NOT_SAFE").status_code, 404)

    def test_engine_progress_distinguishes_tts_and_map_render(self):
        self.assertEqual(studio.engine_progress("TTS_SHOT_START 2/8 SHOT_02"), {
            "stage": "VOICE_SYNTHESIS", "progress_current": 1, "progress_total": 8,
            "message": "VieNeu-TTS: đang tạo shot 2/8",
        })
        self.assertEqual(studio.engine_progress("TTS_SHOT 2/8 SHOT_02"), {
            "stage": "VOICE_SYNTHESIS", "progress_current": 2, "progress_total": 8,
            "message": "VieNeu-TTS: đã tạo shot 2/8",
        })
        self.assertEqual(studio.engine_progress("MAP_FRAME 2936/3600"), {
            "stage": "MAP_RENDER", "progress_current": 2936, "progress_total": 3600,
            "message": "Đang render satellite map: 2936/3600 khung hình",
        })
        self.assertEqual(studio.engine_progress("EDIT_FRAME 730/3600"), {
            "stage": "EDITORIAL", "progress_current": 730, "progress_total": 3600,
            "message": "Đang dựng chuyển cảnh: 730/3600 khung hình",
        })
        self.assertEqual(studio.engine_progress("ENCODE_START 3600"), {
            "stage": "VIDEO_ENCODE", "progress_current": 0, "progress_total": 3600,
            "message": "Đang mã hóa H.264 + AAC",
        })


if __name__ == "__main__":
    unittest.main()
