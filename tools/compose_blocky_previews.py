"""Compose 4-view Workbench previews into one turntable sheet per asset (+ a kit overview)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

PREV = Path(__file__).resolve().parents[1] / "assets" / "3d" / "previews"


def compose(asset_id: str) -> Path | None:
    views = [PREV / f"{asset_id}_v{k}.png" for k in range(4)]
    if not all(v.is_file() for v in views):
        return None
    tiles = [Image.open(v).convert("RGB").resize((384, 384)) for v in views]
    out = Image.new("RGB", (768, 768))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2) * 384, (i // 2) * 384))
    ImageDraw.Draw(out).text((8, 8), asset_id, fill=(255, 255, 0))
    dst = PREV / f"{asset_id}_turntable.png"
    out.save(dst)
    for v in views:
        v.unlink()
    return dst


def overview(ids: list[str], dst: Path) -> Path:
    tiles = []
    for a in ids:
        p = PREV / f"{a}_turntable.png"
        if p.is_file():
            im = Image.open(p).convert("RGB").resize((320, 320))
            ImageDraw.Draw(im).rectangle((0, 0, 320, 16), fill=(0, 0, 0))
            ImageDraw.Draw(im).text((4, 2), a.replace("vebay_", ""), fill=(255, 230, 90))
            tiles.append(im)
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new("RGB", (cols * 320, rows * 320), (20, 20, 20))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % cols) * 320, (i // cols) * 320))
    out.save(dst, quality=88)
    return dst


if __name__ == "__main__":
    import json
    man = json.loads((PREV.parent / "blocky_kit_manifest.json").read_text(encoding="utf-8"))
    ids = [m["asset_id"] for m in man]
    for a in ids:
        compose(a)
    dst = Path(sys.argv[1]) if len(sys.argv) > 1 else PREV / "blocky_kit_overview.jpg"
    print(overview(ids, dst))
