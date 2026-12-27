"""Single-use offline H3 flow. Only a server-frozen recipe and local template enter Comfy."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def graph_for(spec):
    count, loop, seed = spec["count"], spec["loop"], spec["seed"]
    if (type(count) is not int or not 2 <= count <= 5 or type(loop) is not bool
            or type(seed) is not int or not 0 <= seed < 2**31
            or spec["revision"] != "h3-flow-v1" or spec["fps"] != 24
            or spec["frames"] != 56 + (count-2)*51 + loop*46
            or spec["windows"] != [56]+[73]*(count-2)+[56]*loop):
        raise ValueError("Invalid H3 settings")
    directions = spec["transitions"]
    if (not isinstance(directions, list) or len(directions) != count-1+loop
            or any(not isinstance(t, str) or not 1 <= len(t.strip()) <= 1200 or "\0" in t for t in directions)):
        raise ValueError("Invalid motion directions")
    graph = json.loads((HERE/"flow.json").read_text())
    schedule = graph["10"]["inputs"]
    lengths = {}
    for i in range(count):
        node = str(20+i)
        graph[node] = dict(class_type="LoadImage", inputs=dict(image=f"guide{i}.png"))
        schedule[f"image_count.images.image_{i+1}"] = [node, 0]
        if i < count-1:
            schedule[f"image_count.prompt_{i+1}"] = directions[i]
            lengths[str(i+1)] = spec["windows"][i]
    if loop:
        schedule["loop_prompt"] = directions[-1]
        lengths["loop"] = 56
    else:
        del graph["18"]
        graph["16"]["inputs"]["images"] = ["15", 0]
    schedule.update(image_count=str(count), loop_all=loop, custom_lengths=True,
                    custom_lengths_json=json.dumps(lengths), **{"image_count.reanchor_junction": False})
    graph["12"]["inputs"]["noise_seed"] = seed
    return graph


def execute(spec, release, dry):
    from PIL import Image
    graph = graph_for(spec)
    for i in range(spec["count"]):
        path = Path("input")/f"guide{i}.png"
        if sha(path) != spec["hashes"][path.name]:
            raise ValueError("Guide changed")
        with Image.open(path) as image:
            if image.format != "PNG" or image.size != (512,512):
                raise ValueError("Invalid guide")
            image.verify()
    Path("graph.json").write_text(json.dumps(graph, indent=2))
    sys.path.insert(0, str(Path(release).resolve()))
    sys.argv = ["main.py", "--base-directory", str(Path.cwd()), "--offline", "--disable-auto-launch",
                "--disable-api-nodes", "--disable-metadata", "--cache-none", "--reserve-vram", "32"]
    if dry:
        sys.argv.append("--cpu")
    import main
    import execution
    loop, server, _ = main.start_comfyui()
    valid = loop.run_until_complete(execution.validate_prompt("h3", graph, None))
    if not valid[0]:
        raise ValueError(str(valid)[:1500])
    if dry:
        print("Validated H3", spec["frames"], flush=True)
        return
    worker = execution.PromptExecutor(server, cache_type=execution.CacheType.NONE,
                                      cache_args={"ram":0, "ram_inactive":0, "lru":0})
    started = time.monotonic()
    result = worker.execute(graph, "h3", {}, valid[2])
    saved = result.history_result.get("outputs", {}).get("16", {}).get("images", [])
    if not result.success or len(saved) != spec["frames"]:
        raise RuntimeError(f"H3 saved {len(saved)} frames")
    Path("timing.json").write_text(json.dumps({"seconds": round(time.monotonic()-started, 2),
                                              "comfy": Path(release).name, "graph": sha(Path("graph.json"))}))


def encode(spec):
    paths = sorted(Path("output/frames").glob("frame_*.png"))
    if len(paths) != spec["frames"]:
        raise ValueError("Missing frames")
    # The native trim puts the opening motion at the end. Start inside it.
    offset = len(paths)-21 if spec["loop"] else 0
    paths = paths[offset:]+paths[:offset]
    shutil.copyfile(paths[0], "poster.png")
    with subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "image2pipe", "-framerate", "24",
                           "-c:v", "png", "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p",
                           "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
                           "-c:v", "libx264", "-threads", "4", "-crf", "14", "-maxrate", "14M", "-bufsize", "14M",
                           "-movflags", "+faststart", "h3.mp4"], stdin=subprocess.PIPE) as proc:
        for path in paths:
            proc.stdin.write(path.read_bytes())
        proc.stdin.close()
        if proc.wait(timeout=90):
            raise RuntimeError("Video encoding failed")
    stream = json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams",
                                                  "-of","json","h3.mp4"],timeout=60))["streams"]
    if (len(stream)!=1 or stream[0]["r_frame_rate"]!="24/1" or int(stream[0]["nb_read_frames"])!=len(paths)
            or Path("h3.mp4").stat().st_size > 27*1024*1024):
        raise RuntimeError("Invalid video")
    result = dict(job=spec, revision=spec["revision"], frames=len(paths), fps=24, offset=offset,
                  hashes=dict(poster=sha(Path("poster.png")), h3=sha(Path("h3.mp4"))),
                  **json.loads(Path("timing.json").read_text()))
    Path("result.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    job = json.loads(Path("motion.json").read_text())
    if sys.argv[1] == "encode":
        encode(job)
    elif sys.argv[1] in ("check", "render"):
        execute(job, sys.argv[2], sys.argv[1] == "check")
        os._exit(0)
    else:
        raise SystemExit(2)
