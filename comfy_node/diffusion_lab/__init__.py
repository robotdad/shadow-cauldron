"""Allowlisted ComfyUI entry point for a separately installed Shadow Cauldron."""
import importlib.util
import os
from pathlib import Path

source = Path(os.environ["SHADOW_STUDIO"]) / "scripts" / "lab_nodes.py"
spec = importlib.util.spec_from_file_location("diffusion_lab_nodes", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
comfy_entrypoint = module.comfy_entrypoint
