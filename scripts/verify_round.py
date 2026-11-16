"""Verify completed study provenance and write machine-readable review evidence."""
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ROUND = ROOT / 'runs/round-02-main'


def main():
    completed = json.loads((ROUND / 'completed.json').read_text())
    catalog = json.loads((ROUND / 'catalog.json').read_text())
    report = {'images': 0, 'noise_previews': 0, 'grids': 0, 'animations': [], 'studies': []}
    for entry in catalog:
        run = ROUND / entry['directory']
        records = json.loads((run / 'results.json').read_text())
        for record in records:
            path = run / record['image']
            assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256']
            with Image.open(path) as image:
                image.load()
                metadata = json.loads(image.info['experiment'])
                submitted = json.loads((run / f'graphs/{int(path.stem):03d}.json').read_text())
                assert metadata['generation_graph'] == submitted
                assert metadata['runtime']['checkpoint_sha256']
                saved_graph = json.loads(image.info['prompt'])
                for node in saved_graph.values():
                    node.pop('is_changed', None)
                assert saved_graph == submitted
                context = metadata['context']
                if 'source_png_base64' in context:
                    assert base64.b64decode(context['source_png_base64']) == (run / 'inputs/source.png').read_bytes()
                if context.get('mask_png_base64'):
                    assert base64.b64decode(context['mask_png_base64']) == (run / record['mask']).read_bytes()
            report['images'] += 1
        for preview in (run / 'noise').glob('*.png'):
            with Image.open(preview) as image:
                image.load()
            report['noise_previews'] += 1
        with Image.open(run / 'grid.png') as grid:
            grid.load()
            assert len(json.loads(grid.info['experiment'])['cells']) == len(records)
        report['grids'] += 1
        report['studies'].append({'name': run.name, 'images': len(records)})
    for video in ROUND.rglob('*.mp4'):
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(video), '-f', 'null', '-'], check=True)
        report['animations'].append(str(video.relative_to(ROUND)))
    report['gif_frames'] = {}
    for gif in ROUND.rglob('*.gif'):
        with Image.open(gif) as image:
            for index in range(image.n_frames):
                image.seek(index)
                image.load()
            report['gif_frames'][str(gif.relative_to(ROUND))] = image.n_frames
    assert report['images'] == completed['generated_images']
    # Noise identity and temporal mask movement are checked against the actual recipes.
    for prompt_id in ['ribbon', 'forest', 'urban']:
        run = ROUND / f'structured-noise-{prompt_id}'
        images = [np.asarray(Image.open(run / f'images/{index:03d}.png')) for index in [0, 3, 6]]
        assert np.array_equal(images[0], images[1]) and np.array_equal(images[1], images[2])
        run = ROUND / f'animated-mask-{prompt_id}'
        first, last = np.asarray(Image.open(run / 'inputs/mask-000.png')), np.asarray(Image.open(run / 'inputs/mask-007.png'))
        assert not np.array_equal(first, last)
    report['checks'] = ['PNG hashes/decodes and embedded graphs', 'recoverable source/mask bytes',
        'grid metadata and image counts', 'all GIF frames', 'full MP4 decode',
        'zero-mix identity across noise families', 'animated mask actually moves']
    (ROUND / 'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key not in ['studies', 'gif_frames']}, indent=2))


if __name__ == '__main__':
    main()
