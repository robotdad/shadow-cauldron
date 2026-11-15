# Exploration direction

Agreed November 15, 2026.

Explore a prompt across samplers, schedules, steps, guidance and seeds. Show the
results in grids whose axes identify what changed. Prompt management and remixing
are useful. Recurring invented-character prompts are not the main objective.
InvokeAI is out of scope. No old application code needs to be reused.

A cross-run viewer is core scope. Browse overnight results, inspect metadata and
flag individual images or whole experiments as interesting, favorites or follow-up.
Track unreviewed results separately from generation state. See viewer.md for the
agreed needs and proposed first review flow; this viewer is not implemented yet.

Doctor Ghoul implemented sampler-by-steps grids, CFG sweeps and a 99-image
threshold-by-Perlin grid. The last pair were controls in its historical Invoke
implementation; equivalent names do not establish equivalent behavior elsewhere.

Start with local Comfy rendering and small recorded sweeps. Use the existing SDXL
checkpoint first. Additional promising model downloads are authorized. Qualify
each model and workflow rather than treating file presence as working inference.

Later studies can vary spatial noise fields and regeneration masks, including
stripes, checkerboards, gradients and soft shapes. Distinguish where regeneration
is allowed from the distribution and amplitude of the noise itself. Animate these
controls across frames or across denoising steps. A moving mask does not guarantee
coherent object motion.

The same image collection can be browsed as a grid or played as a sequence. Try
row traversal, snake traversal, favorites and shuffled selections, cuts and fades.
Retain ordering and timing so an interesting transition can become a finer sweep.

HyperFrames is a later two-way experiment. Generated images become motion-graphic
assets; rendered graphics become masks or other generation controls. Compare the
same animated pattern as direct graphics, an image reveal and a generation mask.

Dyad was busy at inspection. Do not interfere with its experiment. Windows owns
local Ducasse setup. Monad/Spark setup stays with the infra agent. Preserve Forge,
voice environments, original media and existing model paths.
