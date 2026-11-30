"""Build an episode-local sourced map_data.json from the CC0 Minard dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SOURCE_URL = "https://github.com/stdlib-js/datasets-minard-napoleons-march"
CITATION = "Charles Joseph Minard, Tableaux graphiques et cartes figuratives (1869)"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_record(episode: Path, relative: str, source_id: str) -> dict:
    path = episode / relative
    if not path.is_file():
        raise FileNotFoundError(path)
    return {
        "id": source_id, "path": relative, "sha256": sha256(path),
        "source_url": SOURCE_URL, "license": "CC0-1.0 / ODC PDDL-1.0",
        "citation": CITATION,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    args = parser.parse_args()
    episode = args.episode.resolve()
    army_path = episode / "assets" / "minard" / "army.json"
    cities_path = episode / "assets" / "minard" / "cities.json"
    temperature_path = episode / "assets" / "minard" / "temperature.json"
    army = json.loads(army_path.read_text(encoding="utf-8"))
    cities = json.loads(cities_path.read_text(encoding="utf-8"))
    temperatures = json.loads(temperature_path.read_text(encoding="utf-8"))
    advance = [row for row in army if row["division"] == 1 and row["direction"] == "A"]
    retreat = [row for row in army if row["division"] == 1 and row["direction"] == "R"]
    city_by_name = {row["city"]: row for row in cities}
    coldest = min(temperatures, key=lambda row: row["temp"])
    cold_celsius = float(coldest["temp"]) * 1.25
    map_shots = [f"SHOT_{index:02d}" for index in range(2, 9)]

    data = {
        "schema": "vebay.map-data.v1",
        "sources": [
            source_record(episode, "assets/minard/army.json", "minard_army"),
            source_record(episode, "assets/minard/cities.json", "minard_cities"),
            source_record(episode, "assets/minard/temperature.json", "minard_temperature"),
        ],
        # Episode-owned camera framing.  These crops keep the Minard route
        # large enough to read on a narrow 9:16 canvas without stretching the
        # NASA raster or moving any historical coordinates.
        "shot_overrides": {
            "SHOT_01": {
                "projection": "globe",
                "center_lon": 37.6173,
                "center_lat": 55.7558,
                "globe_radius_start": .46,
                "globe_radius_end": 1.08,
                "globe_to_map_start": .82,
                "framing_start": {"lon_min": 22.5, "lon_max": 39.5,
                                  "lat_min": 39.9, "lat_max": 70.1},
                "framing_end": {"lon_min": 22.5, "lon_max": 39.5,
                                "lat_min": 39.9, "lat_max": 70.1},
            },
            "SHOT_02": {
                "projection": "equirectangular",
                "framing_end": {"lon_min": 22.5, "lon_max": 39.5,
                                "lat_min": 39.9, "lat_max": 70.1},
            },
            "SHOT_03": {
                "projection": "equirectangular",
                "framing_start": {"lon_min": 22.5, "lon_max": 39.5,
                                  "lat_min": 39.9, "lat_max": 70.1},
                "framing_end": {"lon_min": 25.0, "lon_max": 39.0,
                                "lat_min": 42.6, "lat_max": 67.4},
            },
            "SHOT_04": {
                "projection": "equirectangular",
            },
            "SHOT_05": {
                "projection": "equirectangular",
            },
            "SHOT_06": {
                "projection": "equirectangular",
                "framing_end": {"lon_min": 26.0, "lon_max": 39.5,
                                "lat_min": 43.0, "lat_max": 67.0},
            },
            "SHOT_07": {
                "projection": "equirectangular",
                "framing_start": {"lon_min": 26.0, "lon_max": 39.5,
                                  "lat_min": 43.0, "lat_max": 67.0},
                "framing_end": {"lon_min": 22.5, "lon_max": 39.5,
                                "lat_min": 39.9, "lat_max": 70.1},
            },
            "SHOT_08": {
                "projection": "equirectangular",
                "framing_start": {"lon_min": 29.0, "lon_max": 44.0,
                                  "lat_min": 43.0, "lat_max": 69.7},
                "framing_end": {"lon_min": 10.0, "lon_max": 65.0,
                                "lat_min": -7.8, "lat_max": 90.0},
            },
        },
        "layers": {
            "routes": [
                {
                    "id": "minard_advance_division_1", "fact_status": "historical",
                    "source_id": "minard_army", "type": "advance",
                    "points": [[row["lon"], row["lat"]] for row in advance],
                    "width_values": [row["size"] for row in advance],
                    "width_min_ratio": .004, "width_max_ratio": .022,
                    "color": [244, 177, 65], "untraveled_alpha": 38,
                    "smooth": True, "smooth_samples": 8, "head_marker": True,
                    "reveal_shot": "SHOT_02", "reveal_start": .08, "reveal_end": .88,
                    "visible_shots": map_shots,
                    "shot_styles": {
                        "SHOT_06": {"color": [116, 130, 145], "untraveled_alpha": 18,
                                    "head_marker": False},
                        "SHOT_07": {"color": [91, 109, 128], "untraveled_alpha": 16,
                                    "head_marker": False},
                    },
                },
                {
                    "id": "minard_retreat_division_1", "fact_status": "historical",
                    "source_id": "minard_army", "type": "retreat",
                    "points": [[row["lon"], row["lat"]] for row in retreat],
                    "width_values": [row["size"] for row in retreat],
                    "width_min_ratio": .0035, "width_max_ratio": .014,
                    "color": [91, 211, 244], "untraveled_alpha": 32,
                    "smooth": True, "smooth_samples": 8, "head_marker": True,
                    "reveal_shot": "SHOT_06", "reveal_start": .10, "reveal_end": .86,
                    "visible_shots": ["SHOT_06", "SHOT_07", "SHOT_08"],
                },
            ],
            "military_assets": [
                {
                    "id": "french_army_advance", "kind": "troops",
                    "fact_status": "historical", "source_id": "minard_army",
                    "path": [[row["lon"], row["lat"]] for row in advance],
                    "color": [255, 221, 116], "size": 28, "lod": "far",
                    "reveal_shot": "SHOT_02", "reveal_start": .08, "reveal_end": .88,
                    "visible_shots": ["SHOT_02", "SHOT_03"],
                },
                {
                    "id": "french_army_retreat", "kind": "troops",
                    "fact_status": "historical", "source_id": "minard_army",
                    "path": [[row["lon"], row["lat"]] for row in retreat],
                    "color": [166, 232, 255], "size": 25, "lod": "far",
                    "reveal_shot": "SHOT_06", "reveal_start": .10, "reveal_end": .86,
                    "visible_shots": ["SHOT_06", "SHOT_07"],
                },
            ],
            "events": [
                {
                    "id": "moscow_pulse", "lon": 37.6, "lat": 55.8,
                    "fact_status": "historical", "source_id": "minard_cities",
                    "event_shot": "SHOT_01", "start": .12, "end": .45,
                    "visible_shots": ["SHOT_01"], "color": [255, 198, 52],
                    "radius": .032, "rings": 4, "pulse_cycles": 3.2,
                },
                {
                    "id": "supply_warning_witebsk", "lon": 30.2, "lat": 55.3,
                    "fact_status": "historical", "source_id": "minard_cities",
                    "event_shot": "SHOT_03", "start": .18, "end": .48,
                    "visible_shots": ["SHOT_03"], "color": [255, 92, 72],
                    "radius": .024, "rings": 3, "pulse_cycles": 2.6,
                },
                {
                    "id": "supply_warning_smolensk", "lon": 32.0, "lat": 54.8,
                    "fact_status": "historical", "source_id": "minard_cities",
                    "event_shot": "SHOT_03", "start": .42, "end": .72,
                    "visible_shots": ["SHOT_03"], "color": [255, 92, 72],
                    "radius": .024, "rings": 3, "pulse_cycles": 2.2,
                },
            ],
            "markers": [
                {
                    "id": "minard_kowno", "label": "Kowno",
                    "lon": city_by_name["Kowno"]["lon"], "lat": city_by_name["Kowno"]["lat"],
                    "fact_status": "historical", "source_id": "minard_cities",
                    "visible_shots": ["SHOT_02", "SHOT_08"], "color": [244, 177, 65],
                },
                {
                    "id": "minard_smolensk", "label": "Smolensk",
                    "lon": city_by_name["Smolensk"]["lon"], "lat": city_by_name["Smolensk"]["lat"],
                    "fact_status": "historical", "source_id": "minard_cities",
                    "visible_shots": ["SHOT_02", "SHOT_03", "SHOT_06", "SHOT_08"],
                    "color": [255, 208, 94],
                },
                {
                    "id": "minard_moscow", "label": "Moscow",
                    "lon": city_by_name["Moscou"]["lon"], "lat": city_by_name["Moscou"]["lat"],
                    "fact_status": "historical", "source_id": "minard_cities",
                    "visible_shots": ["SHOT_02", "SHOT_03", "SHOT_04", "SHOT_05", "SHOT_06", "SHOT_08"],
                    "color": [255, 206, 66],
                },
                {
                    "id": "minard_coldest", "label": f"{cold_celsius:g}°C · {coldest['date']}",
                    "lon": coldest["lon"], "lat": 54.3,
                    "fact_status": "historical", "source_id": "minard_temperature",
                    "visible_shots": ["SHOT_07", "SHOT_08"], "color": [114, 220, 255],
                },
            ],
        },
        "shot_effects": {
            "SHOT_03": {"cold_grade": .12, "animate_cold": True},
            "SHOT_06": {"cold_grade": .52, "animate_cold": True, "snow_particles": 70},
            "SHOT_07": {"cold_grade": .78, "animate_cold": False,
                        "snow_particles": 180, "snow_drift": .18},
            "SHOT_08": {"cold_grade": .30, "animate_cold": False},
        },
        "omissions": [{
            "motion": "boundary_reveal",
            "reason": "No verified 1812 border dataset supplied; modern Natural Earth borders must not be presented as 1812.",
        }],
    }
    target = episode / "map_data.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
