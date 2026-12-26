"""Text-only Geometry contract shared by the studio and isolated assistant."""
import math
import re

TOPICS = {
    "harmonic": "Two perpendicular sines. Ratio sets frequency ratio. Each nested curve shrinks by 18% and advances phase.",
    "polygon": "Join points at a/(a+b) on each edge of an a+b sided polygon. Depth nests the result.",
    "partition": "Split the longer side in the chosen ratio. Each depth doubles the rectangles.",
    "rosette": "Circles around a center. Ratio terms plus four set petal count, capped at 24.",
    "mandala": "Ratio affects petal breadth, depth counts rings and phase accumulates by ring.",
    "vesica": "Two equal circles. 1:1 touches opposite centers. Higher ratios narrow the lens.",
    "crown": "The sum of ratio terms sets the side count. Phase advances nested polygons.",
    "orbit": "Ratio affects the chain of shrinking circles. Phase twists successive circles.",
}
LIMITS = {"depth": (1, 10), "phase": (0, 360), "weight": (1, 36)}
KEYS = {"family", "ratio", *LIMITS}


def validate(plate):
    if type(plate) is not dict or not KEYS <= plate.keys() <= KEYS | {"layer"}:
        raise ValueError("Use only the plate settings.")
    family = plate["family"]
    if type(family) is not str or family not in TOPICS:
        raise ValueError("Unknown family.")
    ratio = plate["ratio"]
    if type(ratio) is not str or not re.fullmatch(r"[1-9][0-9]?:[1-9][0-9]?", ratio):
        raise ValueError("Use a ratio like 3:2.")
    a, b = map(int, ratio.split(":"))
    if max(a, b) > 24 or math.gcd(a, b) != 1:
        raise ValueError("Use reduced ratios with terms 1 through 24.")
    for k, (low, high) in LIMITS.items():
        n = plate[k]
        if type(n) not in (float, int) or not low <= n <= high or (k == "depth" and type(n) != int):
            raise ValueError(f"{k} must be between {low} and {high}. Depth is an integer.")
    if "layer" in plate:
        layers = ["inlay", "seams", "nodes"] if family not in ("harmonic", "polygon", "partition") else []
        if family == "vesica":
            layers.extend(["lens", "crescents"])
        if plate["layer"] not in layers:
            raise ValueError("Layer unavailable for this family.")
    return plate


def variants(data, source, axis, values):
    if type(source) is not int or not 0 <= source <= len(data["previous"]):
        raise ValueError("Use 0 for current, or an existing previous option number.")
    base = data["previous"][source - 1] if source else data["plate"]
    if axis not in KEYS or not isinstance(values, str):
        raise ValueError("Use a single plate property and comma separated values.")
    changes = [x.strip() for x in values.split(",")]
    if not 1 <= len(changes) <= 4:
        raise ValueError("Propose one to four changes.")
    out = []
    for change in changes:
        if axis in LIMITS:
            change = int(change) if axis == "depth" else float(change)
        plate = {**base, axis: change}
        if plate["family"] != base["family"]:
            plate.pop("layer", None)
        if plate in out:
            raise ValueError("Each option must be different.")
        out.append(validate(plate))
    return out
