"""Bound peak allocations without changing native output pixels."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image


class RenderMemoryBudgetTests(unittest.TestCase):
    def test_active_mosaics_are_shared_after_lru_eviction(self):
        from engine.render_resources import LazyMosaics
        with tempfile.TemporaryDirectory() as td:
            paths = {}
            for i in range(3):
                path = Path(td)/f'{i}.png'
                Image.new('RGB', (32,32), (i,20,30)).save(path)
                paths[str(i)] = {'abs_path': str(path)}
            maps = LazyMosaics(paths, max_bytes=32*32*4)
            retained = [maps[str(i)] for i in range(3)]
            self.assertEqual(maps.cached_bytes, 32*32*4)
            for i in range(3):
                self.assertIs(maps[str(i)], retained[i])

    def test_inactive_lod_is_not_decoded_for_a_frame(self):
        from engine.editor_nhieuchuyen.map_tiles_and_osm import render_satellite_map_frame
        class Unloaded(dict):
            def __getitem__(self, key):
                raise AssertionError(f"Inactive mosaic was decoded: {key}")
        base = Image.new('RGB', (512,512), (50,80,100))
        meta = {"zoom": 6, "tx0": 50, "ty0": 28, "lod_ids": ["late"], "sha256": "lod_lazy_frame_test"}
        late = {"zoom": 8, "tx0": 200, "ty0": 112, "t_range": [.9,1.0]}
        cfg = {"center": [107.8,16.2], "zoom": 6.2, "end_zoom": 6.2, "auto_phase_a_push": False,
               "water_specular": False, "cas_strength": 0.0}
        im = render_satellite_map_frame((64,128), base, meta, {}, cfg, .1,
                                        loaded_mosaics=Unloaded(late=None), mosaic_metas={"late":late})
        self.assertEqual(im.size, (64,128))

    def test_mosaics_are_lazy_and_evict_without_closing_active_frame(self):
        from engine.render_resources import LazyMosaics
        with tempfile.TemporaryDirectory() as td:
            paths = {}
            for i in range(3):
                path = Path(td)/f'{i}.png'
                Image.new('RGB',(32,32),(i,20,30)).save(path)
                paths[str(i)] = {"abs_path": str(path)}
            maps = LazyMosaics(paths, max_bytes=32*32*4)
            self.assertIn('0', maps)
            self.assertEqual(maps.cached_bytes, 0)
            active = maps['0']
            other = maps['1']
            self.assertLessEqual(maps.cached_bytes, 32*32*4)
            self.assertEqual(active.getpixel((0,0)), (0,20,30))
            self.assertEqual(other.getpixel((0,0)), (1,20,30))
            self.assertEqual(list(maps), ['0','1','2'])

    def test_low_memory_fullhd_uses_one_worker(self):
        from engine.render_resources import render_worker_budget
        workers, pending = render_worker_budget(1080, 1920, available_bytes=1500*1024**2, cpu_count=16)
        self.assertEqual(workers, 1)
        self.assertLessEqual(pending, 2)

    def test_fullhd_parallelism_is_bounded_even_on_large_cpu(self):
        from engine.render_resources import render_worker_budget
        workers, pending = render_worker_budget(1080, 1920, available_bytes=32*1024**3, cpu_count=32)
        self.assertLessEqual(workers, 2)
        self.assertLessEqual(pending, workers+1)

    def test_chunked_globe_drape_matches_original_sampling(self):
        from engine.editor_nhieuchuyen.map_tiles_and_osm import _drape_mosaic_on_sphere
        rng = np.random.default_rng(17)
        mosaic = Image.fromarray(rng.integers(0, 256, (512,512,3), dtype=np.uint8))
        lon = np.linspace(-150, 150, 1001)
        lat = np.linspace(-50, 50, 1001)
        a = np.full((1001,3), 50, dtype=np.float32)
        b = a.copy()
        meta = {"zoom": 1, "tx0": 0, "ty0": 0, "sha256": "test_chunk_budget"}
        _drape_mosaic_on_sphere(a, lon, lat, mosaic, meta, chunk_pixels=1001)
        _drape_mosaic_on_sphere(b, lon, lat, mosaic, meta, chunk_pixels=31)
        np.testing.assert_array_equal(a, b)
        self.assertTrue(np.any(a != 50))


if __name__ == "__main__":
    unittest.main()
