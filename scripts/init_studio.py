"""Build a first field from procedural geometry, without models or personal media."""
import json
from PIL import Image

import printroom
from sweep import LIBRARY, save_json, sha256


def initialize():
    catalog = LIBRARY / "field-guide/catalog.js"
    target = LIBRARY / "runs/fields/starter"
    if catalog.exists() or target.exists() or any((LIBRARY / "runs/fields").glob("*/field.json")):
        raise SystemExit("Existing library detected. Use a fresh checkout for a starter library.")
    catalog.parent.mkdir(parents=True, exist_ok=True)
    rows = plates(target)
    with catalog.open("x", encoding="utf-8") as file:
        file.write("const studies=" + json.dumps({"starter":rows}))
    print(f"Created {len(rows)} geometry studies in {LIBRARY}")


def plates(target):
    (target / "images").mkdir(parents=True)
    (target / "metadata").mkdir()
    rows = []
    for family in ("crown", "orbit"):
        for ratio in ("3:2", "5:3", "5:4"):
            plate = dict(family=family, ratio=ratio, phase=51, weight=6, depth=3)
            settings = printroom.validate(dict(plate=plate, region="plate", finish="relief"))
            image = printroom.render(Image.new("RGB", (768, 768)), settings)
            name = f"{len(rows):03d}"
            base = "../runs/fields/"+target.name
            item = dict(file=f"{base}/images/{name}.png", thumb=f"{base}/images/{name}.jpg",
                        meta=f"{base}/metadata/{name}.json", plate=plate, starter=True,
                        imported=True, model="Procedural geometry · CPU",
                        params=dict(width=768, height=768), branchDefaults=dict(
                            seed=20261115, steps=24, sampler_name="euler", scheduler="normal", cfg=5),
                        prompt="An antique astronomical instrument, engraved brass and turquoise enamel, dark slate")
            receipt = dict(version=1, kind="geometry", settings=settings)
            output = target / f"images/{name}.png"
            output.write_bytes(printroom.encode(image, receipt))
            item["hash"] = sha256(output)
            image.thumbnail((320,320))
            image.save(output.with_suffix(".jpg"), quality=94)
            save_json(target / f"metadata/{name}.json", dict(receipt, asset=item))
            rows.append(item)
    return rows


if __name__ == "__main__":
    initialize()
