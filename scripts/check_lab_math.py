"""Compare adapted mathematics with isolated historical reference functions."""
import ast
import math
from pathlib import Path
import sys
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[1] / 'comfyui-local'))
from lab_nodes import threshold_clamp, perlin_field, make_noise


def load_function(path, name):
    module = ast.parse(path.read_text(encoding='utf-8'))
    function = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == name)
    namespace = {'torch': torch, 'math': math}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), namespace)
    return namespace[name]


reference = ROOT.parents[1] / 'reference/invokeai-2.2.5'
old_clamp = load_function(reference / 'ldm/models/diffusion/ksampler.py', 'cfg_apply_threshold')
old_perlin = load_function(reference / 'ldm/util.py', 'rand_perlin_2d')
for threshold in [0, 1, 2, 5, 20, 100]:
    for scale in [0.2, 1, 8]:
        value = torch.randn((1, 4, 8, 8), generator=torch.Generator().manual_seed(14)) * scale
        assert torch.equal(old_clamp(value, threshold), threshold_clamp(value, threshold))
for size in [64, 96]:
    torch.manual_seed(42)
    historical = old_perlin((size, size), (8, 8), 'cpu')
    modern = perlin_field(size, size, 8, torch.Generator().manual_seed(42))
    assert torch.allclose(historical, modern, atol=2e-5), (historical - modern).abs().max()
shape = (1, 4, 96, 96)
base = make_noise(shape, 42, 'perlin', 0, False)
assert torch.equal(base, torch.randn(shape, generator=torch.Generator().manual_seed(42)))
for kind in ['perlin', 'coarse', 'stripes']:
    for mix in [0, 0.5, 1]:
        noise = make_noise(shape, 42, kind, mix, True)
        assert torch.isfinite(noise).all()
        assert torch.equal(noise, make_noise(shape, 42, kind, mix, True))
        if mix:
            assert torch.allclose(noise.std(dim=(-2, -1)), torch.ones((1, 4)), atol=1e-5)
print('Historical clamp matches 18 cases; Perlin matches two reference sizes; seeded noise and normalized mixtures checked')
