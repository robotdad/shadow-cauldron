"""Follow up large structured-noise effects with smaller mixtures and soft rings."""
import base64
import io
import itertools
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image

import round_two as r
from sweep import api, save_json, sha256, RUNTIME


def ring_study(prompt_id):
    name = f'soft-ring-{prompt_id}'
    source = r.ROUND / f'source-{prompt_id}/images/000.png'
    source_bytes = source.read_bytes()
    run = r.new_run(name, {'family': 'Soft ring', 'source_prompt': r.PROMPTS[prompt_id],
        'target_prompt': r.TARGETS[prompt_id], 'source_sha256': sha256(source),
        'strengths': [0.55, 0.9], 'ring_radius_pixels': 200, 'ring_sigma_pixels': 45})
    (run / 'inputs/source.png').write_bytes(source_bytes)
    y, x = np.mgrid[0:768, 0:768].astype(np.float32)
    distance = np.sqrt((x - 384)**2 + (y - 384)**2)
    mask = Image.fromarray(np.round(np.exp(-0.5 * ((distance - 200) / 45)**2) * 255).astype('uint8'))
    mask.save(run / 'inputs/ring.png')
    mask_bytes = (run / 'inputs/ring.png').read_bytes()
    input_dir = RUNTIME / 'input/round-02' / name
    input_dir.mkdir(parents=True, exist_ok=True)
    (input_dir / 'source.png').write_bytes(source_bytes)
    (input_dir / 'ring.png').write_bytes(mask_bytes)
    records = []
    for index, strength in enumerate([0.55, 0.9]):
        workflow = r.workflow_for(prompt_id, {}, f'round-02/{name}/{index:03d}')
        workflow['2']['inputs']['text'] = r.TARGETS[prompt_id]
        workflow['8'] = {'class_type': 'LoadImage', 'inputs': {'image': f'round-02/{name}/source.png'}}
        workflow['4'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': ['8', 0], 'vae': ['1', 2]}}
        workflow['9'] = {'class_type': 'LoadImage', 'inputs': {'image': f'round-02/{name}/ring.png'}}
        workflow['10'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}}
        workflow['11'] = {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['4', 0], 'mask': ['10', 0]}}
        workflow['5']['inputs'].update(latent_image=['11', 0], denoise=strength)
        context = {'study': name, 'source_prompt': r.PROMPTS[prompt_id], 'target_prompt': r.TARGETS[prompt_id],
            'parameters': {'pattern': 'soft-ring', 'denoise': strength, 'radius': 200, 'sigma': 45},
            'source_png_base64': base64.b64encode(source_bytes).decode(),
            'mask_png_base64': base64.b64encode(mask_bytes).decode()}
        target = r.submit(run, index, workflow, context)
        records.append(r.record_for(run, index, context['parameters'], f'soft ring / denoise {strength}', target, mask='inputs/ring.png'))
        save_json(run / 'results.json', records)
        print(f'{name}: {index+1}/2', flush=True)
    entry = r.build_view(run, records, 2, f'Soft ring / {prompt_id}',
        'Gaussian feathered ring, radius200px, sigma45px. Columns denoise .55,.9. Same source/target/seed as the soft-mask study; full-frame controls are linked below.', masks=True)
    page = run / 'index.html'
    text = page.read_text(encoding='utf-8')
    controls = f'<h2>Full-frame controls at the same strengths</h2><div style="display:flex;gap:12px"><a href="../soft-masks-{prompt_id}/images/000.png"><img style="width:240px" src="../soft-masks-{prompt_id}/images/000.png">Denoise .55</a><a href="../soft-masks-{prompt_id}/images/001.png"><img style="width:240px" src="../soft-masks-{prompt_id}/images/001.png">Denoise .9</a></div>'
    if 'Full-frame controls at' not in text:
        page.write_text(text + controls, encoding='utf-8')
    return entry


def main():
    if not (r.ROUND / 'completed.json').exists():
        raise RuntimeError('Wait for the primary round before its follow-up')
    queue = api('queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Local queue occupied')
    r.RUNTIME_INFO = json.loads((r.ROUND / 'runtime.json').read_text())
    r.RUNTIME_INFO['supplement_runner_sha256'] = sha256(Path(__file__))
    (r.ROUND / 'supplement_round.py').write_bytes(Path(__file__).read_bytes())
    entries = json.loads((r.ROUND / 'catalog.json').read_text())
    existing = {entry['directory'] for entry in entries}
    for prompt_id in ['ribbon', 'forest', 'urban']:
        variants = [dict(custom=True, noise_kind=kind, mix=mix, normalize=True)
                    for kind, mix in itertools.product(['perlin', 'coarse', 'stripes'], [0, 0.05, 0.1, 0.2, 0.35])]
        entry = r.study(f'low-mix-noise-{prompt_id}', prompt_id, 'Low-mixture structured noise', variants, 5,
            'Rows Perlin, coarse bicubic noise, vertical bands. Columns mix0,.05,.1,.2,.35. Same seed, unit-variance nonzero mixtures, Euler24/normal/CFG6. Fine sweep after large mixtures overwhelmed recognizable subjects.')
        if entry['directory'] not in existing:
            entries.append(entry)
            r.update_index(entries)
    for prompt_id in ['crystal', 'elder', 'urban']:
        entry = ring_study(prompt_id)
        if entry['directory'] not in existing:
            entries.append(entry)
            r.update_index(entries)
    completed = json.loads((r.ROUND / 'completed.json').read_text())
    completed.update(studies=len(entries), generated_images=sum(entry['images'] for entry in entries),
        supplement='Low mixtures and feathered rings', queue_after=api('queue'))
    save_json(r.ROUND / 'completed.json', completed)
    print('SUPPLEMENT COMPLETE', flush=True)


if __name__ == '__main__':
    main()
