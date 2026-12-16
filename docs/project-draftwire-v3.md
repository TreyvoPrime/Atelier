# DraftWire V3 — Autonomous Correction (experimental first slice)

## Scope

Use evaluated low vertices and raycast surfaces to discover support
relationships among explicitly declared candidates. Propose bounded vertical
drops for isolated floating static mesh props. Reject uneven/ambiguous
support, inadequate footprint, swept-bound interference, linked libraries,
incomplete geometry and inconsistent observations across sampled frames.
One candidate is applied per trial only after exact plan approval. Never
overwrite the input stage or alter final render settings.

## Local workflow

Use a reviewed checkout and the existing bpy 4.5.3 environment.
Inventory your stage using V1/V2 first. Copy the sample policy to
build/my-repair-policy.json and bind real object names. Only declare objects
authorized to move; never include rigged characters or assembled buildings.
Supports are separate, nonmoving candidate surfaces. Values are Blender world
units. Tolerance defaults to .01, max_drop to .25, and max_drop cannot exceed .5.

    $stage = "build/letter/stage.blend"
    $hash = (Get-FileHash $stage -Algorithm SHA256).Hash.ToLower()
    .venv/Scripts/python -m production.draftwire_v3 $stage --expected $hash --frames 1 48 96 --policy build/my-repair-policy.json --out build/dw3-plan

Inspect plan.json and its moves and approval_digest. No stage is written in
planning mode. To trial one proposed object, use identical inputs, a new
output directory, the reviewed digest, and its exact name:

    .venv/Scripts/python -m production.draftwire_v3 $stage --expected $hash --frames 1 48 96 --policy build/my-repair-policy.json --out build/dw3-trial --approve APPROVAL_DIGEST --object Crate

Optional --rules and --structure accept existing V1/V2 inputs and must be
identical between plan and trial. Apply requires complete audited geometry
(no explicit exclusions); hidden-render objects are still excluded by V1.
Choose actual frame numbers. Use 1–12 ascending distinct sampled frames.
Plan hashes include stage, native Blender version, geometry fingerprints,
rules, structure, observations and selected proposals. Every sampled frame
is evaluated before and after the same displacement. Candidate must reach
contact, preserve other evaluated geometry and introduce no changed/new
audit issue (except the expected support surface contact). Rejected trials
write failure.json and remove candidate.blend. Output includes top/elevation
sketch/audit pairs and full before/after JSON. SVG framing independently fits
each snapshot, so this is not pixel-aligned comparison.

On successful trial candidate.blend is a separate review artifact. The input
stage remains unchanged. invalidation.json names the old/new stage hashes,
edited object, validated frames and all declared shot IDs for review. It is
an advisory Accelerator handoff, not a renderer integration or permission to
reuse cached frames. Conservatively invalidate the old stage key and review
the entire sequence, including lighting/shadow/indirect effects.

## Qualification

Eight pure tests were executed on matching source: contact and uniform gap
planning, rejection of ambiguous/uneven support, swept obstruction checks,
multi-frame agreement, issue regression gate, invalidation and canonical
digest. Native synthetic end-to-end smoke authored; not run remotely:

    .venv/Scripts/python -m unittest discover -s tests -p "test_draftwire_v3.py" -v
    .venv/Scripts/python -m unittest discover -s tests -p "test_draftwire_v3_blender.py" -v

The native adapter and saved candidate must be qualified on the local host
before use in production. This is a conservative subset, not general
collision resolution or automatic architecture reassembly. It requires
explicit object/support allowlists. Low vertex contact is sampled and not
physical simulation; AABBs can reject valid moves. View-layer geometry,
hidden objects, external resources, animation outside selected frames,
render-mode modifiers, material effects, and indirect dependencies are not
certified. External dependencies are not pinned by the stage hash alone.
No automatic acceptance, final rendering, cache reuse or measured speedup.
