"""Recorded multi-prompt parameter studies, spatial masks and animated-mask frames."""

import base64
import hashlib
import html
import io
import itertools
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

import numpy as np
from PIL import Image, ImageFilter
from PIL.PngImagePlugin import PngInfo

from sweep import COMFY_URL, ROOT, RUNTIME, FORGE, api, graph, save_json, sha256

ROUND = ROOT / 'runs/round-02-main'
PROMPTS = {
    'ribbon': 'A single ivory ribbon twisted into an elegant impossible loop, isolated against a deep black background, minimalist sculpture, soft directional studio light, large negative space, no lettering',
    'crystal': 'A single translucent ruby red geometric crystal resting on matte charcoal, isolated studio still life, hard angular facets, one soft white light, spare composition, no scenery, no lettering',
    'elder': 'A colossal faceless elder god carved from black basalt, a single uncanny idol rising from still water inside an ancient ruined sanctuary, dark fantasy, restrained gold light, immense negative space, ominous and dreamlike, no lettering',
    'forest': 'An abandoned circular stone monument in a misty ancient forest, one broken arch covered in moss, a faint impossible blue light suspended in its center, mysterious quiet, cinematic magical realism, clear central composition, no people, no lettering',
    'urban': 'A quiet corner laundromat on a rainy city street at midnight, one glowing doorway with a small moon floating inside, reflections in dark pavement, urban magical realism, restrained teal and amber light, clear architectural composition, no people, no lettering',
}
TARGETS = {
    'ribbon': 'A single ribbon made of luminous red glass twisted into an elegant impossible loop, isolated against a deep black background, minimalist sculpture, soft directional studio light, no lettering',
    'crystal': 'A single geometric crystal made of luminous emerald green glass resting on matte charcoal, hard angular facets, isolated studio still life, no scenery, no lettering',
    'elder': 'A colossal elder god idol made of glowing emerald crystal, rising from luminous green water inside an ancient ruined sanctuary, dark fantasy, ominous and dreamlike, no lettering',
    'forest': 'An abandoned circular stone monument in an autumn forest, one broken arch turning into luminous amber glass, orange leaves and a small burning sun suspended in its center, magical realism, no people, no lettering',
    'urban': 'A quiet corner laundromat on a rainy city street at midnight, its facade turning into luminous pink crystal and the doorway opening into a star filled purple sky, urban magical realism, no people, no lettering',
}


def png_metadata(data, extra):
    with Image.open(io.BytesIO(data)) as image:
        info = PngInfo()
        for key, value in image.info.items():
            if isinstance(value, str):
                info.add_text(key, value)
        for key, value in extra.items():
            info.add_text(key, json.dumps(value))
        output = io.BytesIO()
        image.save(output, format='PNG', pnginfo=info)
        return output.getvalue()


def submit(run, index, workflow, context):
    target = run / f'images/{index:03d}.png'
    intent_path = run / f'graphs/{index:03d}-intent.json'
    receipt_path = run / f'graphs/{index:03d}-submitted.json'
    save_json(run / f'graphs/{index:03d}.json', workflow)
    expected = {'schema_version': 2, 'context': context, 'generation_graph': workflow,
                'runtime': RUNTIME_INFO}
    if target.exists():
        with Image.open(target) as image:
            image.load()
            assert json.loads(image.info['experiment']) == expected
        return target
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
    else:
        if intent_path.exists():
            raise RuntimeError(f'Uncertain submission at {intent_path}; inspect queue/history before retrying')
        intent = {'client_id': str(uuid.uuid4()), 'prompt': workflow,
                  'extra_data': {'extra_pnginfo': {'experiment': expected}}}
        save_json(intent_path, intent)
        receipt = api('prompt', intent)
        save_json(receipt_path, receipt)
    prompt_id = receipt['prompt_id']
    deadline = time.monotonic() + 1200
    while time.monotonic() < deadline:
        history = api('history/' + prompt_id)
        if prompt_id in history:
            result = history[prompt_id]
            save_json(run / f'graphs/{index:03d}-history.json', result)
            if result.get('status', {}).get('status_str') == 'error':
                raise RuntimeError(f'Generation failed at {run.name}/{index}; inspect history')
            if '7' in result.get('outputs', {}):
                break
        time.sleep(0.5)
    else:
        raise TimeoutError('Job may still be running; inspect saved submission before retrying')
    for node, filename in [('7', f'images/{index:03d}.png'), ('25', f'noise/{index:03d}.png')]:
        if node in result['outputs']:
            item = result['outputs'][node]['images'][0]
            with urllib.request.urlopen(COMFY_URL+'/view?' + urllib.parse.urlencode(item), timeout=60) as response:
                data = response.read()
            (run / filename).write_bytes(data)
    with Image.open(target) as image:
        image.load()
        assert json.loads(image.info['experiment']) == expected
        saved = json.loads(image.info['prompt'])
        for value in saved.values():
            value.pop('is_changed', None)
        assert saved == workflow
    return target


