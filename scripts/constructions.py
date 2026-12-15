"""Editable compass drawings. Coordinates are fractions of the source canvas."""
import json
import math
import re

from PIL import Image, ImageDraw, ImageFilter, PngImagePlugin

INKS = {"gold": "#ffe39b", "chalk": "#fffaf0", "jade": "#97ffd1", "carbon": "#211e18"}


def number(value, low, high):
    if type(value) not in (float, int) or not low <= value <= high:
        raise ValueError("Drawing coordinate out of range")
    return value


def valid_ink(ink):
    return isinstance(ink, str) and (ink in INKS or re.fullmatch("#[0-9a-fA-F]{6}", ink))


def validate(layers):
    if not isinstance(layers, list) or not 1 <= len(layers) <= 6:
        raise ValueError("Choose one to six figures")
    result = []
    for d in layers:
        if not isinstance(d, dict) or d["kind"] not in ("polygon", "star", "circle", "path"):
            raise ValueError("Unknown figure")
        if not valid_ink(d["ink"]) or type(d["sides"]) != int:
            raise ValueError("Invalid ink or order")
        layer = dict(kind=d["kind"], ink=d["ink"], sides=number(d["sides"], 3, 24),
                     x=number(d["x"], 0, 1), y=number(d["y"], 0, 1),
                     radius=number(d["radius"], .04, 1), turn=number(d["turn"], -180, 180),
                     weight=number(d["weight"], .5, 6), opacity=number(d["opacity"], .1, 1))
        if "palette" in d:
            palette = d["palette"]
            if (not isinstance(palette, list) or len(palette) != 5
                    or not all(valid_ink(v) and v.startswith("#") for v in palette)):
                raise ValueError("Expected five ink colors")
            layer["palette"] = palette
        if d["kind"] == "path":
            points = d["points"]
            if not isinstance(points, list) or not 2 <= len(points) <= 256:
                raise ValueError("Draw a longer path")
            layer["points"] = [[number(x, -1, 1), number(y, -1, 1)] for x, y in points]
        result.append(layer)
    return result


def series(layers, index, axis, inks=None):
    layers = validate(layers)
    if type(index) != int or not 0 <= index < len(layers):
        raise ValueError("Select a figure")
    d = layers[index]
    if axis == "ink":
        if (not isinstance(inks, list) or len(inks) != 8 or not all(map(valid_ink, inks))
                or inks[0] != d["ink"] or len({INKS.get(v, v).lower() for v in inks}) != 8):
            raise ValueError("Choose eight distinct inks starting with the current ink")
        values = inks
    elif axis == "sides" and d["kind"] in ("polygon", "star"):
        values = [d["sides"]] + sorted(set(range(3, 25)) - {d["sides"]},
                                       key=lambda n: (abs(n-d["sides"]), -n))[:7]
    elif axis == "turn" and d["kind"] != "circle":
        period = 360 / (1 if d["kind"] == "path" else d["sides"])
        values = [d["turn"]] + [round((d["turn"] + period*i/8 + 180) % 360 - 180, 5) for i in range(1, 8)]
    elif axis == "radius":
        r = d["radius"]
        step = max(.02, r * .12)
        values = [r] + [round(r + sign*i*step, 5) for i in range(1, 9)
                        for sign in (1, -1) if .04 <= r + sign*i*step <= 1][:7]
    else:
        raise ValueError("Choose a compatible variation")
    return [(v, layers[:index] + [{**d, axis: v}] + layers[index+1:]) for v in values]


def vertices(d):
    if d["kind"] == "path":
        yield from d["points"]
        return
    star = d["kind"] == "star"
    count = 360 if d["kind"] == "circle" else d["sides"] * (2 if star else 1)
    for i in range(count + 1):
        a = math.tau * i/count
        r = .46 if star and i % 2 else 1
        yield r*math.sin(a), -r*math.cos(a)


def render(source, layers):
    image = source.convert("RGB")
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    w, h = image.size
    scale = min(w, h)
    for d in layers:
        a = math.radians(d["turn"])
        c, s = math.cos(a), math.sin(a)
        r = scale*d["radius"]
        points = [(round(2*(w*d["x"] + r*(x*c-y*s))), round(2*(h*d["y"] + r*(x*s+y*c))))
                  for x, y in vertices(d)]
        mask = Image.new("L", (2*w, 2*h))
        ImageDraw.Draw(mask).line(points, round(255*d["opacity"]),
                                  width=max(1, round(2*scale*d["weight"]/768)), joint="curve")
        mask = mask.resize(image.size, Image.Resampling.LANCZOS)
        shadow = mask.filter(ImageFilter.GaussianBlur(max(.8, scale/550)))
        image.paste("#160e04", (0, 0, w, h), shadow)
        image.paste(INKS.get(d["ink"], d["ink"]), (0, 0, w, h), mask)
    return image


def save(image, target, record):
    info = PngImagePlugin.PngInfo()
    info.add_text("construction", json.dumps(record))
    image.save(target, pnginfo=info)
