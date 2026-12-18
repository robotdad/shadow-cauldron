"""Optional trusted worker entry point for the pinned 4.6 dev pipeline on a BF16 GPU."""
import hashlib
import json
from pathlib import Path
import socket
import sys
import time

from accelerate import init_empty_weights
from PIL import Image
import torch
from ideogram4 import Ideogram4_6Pipeline, Ideogram4_6PipelineConfig, PRESETS_4_6
import ideogram4.pipeline_ideogram4_6 as native


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bf16_transformer(transformer_config, state_dict, device, dtype):
    # Avoid a second full allocation of randomly initialized float32 weights.
    state = native._fuse_diffusers_attention_keys(state_dict)
    with init_empty_weights(include_buffers=False):
        model = native.Ideogram4_6Transformer(transformer_config)
    freq = model.rotary_emb.inv_freq.clone()
    model.load_state_dict(state, strict=True, assign=True)
    model.to(device=device, dtype=dtype)
    model.rotary_emb.inv_freq = freq.to(device)
    return model.eval()


def main():
    torch.set_num_threads(4)
    torch.set_grad_enabled(False)
    native._build_transformer = bf16_transformer
    config = Ideogram4_6PipelineConfig()
    config.weights_repo = str(Path("weights").resolve())
    pipe = Ideogram4_6Pipeline.from_pretrained(config=config, device="cuda", dtype=torch.bfloat16)
    preset = PRESETS_4_6["V4_6_TURBO_12"]
    jobs = json.loads(Path("jobs.json").read_bytes())
    out = Path("work")
    for key in sys.argv[1:]:
        if Path("STOP").exists():
            break
        job = jobs[key]
        sources = [out / f for f in job["references"]]
        refs = [Image.open(f).convert("RGB") for f in sources]
        png = out / (key + ".png")
        receipt = out / (key + ".json")
        if png.exists() or receipt.exists():
            raise FileExistsError(key)
        tick = time.monotonic()
        result = pipe(job["caption"], reference_images=[refs], num_steps=preset.num_steps,
                      mu=preset.mu, std=preset.std, alpha=preset.alpha, seed=job["seed"], snapback=True)[0]
        result.convert("RGB").save(png)
        data = dict(job=job, model="ideogram-ai/Ideogram-4.6-dev",
                    revision="3293483fef40536b15b2edbb9696ecb870432493",
                    code="8d4685de27e2ba222dee8c757842c923f4cbb67d", precision="bf16",
                    seed=job["seed"], preset="V4_6_TURBO_12", snapback=True,
                    host=socket.gethostname(), sources=list(map(sha, sources)), sha256=sha(png),
                    seconds=round(time.monotonic()-tick, 2), peakGB=round(torch.cuda.max_memory_allocated()/1e9, 2))
        temp = receipt.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2))
        temp.replace(receipt)
        print("Delivered batch cell", key, data["seconds"], flush=True)


if __name__ == "__main__":
    main()