def workflow_for(prompt_id, params, prefix):
    args = SimpleNamespace(model=MODEL, prompt=PROMPTS[prompt_id], size=768, scheduler=params.get('scheduler', 'normal'))
    workflow = graph(args, params.get('sampler', 'euler'), params.get('steps', 24),
                     params.get('cfg', 6.0), params.get('seed', 20261115), prefix)
    if params.get('custom'):
        workflow['5'] = {'class_type': 'LabStudySampler', 'inputs': {
            'model': ['1', 0], 'positive': ['2', 0], 'negative': ['3', 0], 'latent_image': ['4', 0],
            'seed': params.get('seed', 20261115), 'steps': params.get('steps', 24),
            'cfg': params.get('cfg', 6.0), 'sampler_name': params.get('sampler', 'euler'),
            'scheduler': params.get('scheduler', 'normal'), 'noise_kind': params.get('noise_kind', 'perlin'),
            'mix': params.get('mix', 0.0), 'normalize': params.get('normalize', False),
            'threshold': params.get('threshold', 0.0)}}
        workflow['25'] = {'class_type': 'SaveImage', 'inputs': {'images': ['5', 1], 'filename_prefix': prefix + '-noise'}}
    return workflow


def new_run(name, settings):
    run = ROUND / name
    run.mkdir(exist_ok=True)
    for folder in ['images', 'graphs', 'inputs', 'noise']:
        (run / folder).mkdir(exist_ok=True)
    manifest = run / 'manifest.json'
    if manifest.exists():
        assert json.loads(manifest.read_text()) == settings
    else:
        save_json(manifest, settings)
    return run


