# Shadow Cauldron · Experiments to try next

The first question is how a drawing becomes motion. Start with a still, change one rule, then compare what the rule does with what a model imagines.

## 1 · Play a geometry field

**Today** Geometry can supply a Compose mask. A field can vary its rotation, scale, center, phase and other parameters. Constructions can trace a drawing. Drift mixes images for discovery. The research archive has moving-mask, Perlin-mix and sampler traversal exports. These are independent frames. See [Round two](notes/round-two.md).

**First study** Pick a lotus mandala, use it as a mask on a doorway, keep the source, prompt and seed fixed and rotate in five-degree increments. Watch the black and white mask beside the regenerated stone. A second pass varies the phase between rings. A third uses the same geometry as starting noise. Which feels like light sweeping over the surface, and which seems to move the stone itself?

- Play field now offers a scrubber, speed, looping, reverse and ping-pong. Compose fields with saved masks can reveal another studio image through the moving mask. Open frame branches from the generated image. Next, offer a single row or a winding path through a grid and a way to commit a reveal as a new field.
- Keep the actual mask, noise or drawing aligned with each result. Label a cut, a dissolve and an independently rendered frame distinctly. A petal count alone may not predict a seamless loop across nested rings.
- Save paths as recipes with ordered image hashes, frame durations, easing and repeat behavior. Render short silent exports. Reopening a path should reproduce the timing without GPU work.

## 2 · Let LTX interpret the same study

The separate Blender layout study is an archive comparison. A scene editor is unnecessary for this direction. First qualify the installed LTX model and available conditioning modes on one guarded worker. Add clips to field storage with a poster, duration, frame rate, source hashes and generation receipt. Never require video capability on a still-image worker.

| Question | Control | LTX experiment |
| --- | --- | --- |
| Can an aperture breathe? | A vesica expanding over fixed stone | Start from one still and describe motion confined to the opening. Watch the corners for drift. |
| Can a pattern become light? | The exact mandala trace composited onto the wall | Where video conditioning is supported, vary its strength with a fixed seed. Does the model invent illumination, texture or camera motion? |
| Can a ritual close on itself? | An ordered ping-pong sequence | Test compatible endpoint controls. Inspect the join, then score rhythm and continuity separately. |

Start with three short silent takes. Scrub two versions together, inspect the join, and branch from a recovered frame. Keep sound for a later experiment. Decide whether to preserve the drawing exactly in a final overlay or invite the model to reinterpret it.

## 3 · Extend Transform

Today the hosted editor takes a source, one optional reference, and up to eight independent or sequential edits. The [upstream Ideogram documentation](https://github.com/ideogram-oss/ideogram4.6#readme) suggests these separate investigations.

1. **Palette and type.** Try one composition with a fixed title across four inks. Compare palette conditioning to a deterministic Print Room recolor. Mark spelling and layout drift by eye.
2. **New field from text.** Compare SDXL and Ideogram against one brief. Allow aspect ratio selection and a structured caption editor for layout, light and materials. Keep both the original request and the actual caption. Do not send private images to an external prompt service by default.
3. **Reference roles.** Try separate sources for subject, shape and material within the model's reference budget. Record order and hashes. Contrast a reference pattern with an exact layer.
4. **Larger final renders.** Measure peak memory and completion time before offering higher resolutions. Treat preview and final as related takes. Keep operational limits separate from upstream maxima.

## 4 · Conversational projects

Borrow the version and activity ideas from [Image Design Smart Tool](https://github.com/DavidKoleczek/image-design-smart-tool/tree/main/src/image_design/capabilities). Keep a short creative brief, a pinned comparison and a decision log for a family of fields. Let a user paste an image link, inspect a proposed recipe, run it, steer the next branch and return to any previous result. Use the same scoped API for the interface and the agent. Keep provider choices explicit. A private studio is never an implicit upload permission.

## 5 · A public cabinet of examples

Build a static, opt-in gallery from reviewed exports. Pair one source with one clear intervention per example. Show a reference beside its interpretation, a sequence beside independent edits and a moving mask beside its result. Include a quiet view, a technique reveal and a reduced-motion still. Strip private URLs, embedded generation graphs, identities and host paths. Publish only approved artwork with appropriate rights and a portable recipe.
