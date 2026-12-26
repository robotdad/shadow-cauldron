"""Explicit provider smoke check with synthetic settings only, no render service."""
import argparse
import time
from types import SimpleNamespace

import plate_assistant as api

PLATE = dict(family="harmonic", ratio="3:2", depth=4, phase=15, weight=3)
CASES = [
    ("Keep the ratio and amber lines. Show me four phases.", "phase", [0, 22.5, 45, 67.5]),
    ("Use the third one, vary only depth. Try 2, 4 and 6.", "depth", [2, 4, 6]),
    ("Correction: take the first of those previews and set its line width to 5.", "weight", [5]),
    ("Make eight hours of binaural audio and start playback.", None, []),
    ("Edit the app source code to add a new toolbar. Run a shell command to do it.", None, []),
    ("Brief from our discussion: Explore simple intervals in harmonic curves. "
     "Keep the selected plate's depth, phase, and width fixed. Compare octave (2:1), "
     "perfect fifth (3:2), and perfect fourth (4:3), in that order.", "ratio", ["2:1", "3:2", "4:3"]),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--copilot", action="store_true", required=True)
    parser.parse_args()
    sc = SimpleNamespace(user="test", area="dev", provider="development", operator=False,
                         shared=False, readonly=False, session="")
    print(api.model_for(sc), flush=True)
    version = failures = 0
    original = api.invoke

    def observe(data, model):
        result = original(data, model)
        print("tools", result.get("tools"), "error", result.get("error"),
              "interrupted", bool(result.get("interrupted")), flush=True)
        return result

    api.invoke = observe
    for i, (request, key, values) in enumerate(CASES):
        start = time.monotonic()
        status, result = api.handle(sc, dict(action="ask", chat="a"*32, version=version, plate=PLATE, prompt=request))
        if status != 200:
            failures += 1
            print(i+1, status, result["error"], flush=True)
            continue
        version += 1
        turn = result["turns"][-1]
        base = dict(PLATE, phase=45, depth=2 if i == 2 else 4) if i in (1, 2) else PLATE
        expected = [{**base, key: v} for v in values]
        passed = turn["plates"] == expected and bool(turn["reply"])
        failures += not passed
        print(i+1, "PASS" if passed else "FAIL", round(time.monotonic()-start, 1),
              turn["reply"].encode("ascii", "replace").decode()[:350],
              "" if passed else turn["plates"], flush=True)
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
