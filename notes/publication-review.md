# Publication review · 13 December 2026

**Decision proposed** — Keep developing locally. Run a first-use UX review and prove a small portable edition before announcing a public alpha. Preserve the existing working setup as a reference installation.

The product is a local studio for exploring images in fields. Choose an image, change one or two things, follow a result into another field, and recover how you got there. A field can come from mathematics, traditional image processing, diffusion or an external edit. That shared workflow is what should survive reorganization.

## What was checked

At commit `72f7d83` plus the working tree, before adding this review, the project had 24 tracked files, two tracked modifications and 21 untracked files. No Git remote was configured. The application code under field-guide, its launcher, server, API client, composition, geometry, printing, import and field checks were untracked. The generated catalog was also untracked. The repository is separate from the media workspace.

- Local check_fields.py passed for 335 catalog images, 22 fields and 217 descendants. It checked existing receipts, hashes and relationships, including pixel reconstruction of the print outputs. It did not re-run all diffusion jobs.
- check_lab_math.py passed the 18 clamp cases, two Perlin reference sizes and noise checks. It needs a local historical InvokeAI tree and Comfy installation.
- Node syntax checks passed for the guide scripts and builder. Git diff whitespace checks passed on tracked changes. Those checks omit untracked changes.
- Copied the tracked working files and all non-ignored untracked files into an isolated temporary directory. With the local interpreter, the catalog loader registered 335 entries but found zero files. The Node builder stopped at missing runs/round-02-main. Without catalog.js the Python loader raised FileNotFoundError. This is a source-only simulation on the existing workstation, not a fresh OS install.
- No publication, license selection, dependency clearance, secret audit, GPU portability test or independent usability study was performed.

## Release blockers in order

