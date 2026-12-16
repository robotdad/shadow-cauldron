# Shadow Cauldron · UX review

## Recovery follow-up · 15 December 2026

The In progress shelf replaces the single return link below. Private drafts survive closing a tab. A disposable studio test reopened two prompt studies and a painted, inverted mask in a fresh browser context. It also exercised named drafts, print layers, drawing figures, patterns, recipe settings, color controls, the field bin and permanent removal. The remaining device check is to switch away from a freshly painted mask on a physical phone and confirm the last stroke was saved. The confirmation in the editor is the reliable checkpoint.

## Artist walkthrough · 15 December 2026

The first visit should answer three questions. What can I try with this image? What will change? How do I get back? Leave the artwork uninterrupted and answer those questions at the edges of the field and in the selected image.

| Journey | Friction observed | Change |
| --- | --- | --- |
| Start with an idea | “New field” assumed the artist knew what a field was. The first form asked about seeds and schedulers. | From a prompt explains the result, starts with eight variations and groups the model controls under Fine-tune. |
| Change an image | The tools were named for processes. The branch editor opened with a grid of numbers. | Draw & trace, Vary colors and Make variations describe the result. Three strengths lead into precise controls. |
| Explore a branch | At phone width, Filters hid the identity of the field and the route to its parent. | Keep a short title and Source image above the images. Back closes an inspection entered from a grid. Forward restores it. |
| Explore a pattern | The first phone screen was almost entirely settings. Opening a print could select an unrelated image. | Show patterns first. Layer on an image opens a source chooser when necessary. |
| Try combinations | Automatic effects and full-page pickers made experiments feel irreversible. | Start with the source alone. Apply or cancel a layer, undo, compare, then preview variations with the other layers fixed. |
| Step away | The artist could lose their place after visiting Studio. | A scoped Resume link returns to the last visual study in this tab. Saving a recipe or a result is still the durable path. |

### Checks and open questions

The local Chromium walkthrough used 390 × 844, 820 × 1100 and 1366 × 844 viewports. At each size it exercised prompt defaults, field history, parent navigation, strength controls, sampler comparisons, Compose, cancellation, color previews, drawing and recipe recovery, print recovery and the pattern-to-print chooser. A separate saved print test checked a four-layer composition and eight changes to one star. No SDXL jobs were submitted during the walkthrough.

The highest remaining risk is leaving an unfinished prompt or painted mask. Resume holds only one study. An artist may also expect a star to save a permanent copy. Watch an artist try to keep one piece and find it again the next day. Check the drawing handles, scrolling near the canvas and the on-screen keyboard on physical iOS devices. Test a shared-studio handoff separately with two accounts. These observations are an expert review, without a participant session or screen-reader test.

## Earlier review

13 December 2026 · Local checkpoint `d5efe6c` · Findings and design proposal

**Keep the images together. Make the sequence of decisions available on demand.** The best moment in the current studio is opening the image of an instrument and seeing the sequence of drawings, prints and transformations that led to it. That sequence could become an editable incantation someone can use again.

## Walkthrough and scope

I used a separate browser tab on the running local installation, with a 1265 × 720 desktop view and a 390 × 844 viewport. I opened [the 24-print study](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-a05d6c8c7465), moved between prints, inspected ancestry, previewed a 32 × 32 branch, tried Compose, canceled it, opened New plan, and followed Inspect geometry → Make a colored print → Image field. I checked Experiments and keyboard navigation in All images. I submitted no jobs and saved no new artwork. This is an expert walkthrough on a populated library. It cannot establish how Jay or a first-time artist will use it. The narrow viewport tested layout, not physical touch or a screen reader.

## What to preserve

- The uninterrupted wall lets small material differences emerge. Leave notes, prompt text and favorite counts off the artwork.
- A keystroke moves between large images. The selected image can travel through Geometry and Print room. The Image field link reopened my selected print.
- Creative history supplied recognizable thumbnails across very different generations. The Print room divider made the difference between two states immediately visible.
- Compose correctly disabled generation before I supplied a mask. The large preset showed a count and an estimated time before submission. Keep those safeguards and make their meaning clearer.

## Findings in priority order

