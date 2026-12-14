"""Run small recorded Comfy sweeps and retain a grid, browser and sequence preview."""

import argparse
import hashlib
import html
import itertools
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

from PIL import Image
from PIL.PngImagePlugin import PngInfo

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = Path(os.environ.get("SHADOW_LIBRARY_ROOT", ROOT)).expanduser().resolve()
RUNTIME = Path(os.environ.get("SHADOW_COMFY", ROOT.parent.parent / "comfyui-local")).resolve()
FORGE = Path(os.environ.get("SHADOW_CHECKPOINTS", "C:/source/stable-diffusion-webui-forge/models/Stable-diffusion")).resolve()


COMFY_URL = "http://127.0.0.1:" + str(int(os.environ.get("SHADOW_COMFY_PORT", "8190")))


def api(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(COMFY_URL+'/' + route, data=data,
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding='utf-8')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def graph(args, sampler, steps, cfg, seed, prefix):
    return {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': args.model}},
        '2': {'class_type': 'CLIPTextEncode', 'inputs': {'text': args.prompt, 'clip': ['1', 1]}},
        '3': {'class_type': 'CLIPTextEncode', 'inputs': {'text': '', 'clip': ['1', 1]}},
        '4': {'class_type': 'EmptyLatentImage', 'inputs': {'width': args.size, 'height': args.size, 'batch_size': 1}},
        '5': {'class_type': 'KSampler', 'inputs': {'model': ['1', 0], 'positive': ['2', 0],
              'negative': ['3', 0], 'latent_image': ['4', 0], 'seed': seed, 'steps': steps,
              'cfg': cfg, 'sampler_name': sampler, 'scheduler': args.scheduler, 'denoise': 1.0}},
        '6': {'class_type': 'VAEDecode', 'inputs': {'samples': ['5', 0], 'vae': ['1', 2]}},
        '7': {'class_type': 'SaveImage', 'inputs': {'images': ['6', 0], 'filename_prefix': prefix}},
    }


def previews(run, records, args):
    tile, label = 256, 0
    columns = len(args.steps) * len(args.cfg)
    rows = (len(records) + columns - 1) // columns
    sheet = Image.new('RGB', (columns * tile, rows * (tile + label)), '#15151b')
    frames = []
    cards = []
    for index, record in enumerate(records):
        image = Image.open(run / record['image']).convert('RGB')
        image.thumbnail((tile, tile))
        x, y = (index % columns) * tile, (index // columns) * (tile + label)
        sheet.paste(image, (x, y))
        title = f"{record['sampler']} | {record['steps']} steps | CFG {record['cfg']:g}"
        frame = Image.open(run / record['image']).convert('RGB').resize((512, 512))
        frames.append(frame)
        cards.append(f'<a href="{record["image"]}"><img src="{record["image"]}"><span>{html.escape(title)}<br>seed {record["seed"]}</span></a>')
    metadata = PngInfo()
    metadata.add_text('experiment', json.dumps({'settings': json.loads((run / 'manifest.json').read_text()),
                       'cells': records, 'layout': {'columns': columns, 'order': 'row-major'}}))
    sheet.save(run / 'grid.png', pnginfo=metadata)
    frames[0].save(run / 'sequence-cuts.gif', save_all=True, append_images=frames[1:], duration=400, loop=0)
    fade_frames = []
    for first, second in zip(frames, frames[1:] + frames[:1]):
        fade_frames.append(first)
        fade_frames.extend(Image.blend(first, second, amount / 6) for amount in range(1, 6))
    fade_frames[0].save(run / 'sequence-fades.gif', save_all=True, append_images=fade_frames[1:], duration=100, loop=0)
    (run / 'index.html').write_text('''<!doctype html><meta charset="utf-8"><title>Diffusion experiment</title>
<style>body{background:#15151b;color:#eee;font:16px system-ui;margin:30px}main{display:grid;grid-template-columns:repeat(COLS,minmax(180px,1fr));gap:12px}a{color:inherit;text-decoration:none}img{width:100%}span{display:block;padding:8px}p{max-width:85ch}</style>
<h1>Diffusion experiment</h1><p>PROMPT</p><p>MODEL. SCHEDULE schedule. Fixed resolution SIZE. Click any image to inspect the original. Complete settings and graphs are retained with this run.</p>
<p><a href="grid.png">Grid</a> | <a href="sequence-cuts.gif">Cuts</a> | <a href="sequence-fades.gif">Fades</a> | <a href="manifest.json">Settings</a></p><main>CARDS</main>'''
        .replace('COLS', str(columns)).replace('PROMPT', html.escape(args.prompt))
        .replace('MODEL', html.escape(args.model)).replace('SCHEDULE', args.scheduler)
        .replace('SIZE', str(args.size)).replace('CARDS', ''.join(cards)), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    parser.add_argument('--prompt', default='A luminous botanical observatory, impossible glass flowers, spiraling architecture, rich indigo and amber, visionary painting')
    parser.add_argument('--model', default='sd_xl_base_1.0_0.9vae.safetensors')
    parser.add_argument('--samplers', nargs='+', default=['euler', 'heun', 'dpmpp_2m'])
    parser.add_argument('--steps', nargs='+', type=int, default=[8, 16, 28])
    parser.add_argument('--cfg', nargs='+', type=float, default=[6.0])
    parser.add_argument('--seeds', nargs='+', type=int, default=[20261115])
    parser.add_argument('--scheduler', default='normal')
    parser.add_argument('--size', type=int, default=768)
    args = parser.parse_args()
    if Path(args.name).name != args.name or args.name in ('.', '..'):
        parser.error('name must be a single directory name')
    run = ROOT / 'runs' / args.name
    run.mkdir(exist_ok=False)
    (run / 'images').mkdir()
    (run / 'graphs').mkdir()
    queue = api('queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Local queue already occupied; no jobs submitted')
    save_json(run / 'system-stats.json', api('system_stats'))
    save_json(run / 'object-info.json', api('object_info'))
    settings = vars(args)
    settings['comfy_revision'] = subprocess.check_output(['git', '-C', str(RUNTIME), 'rev-parse', 'HEAD'], text=True).strip()
    settings['runner_sha256'] = sha256(Path(__file__))
    settings['checkpoint_path'] = str(FORGE / args.model)
    settings['checkpoint_sha256'] = sha256(FORGE / args.model)
    save_json(run / 'manifest.json', settings)
    records = []
    for seed, sampler, steps, cfg in itertools.product(args.seeds, args.samplers, args.steps, args.cfg):
        index = len(records)
        workflow = graph(args, sampler, steps, cfg, seed, f'{args.name}/{index:03d}')
        save_json(run / 'graphs' / f'{index:03d}.json', workflow)
        # Record intent before submission. Do not automatically retry POST after an uncertain failure.
        intent = {'client_id': str(uuid.uuid4()), 'prompt': workflow,
                  'extra_data': {'extra_pnginfo': {'experiment': {'settings': settings,
                      'sampler': sampler, 'steps': steps, 'cfg': cfg, 'seed': seed}}}}
        save_json(run / 'graphs' / f'{index:03d}-intent.json', intent)
        start = time.monotonic()
        submitted = api('prompt', intent)
        save_json(run / 'graphs' / f'{index:03d}-submitted.json', submitted)
        prompt_id = submitted['prompt_id']
        deadline = time.monotonic() + 1200
        while time.monotonic() < deadline:
            history = api('history/' + prompt_id)
            if prompt_id in history:
                result = history[prompt_id]
                save_json(run / 'graphs' / f'{index:03d}-history.json', result)
                if result.get('status', {}).get('status_str') == 'error':
                    raise RuntimeError(f'Generation failed; inspect saved history for cell {index}')
                if '7' in result.get('outputs', {}):
                    break
            time.sleep(1)
        else:
            raise TimeoutError('Job may still be running. Inspect queue and saved submission before retrying.')
        output = result['outputs']['7']['images'][0]
        url = COMFY_URL+'/view?' + urllib.parse.urlencode(output)
        target = run / 'images' / f'{index:03d}.png'
        with urllib.request.urlopen(url, timeout=60) as response:
            target.write_bytes(response.read())
        record = {'sampler': sampler, 'steps': steps, 'cfg': cfg, 'seed': seed,
                  'image': f'images/{index:03d}.png', 'sha256': sha256(target),
                  'seconds': round(time.monotonic() - start, 2), 'prompt_id': prompt_id}
        records.append(record)
        save_json(run / 'results.json', records)
        print(f'Completed {len(records)}: {sampler}, {steps} steps, CFG {cfg:g}', flush=True)
    previews(run, records, args)
    print(run, flush=True)


if __name__ == '__main__':
    main()
