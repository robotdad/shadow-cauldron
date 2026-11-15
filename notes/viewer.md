# Experiment viewer

Updated direction. The viewer belongs outside this experiment project and covers
multiple media workflows. The shared authority is `C:\robotdad\media\MEDIA-REVIEW.md`.
Earlier notes below record the diffusion project's review needs; they do not imply
that the viewer is owned by or limited to diffusion experiments.

Agreed need, November 15, 2026. Not implemented. Existing per-run HTML pages are
temporary result displays, not the cross-run viewer described here.

The project will generate enough images that reviewing and selecting results is
part of the core workflow. Browse many experiments at a glance, including overnight
runs, then inspect individual images, metadata and comparisons without losing place.

User requirements include image and experiment favorites, interesting results and
follow-up flags, metadata inspection, and seeing which results have not yet been
processed/reviewed. Treat generation state and human review state separately.
A finished generation can still await review; a reviewed experiment can still have
follow-up work. Clarify any other meaning of processed when implementation needs it.

A proposed first flow is an unreviewed-runs inbox with representative thumbnails,
image counts and completion/failure state. Open a run to see its parameter grid,
inspect a full-resolution image alongside source and masks, examine embedded
metadata, and record review decisions without changing the generated pixels.
Support image-level and experiment-level favorite/follow-up/reviewed marks, optional
notes and filters. Keyboard navigation and preserving review position are useful
proposals, not yet explicit interface agreements.

Generated PNGs retain prompt/options/graphs and appropriate source/mask provenance.
Review decisions need durable storage across sessions. A local sidecar or small
database with export is a proposed implementation; browser-only temporary state
is insufficient. Keep review annotations separate from immutable generation
provenance and source media. Stable content identities should keep annotations
attached when files are relocated or grids rebuilt. Do not embed constantly changing
review state by rewriting original generated PNGs without a deliberate agreement.

Keep model execution separate from review so the library remains browsable when
Comfy is stopped. Preserve original full-resolution images and prior selections.
Review flags should later feed finer parameter sweeps and sequence selection.
No web framework, hosting model or full application architecture chosen yet.

## Devices

The user explicitly wants phone and iPad usability and is interested in TV use.
Design responsive, touch-friendly browsing and shared review state across devices.
On a phone, prioritize quick triage and full-screen inspection. Tablets have room
for grids and comparisons. A TV mode could emphasize large images, sequences and
simple directional/select/back controls. Those device-specific layouts are proposals;
TV support is exploratory, not a tested compatibility promise.

A browser-based viewer is a candidate because it can span these devices. Real-device
checks are required before claiming support. Phone/tablet access requires a deliberate
protected serving path; do not expose Comfy or add public listeners just to enable
review. The viewer can serve thumbnails/images and review state separately from
generation, with model controls kept out of a TV presentation experience unless
needed. No network or hosting changes are authorized by recording this requirement.