1. **Recoverable source.** A checkout of HEAD misses the new application. Make a reviewed, local-only checkpoint of the owned source and tests. Inventory generated and private material first. Keep runs, catalogs built from private runs, local configuration, receipts, browser backups, runtime shims with personal paths, models and logs out of the release tree. Preserve the existing run archive independently. Verify a restore, including parent images and original inputs. Do not rewrite the existing history to prepare a public tree.
2. **A working first launch.** [The builder](../field-guide/build.cjs) requires the historical run and sibling LTX receipts. [The server](../scripts/field_server.py#L46) parses JavaScript as storage. [Print room](../field-guide/print.js#L4) defaults to one private study. Replace this dependency with an empty library plus an optional tiny generated geometry example. Loading the gallery, making a geometry print, saving it and reopening it must work without SDXL or previous runs. Make LTX examples optional. Provide a useful empty state and let the user choose a reference explicitly.
3. **Portable installation.** [Start-Comfy](../scripts/windows/Start-Comfy.ps1), [model configuration](../config/model-paths.ducasse.yaml) and [sweep](../scripts/sweep.py#L18) assume a specific filesystem. The custom node bootstrap lives outside this checkout and names the local path. Provide example configuration, a minimal dependency manifest, explicit node installation and a diagnostic command. Report missing optional features in the UI. Keep the existing launchers working through local overrides.
4. **Release contents.** The existing [third-party notice](../THIRD-PARTY-NOTICES.txt) identifies the InvokeAI adaptation. There is no root license declaring terms for the project. Decide those terms separately. Review the source, dependencies and proposed examples for redistribution. Inspect a clean release tree and its history for personal information. A public sample should use invented inputs. Avoid sharing the local server or its data as a public demo.
5. **Private and public exports.** [Submission records](../scripts/round_two.py#L53) embed experiment data in PNGs. [The field worker](../scripts/field_server.py#L308) can carry creative history and embedded inputs. [Imported edits](../scripts/import_edit.py#L67) preserve conversation context. Give users separate pixel-only and reproducible exports. Verify the former by decoding its metadata and checking that no paths, user text, thread links or source images survive. Keep original files unchanged.

## Code worth keeping and boundaries to improve

- Preserve immutable source files, content hashes, per-cell recipes, submission intent and history, local URLs, draft-before-start and the CPU rendering functions. Keep using the same operations for the browser and agent. No framework rewrite is indicated.
- Extract the shared Comfy client and receipt writer from round_two.py and sweep.py. Currently the live service depends on experiment-specific scripts and mutable runtime globals. Let historical runners call the shared code after compatibility tests pass.
- Split field_server.py by responsibility. Storage owns the catalog, job files and indexes. The experiment service owns validation, planning and lifecycle. Rendering adapters own SDXL, geometry, print and imported images. HTTP owns route handling and responses. Keep the existing URLs resolving during migration.
- Use a versioned image record with an explicit kind and input roles such as pixels, recipe, geometry, mask and palette. [The print path](../scripts/field_server.py#L423) currently marks a local print as imported to suppress replay. A geometry-only print still gets an image parent, even though it uses no source pixels. Distinguish the source of defaults from a pixel ancestor. Track the sampled palette's source by hash and resolve it in the inspector. Keep old receipts readable. Test migration on copies.
- Print saves run synchronously outside the SDXL job lifecycle. A failure before persist can leave a directory without a field manifest. Stage new print data and record completion or failure. Isolate malformed manifests at startup. Give users a recovery action without automatic resubmission.
- [Field](../field-guide/field.js), [Compose](../field-guide/compose.js) and [Live](../field-guide/live.js) rely on ordered global scripts. Introduce small modules for routing, API access, state, rendering and controls. Centralize the parameter list and limits. Keep user-supplied text out of HTML strings. Preserve the offline guide explicitly or document a transition to local serving.
- [The current grid](../field-guide/field.js#L51) builds all tiles and checks all jobs per image for children. [Polling](../field-guide/live.js#L293) sends counts for every job and receives job metadata even when idle. Benchmark a 16 × 16 field inside a 10,000-item synthetic library, with multiple tabs, before changing storage. Index children by parent, page results, then add a revision cursor if needed.

## Suggested layout after the first usable slice

| Area | Responsibility |
| --- | --- |
| app/ | Shared image records, field lifecycle, storage, HTTP and CLI |
| app/renderers/ | Geometry, print, SDXL, reference import |
| web/ | Field, inspector, geometry and print interfaces with shared controls |
| experiments/ | Historical runners and optional example builders |
| tests/ | Small synthetic fixtures, contract tests and browser journeys |
| docs/ | Getting started, underlying concepts, API and contributor guide |
| Outside the release tree | Local library, profiles, research journal, machine paths and models |

These are responsibility boundaries. Moving files first would break the current launcher and custom node paths. Freeze the URL and receipt behavior with tests before moving code.

## UX review to run before settling the product structure

Keep the wall visually quiet. In the inspector, show what changed, what stayed fixed and which inputs contributed. Existing documentation describes Replay near the top and explains other branches later. New users need the distinction at the decision point. The broader cross-media review workflow remains a separate effort per [viewer notes](viewer.md).

Give a first-time artist the tasks below with no coaching, then repeat with an experienced local model user. Record first click, predicted effect, completion, surprises and recovery. These are proposed tests, not observed user failures.

| Task | Evidence of success |
| --- | --- |
| Start with an empty library and make a colored pattern | Can get a first result and explain whether a model ran |
| Keep the pixels of an image while changing only one region | Can choose Compose and predict what a black mask protects |
| Compare starting noise, a visible layer and image-to-image | Can say what the model saw and which stage supplied color |
| Run a small field, then inspect a large one | Can predict count, stop work, find progress and recover the selected cell |
| Follow a descendant back through several operations | Can identify the exact parent, see the changes, and return to the same grid position |
| Keep and share a result | Can distinguish a browser star, saved print, draft, local URL, Curiosities note and shareable file |

Also test keyboard-only operation, narrow screens, focus after dialog changes, and behavior with an unavailable worker. Keep LTX planning separate from runnable choices until it works end to end.

## Recommended sequence

1. Preserve the source and verify library recovery. Run the UX walkthrough on the current build before changing navigation.
2. Prove the smallest public slice on a clean checkout. Generate a pattern, color it, make a palette field, reopen one print and export a clean PNG. No private runs, GPU or neighboring repositories.
3. Add the optional SDXL adapter. Verify a tiny branch, planned versus actual count, cancellation, interrupted work, mask preservation, URL round trip and older receipts. Test using a separate profile.
4. Review naming, license, dependency notices, example rights and the exact release tree. Publish only after explicit approval.

## Naming direction

**Shadow Cauldron** is my proposed working title. It carries the earlier project's history and fits the mixture of media. Pair it with **A local studio for branching image experiments**. Keep Field, Geometry and Print room as places within it. Credit Doctor Ghoul in the project history. Alternatives are **The Branching Darkroom** for a descriptive studio name and **Afterfield** for a shorter name. These are creative suggestions. Availability and trademark clearance have not been checked.

