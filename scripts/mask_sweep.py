"""Compare binary spatial masks and denoise strengths with portable PNG metadata."""

import argparse
import base64
import html
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

from PIL import Image
from PIL.PngImagePlugin import PngInfo

from sweep import ROOT, RUNTIME, FORGE, api, graph, save_json, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True, help='New run directory name')
    parser.add_argument('--source', type=Path, default=ROOT / 'runs/sdxl-samplers-steps-01/images/002.png')
    parser.add_argument('--prompt', help='Target prompt; defaults to source prompt')
    parser.add_argument('--cell', type=int, default=96)
    parser.add_argument('--strengths', type=float, nargs='+', default=[0.2, 0.4, 0.65, 0.9])
    parser.add_argument('--include-unmasked', action='store_true')
    options = parser.parse_args()
    name = options.name
    if Path(name).name != name or name in ('.', '..'):
        parser.error('name must be a single directory name')
    run = ROOT / 'runs' / name
    run.mkdir(exist_ok=False)
    for folder in ('images', 'graphs', 'inputs'):
        (run / folder).mkdir()
    queue = api('queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Local worker is occupied; nothing submitted')
    source = options.source.resolve()
    source_bytes = source.read_bytes()
    source_info = json.loads(Image.open(source).info['prompt'])
    (run / 'inputs/source.png').write_bytes(source_bytes)
    with Image.open(source) as source_image:
        size, height = source_image.size
    if size != height or options.cell <= 0:
        raise ValueError('Use a square source and positive cell size')
    size, cell = size, options.cell
    args = SimpleNamespace(model='sd_xl_base_1.0_0.9vae.safetensors', size=size,
        prompt=options.prompt or source_info['2']['inputs']['text'], scheduler='normal')
    strengths = options.strengths
    patterns = (['unmasked'] if options.include_unmasked else []) + ['stripes', 'checkerboard']
    settings = {'name': name, 'prompt': args.prompt, 'negative_prompt': '', 'model': args.model,
        'checkpoint_sha256': sha256(FORGE / args.model), 'size': size, 'cell_pixels': cell,
        'sampler': 'euler', 'steps': 24, 'cfg': 6.0, 'seed': 20261115,
        'scheduler': 'normal', 'denoise_strengths': strengths, 'patterns': patterns,
        'source_prompt': source_info['2']['inputs']['text'],
        'mask_meaning': 'white permits regeneration; black protects source latent',
        'source_sha256': sha256(source), 'comfy_revision': subprocess.check_output(
            ['git', '-C', str(RUNTIME), 'rev-parse', 'HEAD'], text=True).strip(),
        'runner_sha256': sha256(Path(__file__)),
        'limitations': 'Denoise changes the starting noise schedule, not just raw noise amplitude. VAE reconstruction and model context can affect pixel-space boundaries. No final pixel-preserving composite.'}
    save_json(run / 'manifest.json', settings)
    (run / 'runner.py').write_bytes(Path(__file__).read_bytes())
    (run / 'sweep-library.py').write_bytes(Path(__file__).with_name('sweep.py').read_bytes())
    save_json(run / 'object-info.json', api('object_info'))
    save_json(run / 'system-stats.json', api('system_stats'))
    # Each output carries the source and mask bytes so copied PNGs retain their inputs.
    runtime_inputs = RUNTIME / 'input' / name
    runtime_inputs.mkdir(exist_ok=False)
    (runtime_inputs / 'source.png').write_bytes(source_bytes)
    records = []
    for pattern in patterns:
        mask = Image.new('L', (size, size))
        mask.putdata([255 if pattern == 'unmasked' or ((x // cell + (y // cell if pattern == 'checkerboard' else 0)) % 2 == 0) else 0
                      for y in range(size) for x in range(size)])
        mask.save(run / f'inputs/{pattern}.png')
        mask_bytes = (run / f'inputs/{pattern}.png').read_bytes()
        (runtime_inputs / f'{pattern}.png').write_bytes(mask_bytes)
        for strength in strengths:
            index = len(records)
            workflow = graph(args, 'euler', 24, 6.0, 20261115, f'{name}/{index:03d}')
            workflow['8'] = {'class_type': 'LoadImage', 'inputs': {'image': f'{name}/source.png'}}
            workflow['9'] = {'class_type': 'LoadImage', 'inputs': {'image': f'{name}/{pattern}.png'}}
            workflow['10'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}}
            workflow['4'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': ['8', 0], 'vae': ['1', 2]}}
            workflow['11'] = {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['4', 0], 'mask': ['10', 0]}}
            workflow['5']['inputs'].update(latent_image=['11', 0], denoise=strength)
            if pattern == 'unmasked':
                workflow['5']['inputs']['latent_image'] = ['4', 0]
                for key in ('9', '10', '11'):
                    del workflow[key]
            portable = {'schema_version': 1, 'settings': settings, 'pattern': pattern,
                'denoise': strength, 'source_png_base64': base64.b64encode(source_bytes).decode(),
                'mask_png_base64': None if pattern == 'unmasked' else base64.b64encode(mask_bytes).decode(),
                'mask_applied': pattern != 'unmasked',
                'source_generation_graph': source_info, 'generation_graph': workflow}
            intent = {'client_id': str(uuid.uuid4()), 'prompt': workflow,
                      'extra_data': {'extra_pnginfo': {'experiment': portable}}}
            save_json(run / 'graphs' / f'{index:03d}.json', workflow)
            save_json(run / 'graphs' / f'{index:03d}-intent.json', intent)
            start = time.monotonic()
            receipt = api('prompt', intent)
            save_json(run / 'graphs' / f'{index:03d}-submitted.json', receipt)
            prompt_id = receipt['prompt_id']
            deadline = time.monotonic() + 1200
            while time.monotonic() < deadline:
                history = api('history/' + prompt_id)
                if prompt_id in history:
                    result = history[prompt_id]
                    save_json(run / 'graphs' / f'{index:03d}-history.json', result)
                    if result.get('status', {}).get('status_str') == 'error':
                        raise RuntimeError('Generation failed; inspect retained history')
                    if '7' in result.get('outputs', {}):
                        break
                time.sleep(1)
            else:
                raise TimeoutError('Job may still be running; inspect queue before retrying')
            output = result['outputs']['7']['images'][0]
            with urllib.request.urlopen('http://127.0.0.1:8190/view?' + urllib.parse.urlencode(output), timeout=60) as response:
                target = run / f'images/{index:03d}.png'
                target.write_bytes(response.read())
            with Image.open(target) as image:
                embedded = json.loads(image.info['experiment'])
                assert embedded == portable
                saved_graph = json.loads(image.info['prompt'])
                # Comfy annotates LoadImage nodes with file-change fingerprints.
                for node in saved_graph.values():
                    node.pop('is_changed', None)
                assert saved_graph == workflow
                assert base64.b64decode(embedded['source_png_base64']) == source_bytes
                if pattern != 'unmasked':
                    assert base64.b64decode(embedded['mask_png_base64']) == mask_bytes
                image.load()
            records.append({'pattern': pattern, 'denoise': strength, 'image': f'images/{index:03d}.png',
                'sha256': sha256(target), 'seconds': round(time.monotonic() - start, 2), 'prompt_id': prompt_id})
            save_json(run / 'results.json', records)
            print(f'Completed {index+1}/{len(patterns)*len(strengths)}: {pattern}, denoise {strength}', flush=True)
    columns = len(strengths)
    sheet = Image.new('RGB', ((columns + 1) * 256, len(patterns) * 256))
    for row, pattern in enumerate(patterns):
        with Image.open(run / f'inputs/{pattern}.png') as mask:
            sheet.paste(mask.convert('RGB').resize((256, 256)), (0, row * 256))
    cards = []
    for index, record in enumerate(records):
        with Image.open(run / record['image']) as image:
            sheet.paste(image.convert('RGB').resize((256, 256)), (((index % columns) + 1) * 256, (index // columns) * 256))
        cards.append(f'<a href="{record["image"]}"><img src="{record["image"]}"><span>{record["pattern"]} / denoise {record["denoise"]}</span></a>')
    metadata = PngInfo()
    metadata.add_text('experiment', json.dumps({'settings': settings, 'cells': records,
        'layout': {'rows': patterns, 'first_column': 'mask preview; white unmasked control means full-frame regeneration, no mask node', 'result_columns': strengths},
        'source_png_base64': base64.b64encode(source_bytes).decode(),
        'masks_png_base64': {p: base64.b64encode((run / f'inputs/{p}.png').read_bytes()).decode()
                             for p in patterns}}))
    sheet.save(run / 'grid.png', pnginfo=metadata)
    (run / 'index.html').write_text('''<!doctype html><meta charset="utf-8"><title>Spatial mask study</title>
<style>body{background:#15151b;color:#eee;font:16px system-ui;margin:30px}main{display:grid;grid-template-columns:repeat(4,minmax(150px,1fr));gap:12px}img{width:100%}a{color:inherit;text-decoration:none}span{display:block;padding:8px}aside{display:flex;gap:20px}aside img{width:180px}p{max-width:90ch}</style>
<h1>Mask and full-frame controls</h1><p>Rows change mask; columns increase denoise strength. Unmasked results bypass the mask node entirely. White mask regions regenerate. Black regions protect the source latent; pixel-perfect preservation is not claimed.</p>
<p>PROMPT</p><p>SDXL / Euler / normal schedule / 24 steps / CFG 6 / seed 20261115 / 768 square. PNGs contain the graph, settings, source image and mask bytes. Converting or stripping metadata can remove that information.</p>
<aside><a href="inputs/source.png"><img src="inputs/source.png">Source</a><a href="inputs/stripes.png"><img src="inputs/stripes.png">Stripes mask</a><a href="inputs/checkerboard.png"><img src="inputs/checkerboard.png">Checkerboard mask</a></aside><main>CARDS</main><p><a href="grid.png">Clean grid PNG with masks in first column</a> / <a href="manifest.json">External settings</a></p>'''.replace('repeat(4,', f'repeat({columns},').replace('768 square', f'{size} square').replace('PROMPT', html.escape(args.prompt)).replace('CARDS', ''.join(cards)), encoding='utf-8')
    print(run, flush=True)


if __name__ == '__main__':
    main()
