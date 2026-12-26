# A studio assistant for Shadow Cauldron

Proposed 2026-12-26 against `b601c1b`. Local Geometry pilot implemented from the plan in `238c0d7`. Fields, Compose and hosted access remain future work.

## Try the local pilot

Keep the normal CPU studio interpreter. Use a second interpreter with the versions in [requirements-assistant.txt](../requirements-assistant.txt) for Amplifier. The local test used Python 3.13.11 for that child. Start the dev studio from the checkout with a Copilot-compatible credential already in the process environment. The tested variable was `GITHUB_TOKEN`. Do not paste credentials into a brief or store them in the checkout.

```powershell
$env:SHADOW_ASSISTANT_PYTHON = 'C:\path\to\assistant\Scripts\python.exe'
$env:SHADOW_ASSISTANT_MODEL = 'gpt-6.1-terra'
python -B scripts/dev_studio.py
```

Open [harmonic curves](http://127.0.0.1:8194/diffusion-experiments/field-guide/geometry.html?family=harmonic&rows=4) and choose **Assistant** or open any plate and choose **Ask about this plate**. Try “Keep the ratio and amber lines. Show four phases.” Then “Use the third one, vary depth through 2, 4 and 6.” Select a thumbnail to compare. **Apply to draft** uses Geometry autosave. **Undo change** restores the previous plate while the selection remains current. Copy the pattern URL to keep a drawing beyond the disposable session. Stop with Ctrl+C. Leave `SHADOW_ASSISTANT_PYTHON` unset on the normal server to keep the feature off. Sol is an explicit model override, `gpt-6.2-sol`.

This is a trusted loopback pilot. Local processes can use the dev endpoint, so never forward it. Only the private dev or workstation owner studio can enable it. Each request opens an inherited socket pair to a short-lived [Amplifier process](../scripts/plate_agent.py) with a temporary home. No listening agent port. Its sole tool proposes one to four settings on one axis. The agent has no source editor, shell, file, web, delegation or render tools. This limits model actions. The child still runs as the local OS user. Hosted isolation and service credentials are separate work.

Copilot receives typed text, limited recent dialogue, numeric and categorical Geometry settings, the latest ordered proposal and a short guide. No automatic inclusion of images, palettes, private filenames, cookies or other library content. The user can type private information into a brief, so review pasted text. The studio keeps up to eight turns in memory per conversation, expires idle conversations on access after 30 minutes and scopes them by studio, user, session and a random tab key. **Clear** drops studio history. The local service accepts one active turn and 40 attempts per hour. A failed request leaves the draft unchanged. A validated tool submission can survive a failed closing reply with a visible warning.

### Local evidence, 2026-12-26

- Run `python -B scripts/check_assistant.py` with 8194 free for disposable HTTP, scoping, expiry and validation checks. Optionally append the path to a Playwright Python interpreter with Chromium installed. The scripted browser check passed at 1280×900, 1024×768, 390×844 and 360×740, including a fractional draft reload, undo, selection change, interrupted reply and offline recovery. These are simulated viewports. iOS and its software keyboard still need hardware testing. The CPU checks in `check_dev.py` and `check_studio.py` also passed.
- With the environment above, `python -B scripts/check_assistant_live.py --copilot` sends six synthetic briefs. Earlier versions repeated inspection calls and lost a reply on a provider failure. Another run saw an unavailable engine. Supplying the plate up front and retaining completed tool submissions made the interaction more robust. The final run passed four exact proposal comparisons and two text-only refusals, inspected for meaning. Times ranged from 12.8 to 19.3 seconds. No automatic retries, model switch or guarantee of reliability.
- With the disposable server running, a Playwright interpreter running `scripts/check_assistant_browser.py http://127.0.0.1:8194 --copilot` exercised one real Terra turn through the editor, compared 22.5° with 15°, applied and undid it. The worker was offline and unconfigured. No GPU use or hosted changes.

## Original design and next steps

## What an artist sees

An **Assistant** button beside Quick guide opens a conversation next to the work. Keep the wall uncluttered when closed. On a wide screen or landscape tablet, resize the artwork into the remaining space. On a phone, use a bottom sheet with a small preview state and a full conversation state. Preserve the selection, zoom, unsent text and scroll position across open, close and keyboard changes. Return focus to the invoking control. Announce proposal and job state changes without reading every streamed token.

The artist can start empty, type a sentence or paste a longer brief worked out with another assistant. No special syntax. The context line names the studio, selected plate or cell, and what will leave the studio. Start with the request and necessary settings. Offer **Include preview** separately, off by default, only after the provider and model support it. Show the actual reduced, metadata-free preview before sending. A new selection follows the editor unless pinned. A prior proposal always points to its original selection.

### A first conversation

1. Open a 3:2 harmonic plate at 15°. Ask for four phases with the same amber ink, line weight and depth. The studio supplies a bounded description of the plate. The assistant knows the ratio from the editor.
2. See four proposed plates at 0°, 22.5°, 45° and 67.5°. Render just those thumbnails through the geometry endpoint. This is a focused comparison within the assistant, independent of the larger Geometry grid. The validator accepts fractional phase and the grid uses it. Verify that applying and reopening a draft preserves it too.
3. Tap a thumbnail. See it in place, compare with the original, then **Apply to draft** or dismiss. Applying uses the editor's normal controls and autosave with a reversible change. No GPU request. A follow-up such as “use the third one, vary depth” refers to that exact ordered proposal, even after the user scrolls.
4. Ask to use the chosen curve as a mask on a particular still. Show which image supplies pixels, which plate supplies the mask, the changes and the destination. Offer **Open in Compose** with the settings filled in.
5. For a render, show the validated count, worker choice, private destination and preview. The artist uses the existing **Start** action. Report actual progress, then link back to the resulting field. Keep the assistant usable when no worker is available.

If the request needs a missing feature, explain the gap and offer a supported step. A plate can demonstrate a frequency ratio today. Audio synthesis, Worlds, Scores and importing Curiosities selections are separate proposals.

## Where authority lives

One integrated surface, two processes. Keep the [studio container](../deploy/compose.yaml) offline. Add a small isolated Python service running [Amplifier Agent](https://github.com/microsoft/amplifier-agent) on the host, reachable only through a dedicated private Unix socket. The studio calls it over that socket. Only the assistant service needs provider egress. No additional public routes or device setup.

- **Studio.** Add authenticated conversation and proposal routes behind the existing [hosted session checks](../scripts/hosted_server.py). The server derives user, personal or shared studio, read-only status and permissions. Bind each conversation to that user and studio, including conversations about shared work. Recheck on each action. Never pass session cookies, sign-in codes or storage paths to the model. Keep underlying account and worker APIs private.
- **Editor.** A shared component in the [studio shell](../field-guide/shell.js) gets a small adapter per editor. Read selection, serialize allowed settings, preview a patch, apply it and undo. Keep a private, versioned proposal with source identity, hash, editor version and ordered variants. Reject stale proposals when the source, account or settings change. Offer to recalculate. Render assistant output as text and studio-owned controls only.
- **Agent.** Register an [explicit tool list](https://github.com/microsoft/amplifier-agent/blob/main/docs/concepts/tools.md). Start with explain a guide topic, inspect current selection, propose geometry variants, propose an editor change, validate a field and read the current job's status. Pass only selected, scoped data. Use a bounded turn protocol with typed requests and results, no arbitrary URL or method forwarding. No built-in tools, automatic skills, smart tool discovery, MCP servers, delegation, shell, file tools, web, source mounts, NAS mounts, Docker socket, deployment or worker credentials. Verify the underlying Copilot runtime also exposes no ambient tools.
- **Execution.** The studio validates every request against its own schemas, capability checks and limits. The agent cannot run arbitrary code, change the application, grant itself access or turn prose into an approval. Reserve submitting, stopping, sharing, collecting and deleting for explicit studio controls. Check approval against the reviewed recipe and actor. Never replay an uncertain submission. Reconcile with the persisted job first.
- **Memory.** Start with ephemeral agent turns backed by a short private studio conversation and proposal history. Scope identifiers server-side, limit retained context, provide a clear action and expire idle history. Keep saved work independent. Cancel pending turns on sign-out or account change. Avoid prompts, images, tokens and private URLs in logs. Limit turns, tool calls, preview count and spend per member.

## Provider and service identity

Use GitHub Copilot through Amplifier Agent. Start with GPT-6.1 Terra. Confirm the actual model identifiers, tool calls and entitlement with the deployed provider. Compare GPT-6.2 Sol on the same briefs if Terra loses references, changes fixed parameters, invents capabilities or cannot repair rejected plans. Select Sol deliberately in configuration if needed. Do not retry failed submissions or switch models on authentication or capacity errors.

Aim for one host-managed Copilot configuration so an artist only signs into Shadow Cauldron. For the owner pilot, establish the credential type and scope on the owner's workstation without printing it. At deployment, provision only a compatible, appropriately scoped Copilot credential through the host's secret mechanism. Keep it out of the browser, repository, service image, agent context and logs. Verify rotation and revocation. A provider credential never determines whose studio is open.

Before enabling a second artist, confirm whether the selected Copilot credential permits serving multiple users. GitHub describes [per-session identities](https://docs.github.com/en/copilot/how-tos/copilot-sdk/setup/multi-tenancy) and [organization-funded installation tokens](https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/server-to-server-tokens). Verify account eligibility and short-lived token refresh through the pinned Amplifier provider. If central funding is unavailable, keep the pilot owner-only until a supported identity arrangement is chosen. No silent use of another member's personal credential.

## Build sequence

1. **Geometry on a disposable library.** Add the shared entry, tablet panel, phone sheet, current plate context and four-up proposal. Use scripted responses for the first UI check. Exercise comparison, undo, keyboard access, reload, expired sessions, changed selection and two simultaneous users. No model or GPU needed.
2. **Connect Amplifier.** Pin the library and Copilot provider separately from the studio. Add the limited socket protocol and bounded tool handlers. With owner access, try Terra on the worked example, a pasted brief, a correction, an unavailable feature and an attempt to edit source. Check what reaches the provider. Disconnect the assistant and confirm the rest of the studio still works.
3. **Branch real work.** Add Fields and Compose with the [existing APIs](field-api.md). Resolve lineage, validate masks and use plan before Start. Preserve generated seeds. Image branches can use draft links. Prompt-only work needs an editor proposal or In progress save because the draft endpoint requires an image. Test duplicate taps and interrupted requests with a simulated queue. Add real rendering only when compute is available and requested.
4. **Private hosted pilot.** Coordinate socket ownership, service secrets and the [signed update allowlist](../deploy/updates/README.md) with the host owner. Verify a separate test deployment, feature-off rollback, account isolation, provider limits and iOS keyboard behavior. Enable the owner first. Bring a second artist in after checking Copilot funding, network access and personal/shared isolation independently. Keep project notes and credentials out of release bundles.
5. **Expand from actual use.** Add Print room, Design and Motion adapters in that order if useful. Give outside collaborators a short public guide to describing intent, fixed choices, variations and desired output. Keep screenshots optional and private details out of examples.