def build_view(run, records, columns, title, description, masks=False):
    rows = (len(records) + columns - 1) // columns
    extra = 1 if masks else 0
    sheet = Image.new('RGB', ((columns + extra) * 256, rows * 256))
    cards = []
    for index, record in enumerate(records):
        row, col = divmod(index, columns)
        with Image.open(run / record['image']) as image:
            sheet.paste(image.convert('RGB').resize((256, 256)), ((col + extra) * 256, row * 256))
        if masks and col == 0:
            with Image.open(run / record['mask']) as mask:
                sheet.paste(mask.convert('RGB').resize((256, 256)), (0, row * 256))
        label = html.escape(record['label'])
        control_link = f' <a href="{record["mask"]}">Mask</a>' if 'mask' in record else ''
        noise_link = f' <a href="noise/{index:03d}.png">Noise preview</a>' if (run / f'noise/{index:03d}.png').exists() else ''
        cards.append(f'<article><a href="{record["image"]}"><img loading="lazy" src="{record["image"]}"></a><p>{label}{control_link}{noise_link}</p></article>')
    info = PngInfo()
    info.add_text('experiment', json.dumps({'title': title, 'description': description,
        'manifest': json.loads((run / 'manifest.json').read_text()), 'runtime': RUNTIME_INFO,
        'cells': records, 'layout': {'columns': columns, 'rows': rows, 'mask_preview_column': masks}}))
    sheet.save(run / 'grid.png', pnginfo=info)
    thumbs = sheet.copy()
    thumbs.thumbnail((600, 600))
    thumbs.save(run / 'thumbnail.jpg', quality=85)
    source = '<p><a href="inputs/source.png">Source image</a></p>' if (run / 'inputs/source.png').exists() else ''
    (run / 'index.html').write_text(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>body{{background:#13141a;color:#eee;font:16px system-ui;margin:24px}}main{{display:grid;grid-template-columns:repeat({columns},minmax(140px,1fr));gap:12px}}img{{width:100%}}a{{color:#b6ceff}}p{{max-width:95ch}}article{{min-width:0}}@media(max-width:650px){{main{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}</style>
<a href="../index.html">All studies</a><h1>{html.escape(title)}</h1><p>{html.escape(description)}</p>{source}<p><a href="grid.png">Clean grid</a> / <a href="manifest.json">Settings</a></p><main>{''.join(cards)}</main>''', encoding='utf-8')
    return {'directory': run.name, 'title': title, 'description': description, 'images': len(records)}


def record_for(run, index, params, label, target, **extra):
    record = {'parameters': params, 'label': label, 'image': str(target.relative_to(run)).replace('\\', '/'),
              'sha256': sha256(target), **extra}
    return record


def study(name, prompt_id, family, variants, columns, description):
    run = new_run(name, {'prompt_id': prompt_id, 'prompt': PROMPTS[prompt_id], 'family': family,
                        'variants': variants, 'description': description})
    records = []
    for index, params in enumerate(variants):
        workflow = workflow_for(prompt_id, params, f'round-02/{name}/{index:03d}')
        context = {'study': name, 'family': family, 'prompt_id': prompt_id,
                   'prompt': PROMPTS[prompt_id], 'parameters': params, 'description': description}
        target = submit(run, index, workflow, context)
        label = ', '.join(f'{key}={value}' for key, value in params.items() if key != 'custom')
        records.append(record_for(run, index, params, label, target))
        save_json(run / 'results.json', records)
        print(f'{name}: {index+1}/{len(variants)}', flush=True)
    return build_view(run, records, columns, f'{family} / {prompt_id}', description)


def make_mask(kind, position=0.5):
    y, x = np.mgrid[0:768, 0:768].astype(np.float32)
    if kind == 'unmasked':
        array = np.ones_like(x)
    elif kind == 'gradient':
        array = x / 767
    elif kind == 'soft-stripes':
        array = (np.sin(2 * np.pi * x / 256) + 1) / 2
    else:
        distance = np.sqrt((x - position * 767)**2 + (y - 384)**2)
        array = np.clip((220 - distance) / 90, 0, 1)
    return Image.fromarray(np.round(array * 255).astype('uint8'))


def mask_study(prompt_id, source, animated=False):
    name = ('animated-mask-' if animated else 'soft-masks-') + prompt_id
    patterns = ['moving-circle'] if animated else ['unmasked', 'gradient', 'soft-stripes', 'soft-circle']
    strengths = [0.9] if animated else [0.55, 0.9]
    positions = list(np.linspace(0.12, 0.88, 8)) if animated else [0.5]
    run = new_run(name, {'prompt_id': prompt_id, 'source_prompt': PROMPTS[prompt_id],
        'target_prompt': TARGETS[prompt_id], 'family': 'animated mask' if animated else 'soft masks',
        'patterns': patterns, 'strengths': strengths, 'positions': positions,
        'source_sha256': sha256(source), 'interpretation': 'Independent img2img frames, fixed seed and source. No temporal model or preservation composite.'})
    source_bytes = source.read_bytes()
    (run / 'inputs/source.png').write_bytes(source_bytes)
    input_dir = RUNTIME / 'input/round-02' / name
    input_dir.mkdir(parents=True, exist_ok=True)
    (input_dir / 'source.png').write_bytes(source_bytes)
    records = []
    for pattern, position, strength in itertools.product(patterns, positions, strengths):
        index = len(records)
        mask = make_mask(pattern, position)
        buffer = io.BytesIO()
        mask.save(buffer, format='PNG')
        mask_bytes = buffer.getvalue()
        mask_path = f'inputs/mask-{index:03d}.png'
        (run / mask_path).write_bytes(mask_bytes)
        (input_dir / f'mask-{index:03d}.png').write_bytes(mask_bytes)
        params = {'pattern': pattern, 'position': position, 'denoise': strength, 'seed': 20261115}
        workflow = workflow_for(prompt_id, {}, f'round-02/{name}/{index:03d}')
        workflow['2']['inputs']['text'] = TARGETS[prompt_id]
        workflow['8'] = {'class_type': 'LoadImage', 'inputs': {'image': f'round-02/{name}/source.png'}}
        workflow['4'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': ['8', 0], 'vae': ['1', 2]}}
        workflow['5']['inputs']['denoise'] = strength
        if pattern != 'unmasked':
            workflow['9'] = {'class_type': 'LoadImage', 'inputs': {'image': f'round-02/{name}/mask-{index:03d}.png'}}
            workflow['10'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}}
            workflow['11'] = {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['4', 0], 'mask': ['10', 0]}}
            workflow['5']['inputs']['latent_image'] = ['11', 0]
        context = {'study': name, 'parameters': params, 'source_prompt': PROMPTS[prompt_id],
            'target_prompt': TARGETS[prompt_id], 'source_png_base64': base64.b64encode(source_bytes).decode(),
            'mask_png_base64': None if pattern == 'unmasked' else base64.b64encode(mask_bytes).decode(),
            'mask_applied': pattern != 'unmasked'}
        target = submit(run, index, workflow, context)
        records.append(record_for(run, index, params, f'{pattern}, denoise {strength}, position {position:.2f}', target, mask=mask_path))
        save_json(run / 'results.json', records)
        print(f'{name}: {index+1}/{len(patterns)*len(positions)*len(strengths)}', flush=True)
    entry = build_view(run, records, 4 if animated else len(strengths), name,
        'Same source and seed. White regenerates, black protects the encoded source. Soft values blend influence. Target prompt intentionally changes material/color. Not pixel-exact preservation.', masks=not animated)
    if animated:
        frames = [Image.open(run / record['image']).convert('RGB').resize((512, 512)) for record in records]
        sequence = frames + frames[-2:0:-1]
        sequence[0].save(run / 'moving-mask.gif', save_all=True, append_images=sequence[1:], duration=180, loop=0)
        mask_frames = [Image.open(run / record['mask']).convert('RGB').resize((512, 512)) for record in records]
        comparisons = []
        for mask, frame in zip(mask_frames, frames):
            pair = Image.new('RGB', (1024, 512))
            pair.paste(mask, (0, 0)); pair.paste(frame, (512, 0))
            comparisons.append(pair)
        comparisons = comparisons + comparisons[-2:0:-1]
        comparisons[0].save(run / 'mask-and-result.gif', save_all=True, append_images=comparisons[1:], duration=180, loop=0)
        # MP4 is rendered from the original PNG sequence, not quantized GIF frames.
        for index, frame in enumerate(sequence):
            frame.save(run / f'inputs/frame-{index:03d}.png')
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-framerate', '6',
            '-i', str(run / 'inputs/frame-%03d.png'), '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
            '-movflags', '+faststart', str(run / 'moving-mask.mp4')], check=True)
    return entry


def update_index(entries):
    save_json(ROUND / 'catalog.json', entries)
    cards = ''.join(f'<article><a href="{e["directory"]}/index.html"><img loading="lazy" src="{e["directory"]}/thumbnail.jpg"><h2>{html.escape(e["title"])}</h2></a><p>{e["images"]} images. {html.escape(e["description"])}</p></article>' for e in entries)
    (ROUND / 'index.html').write_text(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Round two experiments</title><style>body{{font:16px system-ui;background:#11131a;color:#eee;margin:30px}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:24px}}img{{width:100%;max-height:350px;object-fit:contain}}a{{color:#b8cfff}}article{{padding:16px;background:#1b1e28}}h2{{font-size:19px}}p{{max-width:90ch}}</style><h1>Round two experiments</h1><p>Clean diagnostic subjects and creative scenes. Open a study for its grid, originals, metadata, controls and receipts. All PNGs retain generation information. This is a static review index; favorites and review state are not implemented.</p><main>{cards}</main>''', encoding='utf-8')


MODEL = 'sd_xl_base_1.0_0.9vae.safetensors'
RUNTIME_INFO = {}


def main():
    global RUNTIME_INFO
    ROUND.mkdir(exist_ok=True)
    context_path = ROUND / 'runtime.json'
    if context_path.exists():
        RUNTIME_INFO = json.loads(context_path.read_text())
        assert RUNTIME_INFO['runner_sha256'] == sha256(Path(__file__))
    else:
        RUNTIME_INFO = {'model': MODEL, 'checkpoint_sha256': sha256(FORGE / MODEL),
            'comfy_revision': subprocess.check_output(['git', '-C', str(RUNTIME), 'rev-parse', 'HEAD'], text=True).strip(),
            'runner_sha256': sha256(Path(__file__)), 'lab_node_sha256': sha256(Path(__file__).with_name('lab_nodes.py')),
            'historical_reference': 'InvokeAI v2.2.5 c3f82d44815eff47169818d8671fa7ff862fe202',
            'resolution': 768, 'negative_prompt': '', 'baseline_seed': 20261115,
            'limitations': 'Exploratory SDXL at 768 square. Historical formulas adapted, not old-pipeline reproduction. Structured noise can be out of distribution.'}
        save_json(context_path, RUNTIME_INFO)
        for filename in ['round_two.py', 'lab_nodes.py', 'sweep.py']:
            (ROUND / filename).write_bytes(Path(__file__).with_name(filename).read_bytes())
        save_json(ROUND / 'object-info.json', api('object_info'))
        save_json(ROUND / 'system-stats.json', api('system_stats'))
        save_json(ROUND / 'prompts.json', {'source': PROMPTS, 'mask_targets': TARGETS})
    queue = api('queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Queue is occupied; inspect before resume')
    entries = []
    def add(entry):
        entries.append(entry)
        update_index(entries)
        print(f'STUDY COMPLETE {entry["title"]}', flush=True)
    # Compare with a warm native repeat as the first native render can differ slightly.
    native = study('extension-control', 'ribbon', 'Extension control',
        [{'steps': 12}, {'steps': 12, 'custom': True}, {'steps': 12, 'cfg': 6.000000000000001}], 3,
        'Initial native, custom baseline, warm native repeat. Last CFG rounds to the same float32 value but invalidates the cached sampler result. Custom should match warm native pixels.')
    with Image.open(ROUND / 'extension-control/images/001.png') as first, Image.open(ROUND / 'extension-control/images/002.png') as second:
        equal = np.array_equal(np.asarray(first), np.asarray(second))
    save_json(ROUND / 'extension-control/check.json', {'custom_equals_warm_native_pixels': equal,
        'initial_native_may_differ': True, 'repeat_cfg_float32': float(np.float32(6.000000000000001))})
    if not equal:
        raise RuntimeError('Custom baseline differs from native; investigate before main studies')
    add(native)
    for prompt_id in ['ribbon', 'elder', 'urban']:
        variants = [dict(sampler=sampler, scheduler=schedule) for sampler, schedule in
            itertools.product(['euler', 'euler_ancestral', 'dpmpp_2m'], ['normal', 'karras', 'exponential'])]
        add(study(f'schedules-{prompt_id}', prompt_id, 'Sampler and schedule', variants, 3,
                  'Rows Euler, Euler ancestral, DPM++ 2M. Columns normal, Karras, exponential. 24 steps, CFG6, fixed seed.'))
    for prompt_id in ['ribbon', 'elder', 'forest', 'urban']:
        for seed in ([20261115, 20261116] if prompt_id in ['ribbon', 'forest'] else [20261115]):
            variants = [dict(sampler=sampler, steps=steps, seed=seed) for sampler, steps in
                itertools.product(['euler', 'euler_ancestral', 'heun', 'dpmpp_2m'], [6, 12, 20, 32, 48])]
            add(study(f'convergence-{prompt_id}-{seed}', prompt_id, 'Convergence', variants, 5,
                'Rows Euler, Euler ancestral, Heun, DPM++ 2M. Columns 6,12,20,32,48 steps. Normal schedule, CFG6. Each cell is a full generation, not an intermediate frame. Equal step counts are not equal compute.'))
    for prompt_id in ['crystal', 'forest', 'urban']:
        variants = [dict(cfg=cfg) for cfg in [1, 2, 4, 6, 9, 14]]
        add(study(f'cfg-{prompt_id}', prompt_id, 'CFG sweep', variants, 6,
            'Guidance increases left to right: 1,2,4,6,9,14. Euler, 24 steps, normal schedule and fixed seed.'))
    for prompt_id in ['crystal', 'elder', 'forest']:
        variants = [dict(custom=True, sampler='euler_ancestral', scheduler='karras', threshold=threshold,
                         noise_kind='perlin', mix=mix, normalize=False)
                    for threshold, mix in itertools.product([0, 2, 5], [0, 0.35, 0.7, 1.0])]
        add(study(f'threshold-perlin-{prompt_id}', prompt_id, 'Historical threshold and Perlin adaptation', variants, 4,
            'Rows threshold off,2,5. Columns Perlin mix 0,.35,.7,1. Euler ancestral/Karras,24 steps,CFG6. Historical warmup/clamp and raw linear mix; modern SDXL/CPU RNG. Pure Perlin has lower variance; this is intentionally not normalized.'))
    for prompt_id in ['ribbon', 'forest', 'urban']:
        variants = [dict(custom=True, noise_kind=kind, mix=mix, normalize=True)
                    for kind, mix in itertools.product(['perlin', 'coarse', 'stripes'], [0, 0.5, 1])]
        add(study(f'structured-noise-{prompt_id}', prompt_id, 'Normalized structured starting noise', variants, 3,
            'Rows Perlin, coarse bicubic noise, horizontal bands. Columns mix0,.5,1. Structured fields and mixtures normalized per channel for nonzero mix; mix0 is native Gaussian. Preview maps first three latent channels from [-3,3] to display colors.'))
    sources = {}
    for prompt_id in PROMPTS:
        add(study(f'source-{prompt_id}', prompt_id, 'Mask source', [{'steps': 32}], 1,
                  'Fixed source for masked target-material experiments.'))
        sources[prompt_id] = ROUND / f'source-{prompt_id}/images/000.png'
    for prompt_id in ['crystal', 'elder', 'urban']:
        add(mask_study(prompt_id, sources[prompt_id]))
    for prompt_id in ['ribbon', 'forest', 'urban']:
        add(mask_study(prompt_id, sources[prompt_id], animated=True))
    # A sequence through convergence, with both hard cuts and a looping traversal.
    sequence_dir = ROUND / 'parameter-sequences'
    sequence_dir.mkdir(exist_ok=True)
    for prompt_id in ['ribbon', 'forest', 'urban']:
        run = ROUND / f'convergence-{prompt_id}-20261115'
        records = json.loads((run / 'results.json').read_text())
        order = []
        for row in range(4):
            indices = list(range(row * 5, (row + 1) * 5))
            order.extend(indices if row % 2 == 0 else indices[::-1])
        frames = [Image.open(run / records[index]['image']).convert('RGB').resize((512, 512)) for index in order]
        frames[0].save(sequence_dir / f'{prompt_id}-snake-cuts.gif', save_all=True, append_images=frames[1:], duration=250, loop=0)
        fades = []
        for first, second in zip(frames, frames[1:] + frames[:1]):
            fades.extend(Image.blend(first, second, step / 4) for step in range(4))
        fades[0].save(sequence_dir / f'{prompt_id}-snake-fades.gif', save_all=True, append_images=fades[1:], duration=80, loop=0)
        save_json(sequence_dir / f'{prompt_id}-order.json', {'run': run.name, 'indices': order, 'mode': 'snake rows'})
    save_json(ROUND / 'completed.json', {'studies': len(entries), 'generated_images': sum(e['images'] for e in entries),
        'queue_after': api('queue'), 'sequence_prompts': ['ribbon', 'forest', 'urban']})
    print('ROUND COMPLETE', flush=True)


if __name__ == '__main__':
    main()
