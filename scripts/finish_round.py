"""Build a grouped static review index and full-color sequence exports."""
import hashlib
import html
import json
from pathlib import Path
import subprocess

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ROUND = ROOT / 'runs/round-02-main'


def video(frames, path, fps, metadata=None):
    if path.exists():
        return
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-n',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '512x512', '-r', str(fps), '-i', 'pipe:0',
        '-an', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    if metadata:
        command.extend(['-metadata', 'comment=' + json.dumps({'fps': fps, **metadata})])
    process = subprocess.Popen(command + [str(path)], stdin=subprocess.PIPE)
    try:
        for frame in frames:
            process.stdin.write(frame.convert('RGB').tobytes())
    finally:
        process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError('Video encoding failed')


def main():
    completed = json.loads((ROUND / 'completed.json').read_text())
    entries = json.loads((ROUND / 'catalog.json').read_text())
    # Add source/animation panels to each detailed study page without changing PNGs.
    for entry in entries:
        run = ROUND / entry['directory']
        path = run / 'index.html'
        text = path.read_text(encoding='utf-8')
        manifest = json.loads((run / 'manifest.json').read_text())
        if '<summary>Prompts and settings</summary>' not in text:
            details = '<details><summary>Prompts and settings</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">' + html.escape(json.dumps(manifest, indent=2)) + '</pre></details>'
            text = text.replace('<main>', details + '<main>', 1)
        metadata_dir = run / 'metadata'
        metadata_dir.mkdir(exist_ok=True)
        for record in json.loads((run / 'results.json').read_text()):
            image_path = run / record['image']
            with Image.open(image_path) as image:
                metadata = json.loads(image.info['experiment'])
            summary = {**metadata, 'context': {key: value for key, value in metadata['context'].items() if not key.endswith('_base64')}}
            summary['embedded_inputs'] = 'Original PNG retains source/mask bytes when applicable; omitted from this readable summary.'
            (metadata_dir / f'{image_path.stem}.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
            token = f'<article><a href="{record["image"]}">'
            replacement = f'<article><p><a href="metadata/{image_path.stem}.json">Metadata</a></p><a href="{record["image"]}">'
            text = text.replace(token, replacement)
        # Correct an orientation wording error without rewriting original candidate metadata.
        text = text.replace('horizontal bands', 'vertical random bands')
        if (run / 'inputs/source.png').exists():
            text = text.replace('<p><a href="inputs/source.png">Source image</a></p>',
                '<figure><a href="inputs/source.png"><img style="width:220px" src="inputs/source.png"></a><figcaption>Unchanged source. Mask previews occupy the first column of the soft-mask grid; white permits regeneration.</figcaption></figure>')
        if (run / 'moving-mask.mp4').exists() and 'Animation preview' not in text:
            text = text.replace('<main>', '<h2>Animation preview</h2><p>Independent fixed-seed img2img frames under a moving soft mask. No temporal model or motion coherence claim.</p><video style="max-width:512px;width:100%" controls loop muted src="moving-mask.mp4"></video><p>Mask and result, side by side</p><img style="max-width:1024px" src="mask-and-result.gif"><h2>Individual frames</h2><main>')
        path.write_text(text, encoding='utf-8')
    sequence = ROUND / 'parameter-sequences'
    for prompt_id in ['ribbon', 'forest', 'urban']:
        order = json.loads((sequence / f'{prompt_id}-order.json').read_text())
        run = ROUND / order['run']
        records = json.loads((run / 'results.json').read_text())
        frames = [Image.open(run / records[index]['image']).convert('RGB').resize((512, 512)) for index in order['indices']]
        provenance = {'source_run': run.name, 'source_order': order['indices'], 'source_records': records,
                      'prompt': json.loads((run / 'manifest.json').read_text())['prompt'],
                      'runtime': json.loads((ROUND / 'runtime.json').read_text())}
        video(frames, sequence / f'{prompt_id}-snake-cuts.mp4', 6, {**provenance, 'transition': 'cuts'})
        fades = []
        for first, second in zip(frames, frames[1:] + frames[:1]):
            fades.extend(Image.blend(first, second, step / 8) for step in range(8))
        video(fades, sequence / f'{prompt_id}-snake-fades.mp4', 24, {**provenance, 'transition': '8-step crossfades'})
        fine = ROUND / f'low-mix-noise-{prompt_id}'
        if fine.exists():
            fine_records = json.loads((fine / 'results.json').read_text())[:5]
            fine_frames = [Image.open(fine / record['image']).convert('RGB').resize((512, 512)) for record in fine_records]
            fine_frames = fine_frames + fine_frames[-2:0:-1]
            blends = []
            for first, second in zip(fine_frames, fine_frames[1:] + fine_frames[:1]):
                blends.extend(Image.blend(first, second, step / 8) for step in range(8))
            provenance = {'source_run': fine.name, 'source_records': fine_records,
                'transition': 'Perlin mixture up/down with 8-step crossfades',
                'prompt': json.loads((fine / 'manifest.json').read_text())['prompt'],
                'runtime': json.loads((ROUND / 'runtime.json').read_text())}
            video(blends, sequence / f'{prompt_id}-perlin-mix-loop.mp4', 24, provenance)
    groups = {}
    for entry in entries:
        entry['description'] = entry['description'].replace('horizontal bands', 'vertical random bands')
        title = entry['title']
        if title.startswith('animated-mask-'):
            group = 'Animated masks'
        elif title.startswith('soft-masks-'):
            group = 'Soft masks'
        else:
            group = title.split(' / ')[0]
        groups.setdefault(group, []).append(entry)
    sections = []
    for group, group_entries in groups.items():
        cards = []
        for entry in group_entries:
            name = entry['directory']
            cards.append(f'<article data-text="{html.escape((group+" "+entry["title"]).lower(),quote=True)}"><a href="{name}/index.html"><img loading="lazy" src="{name}/thumbnail.jpg"><h3>{html.escape(entry["title"])}</h3></a><p>{entry["images"]} images. {html.escape(entry["description"])}</p></article>')
        sections.append(f'<section><h2>{html.escape(group)}</h2><main>{"".join(cards)}</main></section>')
    clips = ''.join(f'<article><h3>{prompt_id}</h3><p><a href="animated-mask-{prompt_id}/index.html">Moving mask and controls</a> / <a href="parameter-sequences/{prompt_id}-snake-cuts.mp4">Parameter cuts</a> / <a href="parameter-sequences/{prompt_id}-snake-fades.mp4">Parameter fades</a> / <a href="parameter-sequences/{prompt_id}-perlin-mix-loop.mp4">Perlin mixture loop</a></p><video controls loop muted preload="none" poster="animated-mask-{prompt_id}/images/003.png" src="animated-mask-{prompt_id}/moving-mask.mp4"></video></article>' for prompt_id in ['ribbon', 'forest', 'urban'])
    (ROUND / 'index.html').write_text(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Diffusion studies - round two</title>
<style>body{{font:16px system-ui;background:#12141b;color:#eee;margin:clamp(12px,3vw,36px)}}header,p{{max-width:95ch}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:20px}}article{{background:#1b1e28;padding:16px;border-radius:8px;min-width:0}}img{{width:100%;height:260px;object-fit:contain}}a{{color:#b9d1ff}}h2{{margin-top:48px}}h3{{font-size:19px}}input{{font:inherit;padding:12px;width:min(90%,500px);background:#202534;color:white;border:1px solid #5c6680;border-radius:6px}}video{{width:100%;max-width:512px}}[hidden]{{display:none!important}}</style>
<header><h1>Diffusion studies - round two</h1><p>{completed['generated_images']} generated images in {completed['studies']} study pages. Five themes span plain objects, an elder-god idol, a forest monument and urban magical realism. All generation PNGs are clean and carry metadata. This is a static review index; saved favorites and review status are future work.</p><p>Open a study for its original images, settings, masks or noise previews. Labels live in the page, not the generated pixels. Threshold/Perlin uses adapted historical formulas on modern SDXL. Moving-mask clips are independent image generations, not temporally conditioned video.</p><p><a href="validation.json">Verification evidence</a> / <a href="prompts.json">All prompts</a> / <a href="runtime.json">Runtime provenance</a></p><label for="filter">Filter studies</label><br><input id="filter" placeholder="Try forest, convergence, threshold or urban"></header>
<section><h2>Sequence previews</h2><main>{clips}</main></section>{''.join(sections)}
<script>document.querySelector('#filter').addEventListener('input',event=>{{const query=event.target.value.trim().toLowerCase();document.querySelectorAll('article[data-text]').forEach(card=>card.hidden=!card.dataset.text.includes(query));document.querySelectorAll('section').forEach(section=>{{if(section.querySelector('article[data-text]'))section.hidden=![...section.querySelectorAll('article[data-text]')].some(card=>!card.hidden)}})}});</script>''', encoding='utf-8')
    assets = {}
    for path in ROUND.rglob('*.mp4'):
        assets[str(path.relative_to(ROUND))] = hashlib.sha256(path.read_bytes()).hexdigest()
    (ROUND / 'video-hashes.json').write_text(json.dumps(assets, indent=2), encoding='utf-8')
    print('Grouped review index and full-color sequence exports complete')


if __name__ == '__main__':
    main()
