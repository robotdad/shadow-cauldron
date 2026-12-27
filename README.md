# Shadow Cauldron

[Explore the illustrated field guide](https://robotdad.github.io/shadow-cauldron/guide.html) · [View the studies](https://robotdad.github.io/shadow-cauldron/)

A local studio for branching image experiments. See the [experimental roadmap](ROADMAP.md). Choose an image, explore variations in a field, then follow one result into another field. Geometry and Print room work on the CPU. SDXL adds image generation through a separate Python worker and ComfyUI.

**Start with the CPU studio below.** You can create a field, choose an image and branch from it without a GPU, model download or account. The [MIT license](LICENSE) covers the studio source. Models and generated collections are separate.

This is a research build. The [Linux pilot](notes/host-auth.md) supports personal and shared studios on a private network, with [password sign-in](deploy/personal-login/README.md). The pilot supports [signed studio updates](deploy/updates/README.md). For hosted SDXL, [configure outbound workers](deploy/workers/README.md) and choose Auto or a machine when starting or branching a field. Keep the workstation services on loopback.

See [agent and model setup](AGENTS.md), [design notes](notes/shadow-cauldron-ux.md) and the [local API](notes/field-api.md). Local URLs retain the original research directory name, diffusion-experiments.

## New CPU studio

The CPU studio uses Python 3.12, Pillow and NumPy. Start in a fresh checkout. Create and activate a virtual environment with the commands for your system.

**Linux or macOS**

~~~sh
python3.12 -m venv .venv
source .venv/bin/activate
~~~

**Windows PowerShell**

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

**All platforms**

~~~sh
python -m pip install .
shadow-cauldron init
shadow-cauldron serve
~~~

Open [Shadow Cauldron](http://127.0.0.1:8191/). Open **Fields**, select one of the six geometric studies, choose **Print room**, add **Pigment**, pick a palette, then **Save print**. Use **Edit layers** to revisit the recipe. Choose **Geometry** to construct a new plate. SDXL actions require the [optional worker setup](AGENTS.md#optional-local-sdxl-on-windows).

Initialize only once. On subsequent launches activate the environment and run `shadow-cauldron serve` from any directory. The installed app stores the catalog, settings and fields under `~/.shadow-cauldron`, separate from installed code. Use `shadow-cauldron --home "/path/to/library" serve` to select another library. Supply the same option before `init` for a new library or before `worker` when running a configured SDXL worker.

For a disposable studio, run `shadow-cauldron dev` and open [port 8194](http://127.0.0.1:8194/). Its fields disappear on exit. For live frontend development use `python scripts/dev_studio.py` in the checkout. Direct source launchers still use the checkout library by default. Keep one server and one worker per library.

The optional [Geometry assistant pilot](notes/studio-assistant.md) adds in-place previews, comparison, draft application and undo to the local studio. It uses Amplifier Agent with GitHub Copilot and is off by default.

The starter field is separate from the private research library. Never initialize over an existing archive. Study and video links below refer to the original installation.

### Platform support

The same wheel installed on Windows, Ubuntu under WSL and Apple Silicon macOS with Python 3.12. The installed Linux and Mac studios saved a CPU print, reopened it after restart and created a child field. Windows checks covered installed initialization and the source studio, including simulated queue operations. The optional Windows launchers in [scripts/windows](scripts/windows) use the ComfyUI environment by default. Windows NAS sign-in and the [Linux hosted pilot](notes/host-auth.md) use separate account providers. SDXL inference has been verified on the Windows reference workstation.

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
Shadow Cauldron is published at [github.com/robotdad/shadow-cauldron](https://github.com/robotdad/shadow-cauldron) with its static field guide on GitHub Pages.

## Reviewing and collecting

Choose **Quick guide** in a workspace for help without leaving the editor. The book
opens the searchable [Field guide](field-guide/index.html). With the studio running,
lessons use completed fields from the current studio, excluding the recycle bin.
In [Sampler](field-guide/index.html#sampler), hold steps fixed and switch fields.
In [Lotus mandala](field-guide/index.html#mandala), switch between ratio, depth and
phase. These pattern previews run on the CPU. Practice links open editable settings
and leave submission to you.

The original research library also offers recorded SDXL comparisons and the Ancient
Alive LTX scene 02 pair. Rebuild that catalog only with the original records present
using `node field-guide/build.cjs`. The recorded comparisons only draft notes.

For an explicit save to Curiosities, collect the selected original with the user's
reason and notes on the generation technique. Include the model, prompt, seed,
sampling or conditioning settings, relevant inputs, run and record path where known.
Keep observations distinct from recorded settings. Verify the collection receipt.
Routine browsing and favorites stay local.

## Live nested fields

Open [the live field](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html). Click an image and choose Generate
field, or hover and click +. Replay varies one or two settings in the parent PNG's recorded graph. This reuses the recipe, including the original source and mask for
edits. It does not feed the selected result back in as a new input image.

Pick a value in the new field and repeat. The diagonal arrow opens existing branches.
Use the path above the images to go back up, or find all fields in Experiments.
The [offline page](field-guide/field.html) retains the original gallery. Its saved
references and plans are separate from the live site's browser storage. Use Export
and Import in Experiments to move them. New plan records a proposal. Hosted Motion uses a connected LTX or H3 worker.

With the Windows SDXL setup, use these optional shortcuts in separate PowerShell terminals from the project directory. Start only the processes that are down.

- `.\scripts\windows\Start-Comfy.ps1` runs the local ComfyUI inference service on 127.0.0.1:8190.
- `.\scripts\windows\Start-Worker.ps1` runs the independent SDXL queue consumer. It uses the Comfy Python environment and has no listening port.
- `.\scripts\windows\Start-Field.ps1` serves the UI and local API on 127.0.0.1:8191.

Choose **From a prompt** on the Studio light table to start from text alone. A new 768 × 768 SDXL field uses an empty latent. The default gives eight distinct seeds from a random starting seed, holding the prompt and sampler settings fixed. Set the prompt, optional negative prompt, seed and sampler, then vary seeds, steps, guidance or samplers. **Seeds × steps** makes a matrix. The local GPU worker and checkpoint are required for rendering.

Use a separate terminal for each process. Run the worker once to enable queuing. After that, the web app can queue work while the worker is offline. The worker waits for ComfyUI to be idle before claiming a field in submission order. Studio shows the running field and waiting fields with links, counts and cancellation controls. Cancel queued work before it starts or stop a running field after its current image. The studio keeps queued jobs on disk and resumes unstarted jobs after a restart. Web restarts leave rendering alone. A replacement worker marks previously claimed, unfinished jobs interrupted to avoid duplicate submissions. CPU prints remain independent.

Choose **Samplers × steps** in **From a prompt** or **More variation settings** in the image branch editor to keep the same input and seed while comparing samplers down the rows and step counts across the columns. The default compares four samplers at 12 and 32 steps. Select a larger grid or edit the step counts and sampler checkboxes. **Ghoul · 8 × 8** uses the historical 10 through 300 step range. Toggle **Axis key** to hide the labels and **Zoom** to inspect larger tiles.

A prompt field picks a random seed at submission when the box is blank or zero. Seed sweeps count up from that first seed. Other comparisons share it across every cell. Saved fields and replay retain the actual seeds, including historical zeroes.

For image branches, **Make variations** starts in Evolve. Pick **Subtle**, **Full range** or **Bold** for eight redraws. **More variation settings** exposes the individual values, comparisons and larger presets. **Replay original** preserves the original workflow.
Choose Across and Down for a matrix. Values run left to right, then top to bottom.
The value inputs accept overrides. One axis allows 256 values, two axes up to 32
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

Star individual images in Personal to show a paired agent which takes you like. Ask it to [review your favorites](notes/field-api.md#review-personal-favorites). The agent can read that selection with a draft grant. Only the artist can change it.

For a hosted personal studio, [pair the agent CLI](notes/field-api.md#pair-a-personal-agent) under **Settings → Agents** with an approval link or a public code. [Start with an idea](notes/field-api.md#start-with-an-idea) or pick an existing image. The agent can develop the brief, try different directions and prepare the first field. Review drafts under **In progress** or allow the agent to start personal renders. This requires a studio release with pairing and idea support.

Use [the live field](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html) and select an image. Replay varies
the original recipe. Evolve starts from the displayed pixels. Compose lets you
paint an edit or protection mask, set a rotation center and vary its geometry.
The green preview shows the base mask. Axis settings override it per cell.

Use **Share → Copy link**, **Copy field URL** or **Copy draft URL** to work with an agent on
the same installation. Draft links save a snapshot without rendering. See the
[field API and CLI guide](notes/field-api.md) for exact interaction details.

On December 13, field-d05264d6cc63 varied radial copies and denoise on a painted
forest image. All four outputs preserved every zero-mask pixel. Field-77eda7bc84eb
replayed the fourth image exactly. Field-82f03e7da21b evolved it from its pixels.
The draft round trip preserved the settings and strokes. These are mechanical
checks. Artistic selection remains open.

## Finding your way back

In **Fields**, use **New field** to start with a prompt, geometry, a palette or an image. **Mixed fields** takes one random image from each field in turn. **Remix** makes a new arrangement. **Newest fields** puts recent experiments first, and **Catalog order** starts with the original studies. Open an individual field to see its experiment order.

**Drift** brings one image at a time into view from elsewhere in the filtered mix. At 1×, a change starts every 1.8 seconds. Choose 0.5× to 3× to change the pace. **Remix** keeps playback running. **Back** pauses and undoes a change. Opening an image stops playback. With reduced motion enabled, swaps skip the fade.

The full-screen button beside the speed starts Drift. Move the pointer or tap once to reveal the controls, then tap an image to inspect it. Press Escape or use the exit button to return. Browsers without full-screen support fill the tab instead.

**Studio** returns to the light table. **All images** clears field filters. **Source image** opens the work a field grew from. **Experiments** shows render progress and saved plans. The star keeps an image handy in the browser. **Collect** sends a copy and technique notes to a configured Curiosities library.

### In progress

Open Studio to resume or rename any number of unfinished prompts, image variations, layered prints, drawings, patterns, color studies, Design edits and Motion sequences. Design keeps the instruction, selection and feathering. Motion keeps the ordered sources, title, direction and destination. Compose drafts include editable brush and eraser strokes, the pattern and its placement. Edits autosave after a short pause. **Save draft** checkpoints immediately and **Save a copy** starts a separate version. Wait for **Saved to Studio** before closing a tab, especially with a large drawing or an unreliable connection. Resuming a draft never starts a render.

Drafts are private to the current account and studio, including in shared spaces. Use Studio on another device signed into the same server to pick up a draft. If another session has updated it, use **Save a copy** to preserve both versions. Drafts live under the server library's `runs/fields/work`. Include this folder in backups even when field output uses another disk.

### Recycle bin

Use the pencil beside a finished field in Studio or Fields to name it. Clear the name to return to the original title. The name follows the field across devices without changing its URL, prompt or branches. In a shared studio everyone sees the new name.

The bin icon moves a field or draft to the recycle bin. From an image, this affects its entire field. Check the image count before confirming. Open **Recycle bin** to restore or permanently delete individual items. There is no automatic expiry. Removing a shared field affects browsing for everyone in that studio. Only its creator can move it.

The bin hides fields from browsing while keeping the files, links and branch history intact. It does not revoke access. Permanent deletion removes the field directory. The server protects imported originals, active jobs, archives and fields referenced by other fields, work items (including binned drafts) or saved draft links. Browser-only bookmarks, stars, plans and local recipes are outside that check.

## Layered prints

An ordinary image opens with the original alone. Add Pigment for a color map, Geometry for a pattern, Construction for a drawing, or Finish for a surface treatment. Layers apply from bottom to top. Move a finish below a drawing to keep the ink sharp. Cancel in either editor returns to the same print. Compare reveals the source.

Select a layer and choose **Vary this layer**. For a Construction, pick a figure first. **Preview variations** keeps the other layers and figures fixed. The first tile is your current print. Tap a tile to adopt it or save the entire field. Each result can reopen as editable layers or become a flattened source. **Evolve in SDXL** saves a print and opens generation settings.

## Palettes and color fields

Open [Palettes](http://127.0.0.1:8191/diffusion-experiments/field-guide/studio.html?palettes) from the studio to try five-color harmonies without a source image. Choose a starting hue or shuffle, then tap a strip to see it on a rosette. Edit individual stops or reverse the order.

Choose **Vary colors** on an image or vary a palette from the Print room. The first tile uses the base palette. Seven more vary hue, temperature, saturation or pigment balance. Image maps dark to light pixels through the five stops with 86% tint by default. Geometry uses a fixed pattern. Current print keeps the Print room settings. Tap a tile to inspect or save its colors and choose **Use as base** to start a new comparison from that tile.

**Generate field of 8** saves the whole comparison. **Compare colors** on the saved field reopens the same eight palettes. Switch the surface to see them on another image or geometry. Geometry alone uses the studio's source record for ancestry and branching defaults without including its pixels.

In Constructions and the Print room, **Explore palettes** samples the image locally or starts from a color. **Opposite** rotates the strongest sampled hue by 180 degrees. **Contrast along line** in Constructions compares candidate inks against the lightness of the original pixels along the selected path. This estimates contrast before any other ink or transparency is applied.

Star a strip to reuse it in Library. The 32 most recent stars stay in this browser and studio, limited to the current session for hosted accounts. Saved artwork records its applied colors independently.

## Constructions

Open an image in Fields and choose **Draw & trace**. Drag from a center to a vertex, or choose Freehand and draw a stroke. Add up to six figures and use Trace to watch the lines appear in sequence. Scrub the timeline to inspect a crossing.

Tap a line to select it. Repeated taps at an intersection cycle through the figures. Drag the line to move the whole figure. The numbered buttons also select figures by ink and shape. **Isolate** hides the other figures for editing and tracing. Saving still includes the full drawing.

Generate field keeps the first drawing and makes seven variations of the selected figure. Order changes the number of sides or points, Rotation samples a turn between adjacent vertices, and Radius changes the scale. Ink keeps the geometry fixed and varies the selected figure’s color. Open any result in Constructions to replay and edit its layers over the original. The browser animates the trace. The CPU saves still PNGs up to 1600 pixels on the long edge.

## Geometry

[Open Geometry](http://127.0.0.1:8191/diffusion-experiments/field-guide/geometry.html)
to explore harmonic ratios, nested polygons and recursive partitions without
running SDXL. Click a pattern to dive into one ratio, download its PNG, use it
as a mask or add it to starting noise. From the image inspector, Geometry keeps
the selected reference. Copy field, pattern and draft URLs work on Ducasse.
Use **Tile size** to compare one, two or four patterns across, or **Fit row**
to see every ratio. Open a pattern and tap **Enlarge** to hide the controls.
**Lotus mandala** varies petal count, breadth and ring rotation. Try the inlay,
seams and nodes separately. **Explore palettes** colors the whole field. Pick a
pattern to compare eight color variations or download a palette PNG.
See [geometry recipes and controls](notes/field-api.md#geometry-fields).

### Cross-model experiments

[Between Woods](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-a49724ac05e7) connects a local SDXL geometry study to an OpenAI reference edit and [two local variations](http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html?run=field-bf1a89655061). Select an image and open Creative history to revisit the source, conversation and prompt. See [reference edit registration](notes/field-api.md#bringing-a-reference-edit-into-the-field) for the import procedure.

## Previously saved recipes

Incantations are on hold. Use **Saved recipes** in Studio if this browser contains saved versions. Existing recipe links still open. For new work, branch from an image or start with Geometry or Print room.

Saved incantations, names and links back to the recipe live in this browser on this origin. Prints and run records live in the local library. **Copy recipe URL** includes the prompt, notes and source reference in plain text. Treat these links as private. They depend on a matching library.

## Transform an image with Ideogram

In a personal studio with an Ideogram worker connected, select an image in Fields and choose **Transform**. Describe what to change and what to keep. Enter one line for a single edit or eight variations. With several lines, choose **Independent** to edit the original each time or **Sequence** to pass each result to the next step. Reference image & field name lets you pick another image or paste its studio link. Call the original image 1 and the reference image 2.

The results arrive in a new field. **Make variations** still uses SDXL. The [Transform API](notes/field-api.md#ideogram-transforms) supports two setups. The local owner can run an operator-configured adapter. Hosted personal studios use enrolled pull workers and keep queued jobs, inputs and results on the server. You can close your browser after submission. Model weights, machine credentials and the adapter are separate from this repository. Review [Ideogram’s model agreement](https://github.com/ideogram-oss/ideogram4.6/blob/main/model_licenses/LICENSE-IDEOGRAM-4-6-NON-COMMERCIAL) before enabling it.

### Comparing imported edits

In an imported edit series, open a result and press **Hold for source** to see its immediate input. Release to return to the result. Keyboard users can focus the button and hold Space. For a sequence, Creative history shows the steps that led to the selected frame. Branching or collecting an image preserves that path.

## Field storage and Curiosities

On the hosted studio, open **Personal → Settings → Curiosities → Connect home library**. The [host installation](deploy/library/README.md) gives each artist a private `~/Curiosities` folder. Choose a default collection and test the connection. Collect preserves a selected original with technique and observation. Browse by text or collection and import a still into a new private field. Choose source, palette or guide and say what to carry forward. The imported copy records its origin and can be branched after disconnecting.

**Creative preferences** sets the motion model, SDXL worker, variation count, sampler, guidance and steps for new work. **Studio** shows storage counts and links to the bin, devices, sign-out and available administration tools.

### Workstation storage

The gear in the top bar opens **Settings**. **Storage** shows the configured destinations. The default is local `runs/fields`. Keep personal paths in `shadow.local.json` in the library directory (beside this README for source launches). See [the example](config/shadow.example.json). Every key is optional. Edit the existing file rather than overwriting it. Restart the studio when the queue is idle. The worker and model directories stay where they are.

- `fields` chooses an existing dedicated folder for new field directories including images, thumbnails, graphs, inputs and receipts. Use an absolute path accessible to the studio process, such as `//server/share/Shadow Cauldron/fields`. `SHADOW_FIELDS` overrides it. Leave it unset for local storage. ComfyUI's own output, working inputs, the original catalog and draft links stay local.
- The original local fields remain available. When switching away from another location keep it in `archives`, a list of previous field folders. A field ID must occur only once. Old field and image links are independent of the drive. These directories are trusted, single-studio storage. Do not point multiple running servers at them. Complete the queue before changing paths. If a configured folder is missing, reconnect it before starting. No files are migrated. An outage during a render can interrupt it. Inspect receipts before retrying.
- `curiosities` points to an existing Curiosities library containing `library.sqlite3`. `SHADOW_CURIOSITIES` takes precedence, then this file, then `CURIOSITIES_LIBRARY`. Use the existing local library folder when it is already synchronized. The CLI must be on PATH or specified by absolute `curiosities_cli` or `SHADOW_CURIOSITIES_CLI`. `collection` sets the suggested collection. Use the installed tool's supported storage and backup practices.
- On an image, **Collect** opens a preview. Edit the collection and observation, then **Save to Curiosities**. This retains the original PNG including its embedded metadata, with a project note containing prompts, settings, hashes, ancestry and a local link. A star is browser-only. An unchanged retry uses the same receipt ID. A partial receipt does not confirm the original.
- Run `python scripts/check_storage.py` for an isolated test. It uses temporary roots, and when the CLI is available it also checks a disposable library.

## Personal and shared studios

Use the studio menu to switch between **Personal** and **Shared**. Shared has its own URLs under `/shared/`. Opening both in different tabs is safe. The studio in the URL determines where a prompt, print or branch will land. All members of this one shared studio can see, download and branch from all shared work, including work shared before they joined. Only the creator can cancel or stop a job. All studios use the same serial GPU queue. The queue display only includes fields in the current studio.

Use **Share** from the image inspector or clip player. **Save PNG** and **Save MP4** create a file on your device. **Share via device** appears where the browser can send that file to another app. **Copy image** or **Copy frame** places pixels on the clipboard where supported. **Copy link** preserves the existing access permissions.

In Personal choose **Add field to Shared** on a finished field, or **Share → Add image or field to Shared** on an image. Review the count and optionally write a prompt. Each share creates an independent field containing new PNGs. Private text, earlier fields, masks, workflows, settings and embedded metadata stay out of the copy. Visible text in the image remains visible. The host retains a private origin record. Evolve, Compose, geometry, or print from the shared image. Replay becomes available on new diffusion descendants. Shared descendants include their own prompts, settings and ancestry. There is no automatic sync or recall.

### NAS sign-in on Windows

The workstation endpoint at http://127.0.0.1:8191/ retains direct owner access for the local operator and CLI. Anyone who can reach that port can act as the owner. Reserve the computer and filesystem for trusted operators. Never forward this port, the worker or the files. The separate member endpoint at http://localhost:8192/ requires sign-in and is also loopback only. No LAN or Tailscale listener is configured. Use separate browser profiles for different users. Local stars, plans and recipes remain in the browser after sign-out.

To enable the member endpoint add a `studios` object to the existing ignored `shadow.local.json` and restart when all studios are idle. Example with fictitious accounts and a private SMB home share

  ```json
  {
    "studios": {
      "owner": "artist",
      "members": ["collaborator"],
      "nas": "\\\\fileserver\\personal_folder",
      "libraries": {"collaborator": "D:/Collections/Collaborator"}
    }
  }
  ```

Use lowercase NAS names. The owner receives the historic archive and configured Curiosities library. Changing owner transfers that access. Other members see a new personal area with generated geometry starters. Member library mappings are optional, require host access and never inherit the owner's destination. Do not reuse account names for another person.

Use a trusted Windows host, a trusted NAS with guest access disabled and a share accessible to the invited users. This checks SMB account access, independent of the NAS web UI and its MFA. Windows uses a temporary outbound logon and explicitly connects to the configured share, checks the connection name and opens the directory. The server handles the password transiently. Never put passwords in configuration, URLs, or agent messages. Sessions expire after eight hours or on server restart. Remove a member in configuration and restart to revoke access. Before any remote deployment address TLS, authentication, session protection, resource limits and the trusted host boundary.

Run `python scripts/check_studios.py` for disposable HTTP isolation and branching tests using simulated identities and a simulated GPU worker. Test NAS sign-in separately on the target Windows host.


## Running the local renderer

The studio and worker must use the same checkout and field roots. The web app validates recipes and persists the initial field. The worker builds graphs, stages inputs, renders and writes progress after each image. Both processes coordinate through local OS file locks under `runs/worker`. Keep that directory local. Pending tickets are a disposable index rebuilt from field manifests when the worker starts. One renderer per checkout is supported. Two checkouts must never share a writable field root.

Check `GET /api/worker` for worker presence and the workstation-wide active count. Check ComfyUI separately on port 8190. To take the renderer down, wait for the active count and Comfy queue to reach zero, then stop the worker terminal. A web-only restart can leave the worker running. Restart both after changing storage paths or the queue format.

`python scripts/check_queue.py` exercises coordination in a disposable library. `python scripts/check_live_worker.py --render` makes **four real images** in two new personal fields, verifies their receipts and links, and leaves both in the library. It requires an idle worker. Never repeat an uncertain submission without inspecting its saved field first.

See [deployment and worker plan](notes/deployment.md) for the proposed connection between the hosted studio and GPU workers.

## Hosted pilot and disposable development

See [Machine accounts and the hosted studio pilot](notes/host-auth.md) for the isolated Linux service, local development on port 8194 and verification steps. Keep hosted and workstation data separate. Never forward the workstation endpoints or mount a hosted data root into the development server.

## License

Shadow Cauldron is available under the [MIT License](LICENSE). See [third-party notices](THIRD-PARTY-NOTICES.txt) for the InvokeAI attribution. Model weights and external runtimes are distributed separately under their own terms.

## Motion

Choose **Motion** in the main navigation or from a hosted field. Select an opening still, add guides from the current studio and reorder them with the arrows. **Preview order** cycles through the images without starting a render. Both renderers use a square center crop and make silent 512 × 512 clips at 24 fps. Drafts can be prepared without a worker.

- **LTX 2.5** is the default. Use one to five images with one direction for the whole movement. The result is 57 frames. Existing drafts and Compose comparisons keep using LTX.
- **H3** takes two to five images. Describe each movement between consecutive images. **Loop to first image** adds a prompt for the return. Use the first guide only once. Reordering remembers the words attached to each ordered pair, so you can move images back without losing your work. Check the duration before rendering. Three guides give 4.46 seconds open or 6.38 seconds looped.

Shared inputs default to personal output. Choosing Shared publishes the directions too. Use **Share → Add to Shared** from a personal clip to share only the video and poster.

**Save original MP4** downloads one take. On a finished H3 loop, **Watch join** starts just before the wrap. Step through with Previous and Next or change playback speed. Pause and choose **Start here**, then **Export MP4** for one to three complete passes from that frame. The original stays in the field. Moving the start frame uses CPU encoding and keeps the same motion. See [H3 worker setup](deploy/h3/README.md).

Pause a clip and choose **Edit frame** or **Use frame as guide** to save a still in your personal studio and open it in Design or Motion. Choose **Edit guides** when the original sequence is available. **Make another take** starts fresh from the opening still.

## Compare motion

Open a completed single-axis Compose field of 2–16 frames in a personal hosted studio with an LTX worker. Choose **Make motion**, pick the reveal image, preview its movement and describe the motion. **Compare motion** synchronizes the exact reveal, the existing SDXL edits and a silent LTX interpretation. See [worker and API setup](notes/field-api.md#hosted-motion-comparisons).

## Design with local models

Choose **Design** from the navigation or open it from a hosted still. Type an instruction and choose **Apply edit**. Use Brush, Box, Lasso, Wand or Geometry to limit the change. Erase, Invert, Undo and Clear refine the selection. A blank selection means the whole picture. Ideogram proposes an edit from your text and the original. Identify the subject in the text. The worker blends the proposal inside your selection, saves a revision through Image Design and returns it to My studio. The result reopens for another edit. Compare with previous and Reuse selection work across revisions.

The model sees the full picture. Adding a subject to a small, empty area can miss the selection. No external agent, cloud provider, PNG transfer by hand or API key is needed. See [the field API](notes/field-api.md#local-design) for worker setup.

From Geometry, Print room or Constructions, **Open in…** saves a rendered still for Design or Motion. Print room can render the visible composite or the base with a selected layer. Return to the original draft to keep editing its layers.

## Optional Image Design exchange

Open a personal or Shared still and choose **Design**. Compare related images with the slider. For external revisions, expand **Image Design** and choose **Download PNG**. The clean file omits prompts and generation metadata. Keep its original filename for the optional [Image Design](https://github.com/DavidKoleczek/image-design-smart-tool) bridge. From a source checkout with uv, use these commands with your actual paths and downloaded filename.

```sh
uv run scripts/design_bridge.py send studies/tide.png downloads/sc-HASH.png --workspace my-art
uv run scripts/design_bridge.py revise studies/tide.png edited.png --workspace my-art
uv run scripts/design_bridge.py return studies/tide.png out --workspace my-art
uv run scripts/design_bridge.py compare studies/tide.png revisions --workspace my-art
```

Send starts a local Image Design history. Revise makes the supplied PNG the current version. You can also work directly in Image Design. Return writes a separate PNG, optionally from an earlier version with --version v2. Compare exports saved versions that differ from the first import. In Design, select one or several PNGs, compare them, describe the chosen change and save it to your personal studio. The original and the local history stay intact. The browser also accepts an ordinary still PNG selected by hand. Check the parent preview carefully when using unnamed files.

The bridge uses a pinned Python 3.13 library without cloud extras. No provider login or remote model calls are needed. Keep the local workspace, including .image-design and .shadow-cauldron, private. Only the selected file and your note return to the studio. The browser checks the parent hash in bridge filenames. This is a manual exchange, not proof of authorship.
