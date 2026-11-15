# Spatial mask study, November 15, 2026

Completed run `runs/sdxl-spatial-masks-02` has eight images. Grid rows are vertical
stripes then checkerboard. Columns are denoise strengths 0.2, 0.4, 0.65 and 0.9.
Masks use 96-pixel cells at 768 square, with exactly half the pixels white. White
permits regeneration and black protects the encoded source latent. The source is
the earlier Euler/28-step/CFG6 observatory image, retained unmodified.

All cells use SDXL, Euler, normal schedule, 24 steps, CFG6 and seed20261115 with the
original prompt. This varies masked img2img denoise strength, which changes the
starting sigma schedule. It does not independently scale raw noise amplitude or
compare different noise distributions. VAE reconstruction and contextual effects
can change pixel-space boundaries; this is not a final pixel-preserving composite.

The clean grid is `grid.png`; `index.html` places labels outside the images and
links full-resolution originals plus source and mask previews. Individual outputs
have no drawn text. Each PNG embeds Comfy's graph in its prompt text chunk, plus
an experiment JSON text chunk with prompt, settings, checkpoint hash, revision,
exact submitted graph, source generation graph, and base64 PNG bytes for the source
and mask. A copied original PNG is self-contained for these input assets. The grid
also embeds the settings, ordered cell records, source bytes and both mask images.
Model weights are identified by hash, not embedded.

All eight PNGs decoded, matched external hashes and passed embedded-setting/graph
checks. Source and mask bytes extracted from the PNGs match the inputs. Binary
masks have exactly 50 percent white coverage. The 1024x512 grid decoded and its
metadata lists all eight cells. Grid visually inspected. Stronger regeneration
makes alternating regions more conspicuous in architecture and flowers. Creative
acceptance and exact preservation outside the mask are not claimed.

The first attempt, `sdxl-spatial-masks-01`, rendered one image before the verifier
rejected Comfy's additional LoadImage file fingerprints. That image and receipts
remain retained. Verification now allows only that added annotation while checking
all submitted graph fields. The successful run stores its exact runner snapshot.

Metadata can be stripped by conversions, editors or sharing services. Keep PNG
originals and external manifests/receipts. Old annotated grids remain as useful
prior revisions; text-free alternatives are `grid-clean.png` in both first-session
study directories. Their embedded metadata includes settings and per-cell graphs.
The general sweep runner now makes clean grids and embeds experiment metadata in
future individual PNGs. Existing source PNGs were not rewritten.

With local Comfy running, a fresh repeat uses the isolated Python environment.

```powershell
& C:\robotdad\media\comfyui-local\.venv\Scripts\python.exe .\scripts\mask_sweep.py --name my-mask-study
```

No new models, dependencies or custom nodes were installed for this study.
