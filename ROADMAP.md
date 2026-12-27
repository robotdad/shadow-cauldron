# Shadow Cauldron · Experiments to try next

The first question is how a drawing becomes motion. Start with a still, change one rule, then compare what the rule does with what a model imagines.

## 1 · Play a geometry field

**Today** Geometry can supply a Compose mask. A field can vary its rotation, scale, center, phase and other parameters. Constructions can trace a drawing. Drift mixes images for discovery. Play field offers a scrubber, speed, looping, reverse and ping-pong, and Compose fields with saved masks can reveal another studio image through the moving mask. See [Round two](notes/round-two.md).

**Next**

- Offer a single row or a winding path through a grid and a way to commit a reveal as a new field.
- Keep the actual mask, noise or drawing aligned with each result. Label a cut, a dissolve and an independently rendered frame distinctly. A petal count alone may not predict a seamless loop across nested rings.
- Save paths as recipes with ordered image hashes, frame durations, easing and repeat behavior. Render short silent exports. Reopening a path should reproduce the timing without GPU work.

## 2 · Extend LTX motion studies

**Today** Hosted Motion renders 57-frame silent clips at 24 fps from a starting still or up to five ordered guiding stills on a guarded LTX worker, and **Compare motion** synchronizes an exact mask reveal, SDXL frames and an LTX interpretation in one clip. Frames can be paused and extracted back into Design or Motion.

**Next**

| Question | Control | LTX experiment |
| --- | --- | --- |
| Can an aperture breathe? | A vesica expanding over fixed stone | Start from one still and describe motion confined to the opening. Watch the corners for drift. |
| Can a pattern become light? | The exact mandala trace composited onto the wall | Where video conditioning is supported, vary its strength with a fixed seed. Does the model invent illumination, texture or camera motion? |
| Can a ritual close on itself? | An ordered ping-pong sequence | Test compatible endpoint controls. Inspect the join, then score rhythm and continuity separately. |

Scrub two takes together, inspect loop joins, and keep sound for a later experiment. Decide whether to preserve the drawing exactly in a final overlay or invite the model to reinterpret it.

## 3 · Extend Transform and Design

**Today** Hosted Transform takes a source, one optional reference, and up to eight independent or sequential Ideogram edits. **Design** adds instruction-based editing with Brush, Box, Lasso, Wand or Geometry selections, feathering, and versioned revisions through Image Design. The [upstream Ideogram documentation](https://github.com/ideogram-oss/ideogram4.6#readme) suggests these separate investigations.

1. **Palette and type.** Try one composition with a fixed title across four inks. Compare palette conditioning to a deterministic Print Room recolor. Mark spelling and layout drift by eye.
2. **New field from text.** Compare SDXL and Ideogram against one brief. Allow aspect ratio selection and a structured caption editor for layout, light and materials. Keep both the original request and the actual caption. Do not send private images to an external prompt service by default.
3. **Reference roles.** Try separate sources for subject, shape and material within the model's reference budget. Record order and hashes. Contrast a reference pattern with an exact layer.
4. **Larger final renders.** Measure peak memory and completion time before offering higher resolutions. Treat preview and final as related takes. Keep operational limits separate from upstream maxima.

## 4 · Conversational projects

**In source** [Pair a personal agent](notes/field-api.md#pair-a-personal-agent) and [start from a conversation](notes/field-api.md#start-with-an-idea). The artist can bring a feeling, a question or an image. The agent can lead from the first proposal through prompt writing, rendering, selection and branching. Named ideas keep the brief and creative direction separate from the SDXL prompt. Revisions appear in **In progress** and the concept follows the generated field into Creative history. An existing image link remains a direct way in. Disposable tests cover an empty studio, revisions, simulated worker results and a branch. Live rendering still needs verification.

Hosted Settings brings Curiosities into this loop. Collect a selected original and observation, then bring a retained still back into a personal study as a source, palette or guide. Preserve the library, reference and asset IDs, digest and observations in creative history. These roles describe intent. Automatic conditioning and project-wide retrieval remain future work. Browser approval lets the artist grant library access separately from rendering and review recent requests.

**Next** Group related ideas and fields around one evolving brief. Pin a comparison and keep a decision log showing which choices came from the artist or the agent. Borrow version and activity ideas from [Image Design Smart Tool](https://github.com/DavidKoleczek/image-design-smart-tool/tree/main/src/image_design/capabilities). Keep provider choices explicit. A private studio is never an implicit upload permission.

## 5 · Grow the public cabinet of examples

**Today** The static landing page and 37-lesson illustrated field guide live under `docs/` on GitHub Pages, with interactive lotus and sun studies and stripped public assets.

**Next** Keep curating reviewed exports as new studies land: pair one source with one clear intervention per example, keep a quiet view, technique reveal and reduced-motion still, and verify every exported asset is stripped of private URLs, embedded generation graphs, identities and host paths before publishing.