| Priority | What I encountered | Change to test | Acceptance check |
| --- | --- | --- | --- |
| First | All images opened on 552 works. The prominent New plan led to Draft, Ready and Archived and only Save plan. To run something I had to inspect an image. | Offer Start from geometry, Start from an image and Open incantation from one Create menu. Call a prose-only plan a Note. Keep a visible route to existing work. | A newcomer can predict whether the next action writes a note, saves a recipe or runs a job. A clean library works without the creator's archive. |
| First | The plate was copper and turquoise in Geometry, grayscale at the noise input, then verdigris on entering Print room. Geometry alone still displayed a source comparison. | Show the selected shape once alongside four labeled uses. Preview the actual input for Mask, Starting noise, Colored print and Overlay. For each, state whether source pixels and colors travel. | Before running, an artist can answer “Will the blue from the preview be in my input?” Show a color swatch only when color is used. |
| First | The print field said Finish × Palette. Six hues were visible. The four finishes were hard to identify without opening cells. The inspector title gave a percentage without naming its role. | Add an optional axis key. On focus, hover or tap show a single readout above the grid, such as “Cyanotype · Flat · Overlay at 72% opacity”. Show appearance changes separately from SDXL settings. | Compare the same palette across finishes without opening four dialogs. Turning off the key leaves a pure image wall. |
| First | At 390 px wide the first tile started near y=518. Six columns gave roughly 65 px per image. A compact 24-image field used less height than the controls. | Collapse navigation and ancestry to a single current-field title, parent thumbnail and expandable path. Offer Fit matrix and Inspect at size. Preserve coordinates when zoomed. | First image within 160 px of the top at 390 × 844. A 16 × 16 matrix can be explored without losing row, column or parent. |
| First | Enter on tile 3 → Right → Escape left focus on the document body. Tab returned to tile 1. The close handler rebuilds the tile list. | Restore focus by stable image ID after updates. Return to the last viewed image and preserve scroll. If removed, choose its nearest surviving neighbor. | The same sequence focuses tile 4, including after a background field update. |
| Next | Evolve displayed Base denoise 0.55 while Denoise itself was the across axis. A large preset estimated 1,024 images and roughly 100 minutes. Switching to Compose returned to six images. | Show a fixed-versus-varying summary close to Run. Disable overridden controls or label them as overridden. Preserve mode-specific choices. Offer a small proof without losing the large field. | Counts, location, estimated time and input changes are visible before committing. A proof retains the intended full grid as a draft. |
| Next | A single print offered Save locally, Download PNG, Edit print, Add another layer and Generate field. Print room separately offered Save to field and Evolve in SDXL. | Separate Star in this browser, Save print to library, Save incantation, Export image and Collect in Curiosities. Mark original PNGs as including records where applicable. | A person can predict what exists after changing browsers, what can be re-edited, and what leaves the machine. Never imply that starring or copying a note collected it. |
| Next | Experiments used long paths with repeated “seed · Noise mix” and short run IDs. The inspector placed two “Geometry · SDXL” thumbnails together with different inputs. | Let artists name studies. Use an output thumbnail, short title, current status and latest decision. Expand history to show input roles and technical identifiers. | Find a named field and distinguish copied settings, sampled colors, masks and actual pixel ancestry. |

## Proposed language and form

**Shadow Cauldron** is the studio. **Field** is where you look. **Incantation** is the reusable recipe for how a field is made. **Geometry** and **Print room** are tools within that process. **Run** is one execution. Keep literal action labels such as Preview, Save incantation, Generate 16 images and Stop after current. Use the theme where it helps someone remember an idea.

An incantation is more than a prompt. Preserve its ordered steps, input roles, settings held fixed, variations, author notes and an optional title. On reuse, show which ingredients are missing and let the artist substitute a new source. A run records exact inputs, model identity, seed, execution location and results. Revising the incantation should leave earlier work intact. Draft links already support part of this workflow. There is no reusable multistep editor today.

### An example worth prototyping · The second sun

