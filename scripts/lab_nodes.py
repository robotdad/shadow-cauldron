"""Local experiment-only Comfy node. No downloads or persistent tensor caches.

Threshold warmup/clamp and Perlin mixing adapt InvokeAI v2.2.5 (MIT).
See notes/threshold-perlin-reference.md and THIRD-PARTY-NOTICES.txt.
"""

import math
import torch
import torch.nn.functional as F

import comfy.sample
import comfy.samplers
import comfy.model_management
import latent_preview
from comfy_api.latest import ComfyExtension, io


def threshold_clamp(value, threshold):
    if threshold <= 0:
        return value
    low, high = value.min().item(), value.max().item()
    if high < threshold and low > -threshold:
        return value
    if high > threshold:
        high = min(max(1, 0.7 * high), threshold)
    if low < -threshold:
        low = max(min(-1, 0.7 * low), -threshold)
    return value.clamp(min=low, max=high)


def perlin_field(height, width, cells, generator):
    angles = torch.rand((cells + 1, cells + 1), generator=generator) * (2 * math.pi)
    gradients = torch.stack((angles.cos(), angles.sin()), dim=-1)
    y = torch.arange(height, dtype=torch.float32) * cells / height
    x = torch.arange(width, dtype=torch.float32) * cells / width
    gy, gx = torch.meshgrid(y, x, indexing='ij')
    iy, ix = gy.long(), gx.long()
    fy, fx = gy - iy, gx - ix
    def dot(dy, dx):
        g = gradients[iy + dy, ix + dx]
        return g[..., 0] * (fy - dy) + g[..., 1] * (fx - dx)
    sy, sx = 6 * fy**5 - 15 * fy**4 + 10 * fy**3, 6 * fx**5 - 15 * fx**4 + 10 * fx**3
    return math.sqrt(2) * torch.lerp(torch.lerp(dot(0, 0), dot(1, 0), sy),
                                    torch.lerp(dot(0, 1), dot(1, 1), sy), sx)


def make_noise(shape, seed, kind, mix, normalize):
    generator = torch.Generator(device='cpu').manual_seed(seed)
    gaussian = torch.randn(shape, generator=generator, device='cpu')
    if mix == 0:
        return gaussian
    height, width = shape[-2:]
    if kind == 'perlin':
        structured = torch.stack([perlin_field(height, width, 8, generator)
                                  for _ in range(shape[0] * shape[1])]).reshape(shape)
    elif kind == 'coarse':
        structured = F.interpolate(torch.randn((*shape[:2], 8, 8), generator=generator),
                                   size=(height, width), mode='bicubic', align_corners=False)
    else:
        # Oriented random bands retain independent channel values.
        structured = F.interpolate(torch.randn((*shape[:2], 1, 8), generator=generator),
                                   size=(height, width), mode='bilinear', align_corners=False)
    if normalize:
        structured = (structured - structured.mean(dim=(-2, -1), keepdim=True)) / structured.std(dim=(-2, -1), keepdim=True).clamp_min(1e-6)
    noise = (1 - mix) * gaussian + mix * structured
    if normalize:
        noise = (noise - noise.mean(dim=(-2, -1), keepdim=True)) / noise.std(dim=(-2, -1), keepdim=True).clamp_min(1e-6)
    return noise


def geometry_noise(native, plate, mix):
    """Introduce a standardized spatial signal without changing the seed stream."""
    if mix == 0:
        return native
    if plate is None:
        raise ValueError("Geometry requires a plate")
    spatial = F.interpolate(plate[:1,:,:,:1].permute(0,3,1,2).to(native),
                            size=native.shape[-2:], mode="area")
    def standard(t):
        return (t-t.mean(dim=(-2,-1),keepdim=True))/t.std(dim=(-2,-1),keepdim=True).clamp_min(1e-6)
    if spatial.std().item()<1e-6:
        raise ValueError("Geometry has no spatial contrast")
    signal=standard(spatial)
    return standard((1-mix)*native+mix*signal)


class LabStudySampler(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id='LabStudySampler', display_name='Diffusion Lab Sampler',
            category='experiments', inputs=[io.Model.Input('model'),
            io.Conditioning.Input('positive'), io.Conditioning.Input('negative'),
            io.Latent.Input('latent_image'),
            io.Int.Input('seed', default=20261115, min=0, max=0xffffffffffffffff),
            io.Int.Input('steps', default=24, min=1, max=1000),
            io.Float.Input('cfg', default=6, min=0, max=100),
            io.Combo.Input('sampler_name', options=comfy.samplers.SAMPLER_NAMES),
            io.Combo.Input('scheduler', options=comfy.samplers.SCHEDULER_NAMES),
            io.Combo.Input('noise_kind', options=['perlin', 'coarse', 'stripes', 'geometry']),
            io.Float.Input('mix', default=0, min=0, max=1),
            io.Boolean.Input('normalize', default=False),
            io.Float.Input('threshold', default=0, min=0, max=100),
            io.Image.Input('plate', optional=True)],
            outputs=[io.Latent.Output(), io.Image.Output(display_name='noise preview')])

    @classmethod
    def execute(cls, model, positive, negative, latent_image, seed, steps, cfg,
                sampler_name, scheduler, noise_kind, mix, normalize, threshold, plate=None):
        if threshold > 0:
            model = model.clone()
            warmup_max = max(0.8 * steps, steps - 10)
            counter = [max(warmup_max / 10, 1)]
            def post_cfg(args):
                current = threshold
                if counter[0] < warmup_max:
                    current = max(1, 1 + (threshold - 1) * counter[0] / warmup_max)
                    counter[0] += 1
                return threshold_clamp(args['denoised'], min(current, threshold))
            model.set_model_sampler_post_cfg_function(post_cfg)
        # Native prepare_noise seeds CPU/CUDA RNG as well as constructing the field.
        native_noise = comfy.sample.prepare_noise(latent_image['samples'], seed)
        if noise_kind == 'geometry':
            noise = geometry_noise(native_noise, plate, mix)
        else:
            noise = native_noise if mix == 0 else make_noise(latent_image['samples'].shape, seed, noise_kind, mix, normalize)
        preview = noise[0, :3].permute(1, 2, 0).unsqueeze(0)
        preview = ((preview + 3) / 6).clamp(0, 1)
        callback = latent_preview.prepare_callback(model, steps)
        samples = comfy.sample.sample(model, noise, steps, cfg, sampler_name, scheduler,
            positive, negative, latent_image['samples'], callback=callback, seed=seed)
        out = latent_image.copy()
        out['samples'] = samples.to(comfy.model_management.intermediate_device())
        return io.NodeOutput(out, preview)


class LabExtension(ComfyExtension):
    async def get_node_list(self):
        return [LabStudySampler]


async def comfy_entrypoint():
    return LabExtension()
