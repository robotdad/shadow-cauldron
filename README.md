# Shadow Cauldron

A local studio for branching image experiments. Choose an image, explore variations in a field, then follow one result into another field. Geometry and Print room work on the CPU. SDXL adds image generation through an optional, separately installed ComfyUI worker.

The original research directory and local URLs retain the name diffusion-experiments. See [agent and model setup](AGENTS.md), [UX review and incantations](notes/shadow-cauldron-ux.md), [publication review](notes/publication-review.md) and [local API](notes/field-api.md). This is a working research build. Reusable multistep incantations, hosted providers, remote workers and shared access remain proposals.

## New CPU studio

From a fresh checkout on Windows with Python 3.12, use PowerShell in the project directory.

```powershell
py -3.12 -m venv .venv
$env:SHADOW_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $env:SHADOW_PYTHON -m pip install -r requirements-studio.txt
& $env:SHADOW_PYTHON scripts/check_studio.py
& $env:SHADOW_PYTHON scripts/init_studio.py
.\Start-Field.ps1
```

Open [Shadow Cauldron](http://127.0.0.1:8191/). Select one of the six geometric studies, choose **Print room**, change a color, then **Save to field**. Use **Edit print** to revisit the recipe. Choose **Geometry** to construct a new plate. SDXL actions require the [optional worker setup](AGENTS.md#optional-local-sdxl-on-windows).

Initialize only once. On subsequent launches set SHADOW_PYTHON again or run `.\.venv\Scripts\python.exe scripts/field_server.py`. The starter field is separate from the private research library. Never initialize over an existing archive. Study and video links below refer to the original installation.

## Research history

Local image-generation studies began November 15, 2026.

The goal is to explore parameter spaces and browse labeled grids, then use selected
images as sequences. This carries forward Doctor Ghoul's experiments, not its code
or InvokeAI dependency. Shadow Cauldron was an unfinished attempt to return to this.

- `notes/setup.md` records the isolated local runtime and model paths.
- `notes/exploration.md` records the direction agreed in conversation.
- `notes/experiment-plan.md` tracks agreed coverage of the three Ghoul studies and newer experiments.
- `notes/threshold-perlin-reference.md` documents the historical formula adaptation.
- `notes/round-two.md` indexes 335 images, all seven study families, clips and verification.
- `notes/viewer.md` records the cross-run browsing and review requirements, not yet implemented.
- `notes/first-session.md` indexes the first 19 images and checks.
- `notes/controls.md` maps old controls to installed Comfy nodes.
- `notes/spatial-masks.md` records the stripes/checkerboard study and PNG metadata policy.
- `notes/stark-mask-controls.md` records the simpler sphere comparison with unmasked controls.
- `scripts/` contains small local experiment runners.
- `runs/` retains graphs, receipts, original outputs, grids and previews.

Keep every run in a new directory. Preserve failures and useful earlier revisions.
Shadow Cauldron is the current working name. Publication remains undecided.

## Reviewing and collecting

Open [the interactive field guide](field-guide/index.html) locally. It uses recorded
SDXL comparisons and the Ancient Alive LTX scene 02 pair. Rebuild its catalog with
`node field-guide/build.cjs` from this project. The guide only drafts notes.

For an explicit save to Curiosities, collect the selected original with the user's
reason and notes on the generation technique. Include the model, prompt, seed,
sampling or conditioning settings, relevant inputs, run and record path where known.
Keep observations distinct from recorded settings. Verify the collection receipt.
Routine browsing and favorites stay local.

## Live nested fields

Open [the live field](http://127.0.0.1:8191/). Click an image and choose Generate
field, or hover and click +. Replay varies one or two settings in the parent PNG's recorded graph. This reuses the recipe, including the original source and mask for
edits. It does not feed the selected result back in as a new input image.

Pick a value in the new field and repeat. The diagonal arrow opens existing branches.
Use the path above the images to go back up, or find all fields in Experiments.
The [offline page](field-guide/field.html) retains the original gallery. Its saved
references and plans are separate from the live site's browser storage. Use Export
and Import in Experiments to move them. New plan and LTX remain planning only.

After a restart, run these from the project directory in separate PowerShell
terminals if the corresponding listener is down.

- `.\Start-Comfy.ps1` runs the existing offline SDXL worker on 127.0.0.1:8190.
- `.\Start-Field.ps1` serves the UI and local API on 127.0.0.1:8191.

The server runs one field at a time. Steps starts with 16 values, seeds with 64.
Choose Across and Down for a matrix. Values run left to right, then top to bottom.
Adjust values accepts overrides. One axis allows 256 values, two axes up to 32
each. The 16 seeds by 16 steps preset starts with the parent seed. Times are
rough estimates from 768px local runs and exclude cold start and other GPU work.
The Ghoul presets reuse historical ranges with today's model and sampler choices.
The diagonal arrow and inspector both support diving from a cell. At high density
use the inspector. The field uses thumbnails for new results and opens original
PNGs for inspection. Stop after current
leaves the active Comfy job alone. Closing the page does not stop generation.
Wait for completion before stopping either process with Ctrl+C. No startup task.
After interruption, verify the queue and retained receipts before trying again.
The server marks unfinished jobs interrupted on restart and never resubmits them.

Each runs/fields/<id>/field.json records the parent path and hash, axis, values,
state and completed children. Images, metadata, exact graphs, submission records
and histories stay alongside it. Keep the whole ancestry. Browser backup only
covers saved references and plans. Run scripts/check_fields.py with the local
Comfy Python to verify hashes, lineage, settings and receipt presence.

On December 13, 2026, the forest fine noise study produced field-364659757918
(steps), field-ae9a41089192 (samplers at 16 steps) and field-fa66ddb6f1cd
(seeds at DPM++ 2M). Checked all 335 originals and 13 descendants. The live UI
showed partial results, completed the fields and reopened the chain after reload.

## Branching and agent access

Use [the live field](http://127.0.0.1:8191/) and select an image. Replay varies
the original recipe. Evolve starts from the displayed pixels. Compose lets you
paint an edit or protection mask, set a rotation center and vary its geometry.
The green preview shows the base mask. Axis settings override it per cell.

Use Copy image URL, Copy field URL or Copy draft URL to work with an agent on
Ducasse. Draft links save a snapshot without rendering. See the
[field API and CLI guide](notes/field-api.md) for exact interaction details.

On December 13, field-d05264d6cc63 varied radial copies and denoise on a painted
forest image. All four outputs preserved every zero-mask pixel. Field-77eda7bc84eb
replayed the fourth image exactly. Field-82f03e7da21b evolved it from its pixels.
The draft round trip preserved the settings and strokes. These are mechanical
checks. Artistic selection remains open.

## Geometry

[Open Geometry](http://127.0.0.1:8191/diffusion-experiments/field-guide/geometry.html)
to explore harmonic ratios, nested polygons and recursive partitions without
running SDXL. Click a pattern to dive into one ratio, download its PNG, use it
as a mask or add it to starting noise. From the image inspector, Geometry keeps
the selected reference. Copy field, pattern and draft URLs work on Ducasse.
See [geometry recipes and controls](notes/field-api.md#geometry-fields).

### Cross-model experiments

[Between Woods](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-a49724ac05e7) connects a local SDXL geometry study to an OpenAI reference edit and [two local variations](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-bf1a89655061). Select an image and open Creative history to revisit the source, conversation and prompt. See [reference edit registration](notes/field-api.md#bringing-a-reference-edit-into-the-field) for the import procedure.
