"""Run one silent, synchronized motion study inside an operator's GPU guard."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time


def run(*args, **options):
    subprocess.run(args, check=True, **options)


def encode(kind, order):
    with subprocess.Popen(["ffmpeg", "-v", "error", "-f", "image2pipe", "-framerate", "24",
                           "-i", "-", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "14",
                           "-threads", "4", kind+".mp4"], stdin=subprocess.PIPE) as process:
        for i in order:
            process.stdin.write(Path(f"{kind}{i}.png").read_bytes())
    if process.returncode:
        raise RuntimeError("Guide encoding failed")


def main():
    start = time.monotonic()
    job = json.loads(Path("motion.json").read_bytes())
    size = job["count"]
    guided = job.get("kind") == "keyframes"
    cycle = list(range(size)) + list(range(size-2, 0, -1))
    order = [cycle[((n+2)//4) % len(cycle)] for n in range(4*len(cycle)+1)]
    if guided:
        if not 1 <= size <= 5 or job["frames"] != 57:
            raise ValueError("Invalid keyframes")
        order = [round(i * 7 / max(1, size-1)) * 8 for i in range(size)]
        conditioning = []
        for i, frame in enumerate(order):
            conditioning.extend(["--image", f"guide{i}.png", str(frame), "1.0"])
        frames = 57
    else:
        encode("guide", order)
        encode("still", order)
        frames = len(order)
    root = Path("models").resolve()
    m = root / "LTX-2.5"
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", OMP_NUM_THREADS="4",
               PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", CUDA_LAUNCH_BLOCKING="1")
    if not guided:
        conditioning = ["--lora", root/"LTX-2.5-22b-IC-LoRA-Layout-To-Render/ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors", "1.0",
                        "--video-conditioning", "guide.mp4", "1.0", "--image", "guide0.png", "0", "1.0",
                        "--stage-2-ic-lora"]
    run(sys.executable, "-m", "ltx_pipelines.distilled" if guided else "ltx_pipelines.ic_lora",
        "--transformer-path", m/"diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors",
        "--text-encoder-path", m/"text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors",
        "--video-vae-path", m/"vae/ltx-2.5-video-vae-conv-bf16.safetensors",
        "--audio-vae-path", m/"vae/ltx-2.5-audio-vae-bf16.safetensors",
        "--spatial-upsampler-path", m/"latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors",
        *conditioning, "--width", "512", "--height", "512", "--num-frames", str(frames),
        "--frame-rate", "24", "--seed", str(job["seed"]), "--prompt="+job["prompt"],
        "--output-path", str(Path("raw.mp4").resolve()), env=env)
    run("ffmpeg", "-v", "error", "-i", "raw.mp4", "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264",
        "-threads", "4", "-crf", "16", "-movflags", "+faststart", "ltx.mp4")
    if not guided:
        run("ffmpeg", "-v", "error", "-i", "guide.mp4", "-i", "still.mp4", "-i", "ltx.mp4",
            "-filter_complex", "hstack=inputs=3:shortest=1", "-an", "-c:v", "libx264", "-threads", "4",
            "-crf", "16", "-movflags", "+faststart", "compare.mp4")
    run("ffmpeg", "-v", "error", "-i", "ltx.mp4", "-frames:v", "1", "poster.png")
    files = {}
    for name, width in ([("ltx",512)] if guided else [("compare",1536), ("ltx",512)]):
        path = Path(name+".mp4")
        info = subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_entries",
                                        "stream=width,height,nb_read_frames,r_frame_rate","-of","json",path])
        stream, = json.loads(info)["streams"]
        if (stream["width"],stream["height"],int(stream["nb_read_frames"]),stream["r_frame_rate"]) != (width,512,frames,"24/1"):
            raise ValueError("Unexpected clip format")
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    Path("result.json").write_text(json.dumps(dict(job=job, order=order, hashes=files,
                                                  seconds=round(time.monotonic()-start,2))))


if __name__ == "__main__":
    main()
