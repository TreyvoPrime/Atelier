# Reserve migration — portrait release intake

This is an opt-in bridge for Part 9 (and later portrait projects), not an
automatic transfer of the old studio's WebGL or Canvas scenes. Preserve the
existing approved characters, species, rigs, proportions, materials, locations,
animation clips and voice identities. Export approved assets locally using
formats Blender supports; never generate a replacement merely because the
original is missing. Do not regenerate existing voice recordings. New lines
need actual reviewed recordings. No paid calls or automatic downloads.

## Before producing

1. Open the previous episode's project and identify the exact master assets,
   reference frames, voice profiles, audio stems and final continuity.
2. Use a local asset root and the intake manifest shape in
   benchmarks/reserve-intake-example.json. Every asset must have real path,
   hash, provenance, license and revision. Example data is not a clearance or
   a real asset. Record exact dialogue speaker/profile. Hash verification
   does not prove visual or rights equivalence.
3. Use Atelier's existing local importers and approved rig bindings to prepare
   a native EEVEE stage. This bridge does not build the scene, retarget animal
   rigs or convert the old engine automatically. Keep the original project.
   Use a packed stage; linked libraries and unsupported stateful sources
   are rejected. The source must already have the correct frame timing and
   portrait aspect, square pixels, and an existing camera for each shot.
4. Author an ordinary director plan with format "vertical-30", fps 30,
   all required camera/shot fields, explicit camera_object per shot, asset_ids
   for each shot, and asset_id on each audio cue. Use real data in the example.
   No cropping, speed conversion, silent dialogue replacements or new models.
   The Part 9 opening is Rue-only dialogue, no narrator; preserve the latest
   creator-approved script rather than inventing a new one. 
5. Run byte/plan preflight, with the expected SHA-256 of the trusted stage:

    $stage = "build/reserve-part9/prepared.blend"
    $hash = (Get-FileHash $stage -Algorithm SHA256).Hash.ToLower()
    .venv/Scripts/python -m production.reserve_board $stage --expected $hash --plan build/reserve-part9/plan.json --root build/reserve-assets --manifest build/reserve-part9/intake.json --out build/reserve-part9-board

No Blender import or render occurs until --execute is added. On execution,
one representative portrait frame per shot is rendered at 540x960 with
32 samples. A separate native stage copy is saved at 1080x1920/30fps and
the existing inspector/evidence gates are used. Existing inspector may block
materials or contact shadows from a different engine; resolve those on a
working copy, never mark them passed manually. Compare existing characters
to Part 8 reference stills and verify actual dialogue/camera motion before
approval. This is not a full motion review. A first-time portrait frame
render remains expensive.

## Render after review

    .venv/Scripts/python -m studio.edit build/reserve-part9-board --mode vertical-1080p

Inspect the board and technical evidence before accepting the exact stamp.
Use Accelerator V3 with the same mode and approval for missing-frame
planning and resumable review rendering:

    .venv/Scripts/python -m production.accelerator_v3 run build/reserve-part9-board --mode vertical-1080p --approved APPROVAL --cache build/reserve-v3-cache --report build/reserve-plan.json --runtime HOST_GPU_DRIVER

Execute with --execute --max-renders N, where N is the actual approved
new-frame budget. For a cheap motion review use the existing separate
sparse preview path on the reviewed stage; do not treat its held frames
as delivery. For final editorial/audio use the existing approved edit
and export route, not the V3 silent shot cache as a substitute for evidence.
Existing edit renderer is still the fallback and may repeat some work.
Use DraftWire before expensive renders for suspected contact/geometry issues.
No automatic reuse across modified stages.

Seven isolated format/intake tests passed using synthetic bytes and images.
They do not test actual assets, valid model/audio formats, rights, production
stage equivalence or Blender. Native bridge and integration changes still
require local qualification. No Part 9 footage rendered or original project
modified in this change. Do not claim the series migration is complete until
the actual old assets, animation bindings and portrait board are reviewed.