1. Draw one large circle. Set a smaller circle tangent to it, then repeat the division. Show the compass centers and let the artist move the second center around the first.
2. Make a colored print from the construction. Vary six palettes across and four finishes down. This produces 24 CPU prints.
3. Pick one. Interpret the colored pixels with local SDXL, varying denoise across five values. Show what stays fixed. The original drawing is still available.
4. Reapply only the original seams with Screen at 56%. Drag the comparison line to see where the imagined object departed from the drawing.
5. Save the incantation. Reuse the sequence with a different ratio or with colors sampled from a forest. Keep the first object and its ancestry intact.

This adapts the existing [colored plate](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-925ace77fc3f), [five interpretations](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-11eb6a1e80b9) and [seam overlay](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-edb701d53e25). The proposed 24-print step before diffusion is a new variation. The existing 24-print field starts from an SDXL result.

### Sacred geometry as a working method

[Jay Kruse's panels](https://www.jaykruseart.com/) and [artist statement](https://www.jaykruseart.com/about-the-artist-copy) suggest a useful discipline. A small number of proportional decisions organize the surface and its materials. The following constructions are our proposal. They do not claim to reconstruct his method or assign spiritual meanings to his work.

- **One center.** Begin with a point, circle and radial divisions. Reveal the construction in stages. Let one ratio control the relation between the inner void and outer ring. Show the resulting change in negative space.
- **Two centers.** Offer a second compass point and compare tangent, overlapping and equal-radius intersecting circles. When each center lies on the other's circumference, the lens is a vesica piscis. Let the artist select that lens as a mask, then compare it with the two outer crescents.
- **A repeated division.** Carry the same ratio into a smaller ring or subdivided panel. Let an artist lock the underlying construction and vary whether the lines become seams, gaps, metal or light.
- **Visual identity.** Use the two arcs and their meeting points for a small original makers' mark. Keep the canvas charcoal and controls restrained. Use a warm brass accent for a selected action and cool mineral color for a comparison, with text or shape to carry the same information. Keep ornamental lines outside the image area. Make construction overlays optional and absent from exports unless deliberately applied.

## Access, collaboration and next test

The current browser talks to a local app. Show **This computer · CPU** for printing and **This computer · SDXL** for local generation. Only show an available destination when it is configured. Distinguish the artist's browser, the library host and the rendering worker. A future collaborator could use a browser while another machine renders. No special hardware should be needed to inspect a shared field.

A future private collaboration view should start with an explicitly selected project, a clear identity and read-only access. Treat permission to submit a job as separate. Offer clean images by default. Keep private notes, local links, original input media, unrelated fields and provider credentials out of collaborator responses. No Tailscale access or external model provider is enabled by this review.

For the next test give an artist an uncaptioned field and ask them to find the same palette in two finishes, make a new design using one region, predict what is sent to the model, and return to the exact parent. Ask them to save a reusable process, then describe what another person would receive. Record their predictions, first clicks, backtracking and recovery. Test the three plain terms Field, Geometry and Print room alongside Incantation before adding further thematic language.

## Follow-up on this review

The subsequent local changes adopt the working name, label print opacity and geometry-only coverage, restore focus on close, and add an isolated six-study starter library. A browser retest of Enter on tile 3, Right, Escape restored tile 4 in both the five-image denoise field and All images. The private library's Print room completed a 768 px preview. A clean source export with only Pillow and NumPy passed the starter checks. This does not cover a fresh GPU install or a collaborator session. The compact mobile layout, suggested creation flow, shared access and incantation editor are still design proposals.

## Contextual guide review

Use one sentence below the workspace navigation to explain what the visitor can do.
Keep the current destination visible in navigation. Reserve a second heading for an
actual section or artwork. Quick guide opens over the editor. The book opens the
whole searchable guide.

Check a fresh studio and one with completed work at phone and desktop widths.

- Open Incantations. Check the recipe explanation and the single active navigation label.
- In Geometry choose Lotus mandala, open Quick guide and change Ratio to Phase.
  Close it and check that the original pattern selection is intact.
- In Sampler choose a grid, change the fixed step count and follow an example back
  to its field. Check Steps in the other direction. Recycled fields should be absent.
- With no matching field, try setting up a study. Inspect the editable settings before
  submitting. A starting thumbnail identifies an automatically suggested source.
- Open help inside a prompt, a layer and a mask. Escape should close just the guide.
  In a fresh library, historical topics still explain the concept without broken media.
