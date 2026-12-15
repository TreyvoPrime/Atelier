# Atelier Reserve RC1 — Part 9 production handoff

Candidate only. Use the branch checkpoint and the creator's complete Part 9
directive as the authority for story and assets. Do not substitute example
assets or skip technical/artistic reviews. No narrator. Preserve the established
look, all three community submissions, Blue's rescue, the cliffhanger and the
permanent Little Dragon exclusion. No automatic paid calls or downloads.

## 32-shot planning baseline

benchmarks/reserve-part9-timing-rc.json is a 98-second, 2,940-frame draft at
30 fps. It preserves the supplied eight scene time windows. Individual shot
durations and world labels are provisional. Align to actual audio and review
shot 32's exterior/cavern inserts and end card as editorial subshots. This
file is not the full director plan or an asset manifest. Do not assume a
scripted shot is already animated or that the example is final.

## Local reusable collections

Use existing licensed/owned packed .blend libraries with named collections.
Each world has exactly one authored collection instance; the collection is
appended once and reused whenever the matching world is active. Crowd and
performance instances share the source collection geometry and authored
animation data. Use existing rigs and already-authored idle, walking, flying,
breathing or reaction collection variants. Species/action labels are a
contract, not a retargeting operation. Identical collection instances share
animation time; use separately authored variants for differing phases. There
is no automatic motion synthesis, LOD selection, collision-safe movement,
terrain placement or live memory unloading. Different world collections can
remain resident. Test actual render visibility of instance collections, rig
dependencies, animation and lighting at every transition. Use the existing
character_importer crowd helper for separately qualified independent NLA
phases. Keep foreground hero characters in the manually authored base stage
or use reviewed performance collections. No procedural replacement models.

Copy benchmarks/reserve-rc-example.json, replace every placeholder and use
the real timing/asset data. Each instance position, yaw, scale and
world-unit crowd footprint radius is authored by the operator. The 600
instance cap counts all instances, including worlds; the 128 record cap
counts library records. Crowd footprint comparisons check XY overlap for
simultaneously active instances, not actual animated geometry or ground.

    .venv/Scripts/python -m production.reserve_rc preflight --spec build/reserve-rc.json --root build/reserve-assets

Use a trusted base stage with matching portrait dimensions, 30 fps, exact
timeline, existing shot cameras, appropriate base lighting and any authored
hero motion. No old worlds duplicated in the base. Run a plan first:
    .venv/Scripts/python -m production.reserve_rc stage build/base.blend --expected BASE_SHA --spec build/reserve-rc.json --root build/reserve-assets --out build/reserve-rc-stage

Review the digest, then repeat with --approve DIGEST to append/instance
collections into a separate candidate.blend. The adapter rejects common
stateful modifiers and unpinned external resources. Run DraftWire and normal
inspector/board review on that candidate, not the original. Existing inspector
may not fully enumerate instanced meshes/lights; manually inspect and
qualify this before delivery, never fake an inspection pass. Use the existing
reserve_board bridge with the actual director plan and intake manifest.
If native instancing fails, use the established local import/staging route.

## FX and captions

Sequence FX now accepts kind "canopy" for a decorative hemisphere lattice;
use it with the existing ripple/glimmer/halo recipes. It is geometry and
emission only, not fluid or a physically accurate energy field. Use
production.sequence_fx with its original approval-pinned workflow. No new
simulation, weapons, or real-world dynamics. Native effect review remains
required.

Supply timed caption cues as a JSON list of {shot, track, start, end, text}.
Track is dialogue or intro. Frames are one-based, start inclusive/end
exclusive. Use actual dialogue recordings, not guessed timings. Same-track
overlap, out-of-shot cues, unsupported markup and lines longer than the
two-line character budget are rejected. SRT contains dialogue only; ASS
contains both tracks at 1080x1920 with conservative mobile margins. Review
actual font metrics, platform overlays and subject framing. No automatic
speech recognition, word highlighting, burn-in or final video generation.

    .venv/Scripts/python -m production.reserve_rc captions --spec build/reserve-rc.json --cues build/cues.json --out build/reserve-captions

For final output retain the clean master, then use a reviewed local subtitle
export; keep the existing edit/evidence gates for the complete sequence.

## Codex local go/no-go

1. Sync the candidate branch without overwriting local work. Run the new
   pure tests and existing affected tests. Confirm native Blender and FFmpeg.
2. Inventory the actual prior episode assets/voices and needed new models.
   Do not invent rights or regenerate existing assets. Review the real
   director plan and exact source hashes.
3. Qualify one representative crowd/world switch and one canopy/creature
   motion segment in Blender. Use DraftWire for geometry candidates and
   representative stills plus a motion review; preserve previous look.
4. Verify all local recordings, subtitles and final vertical composition.
   Use the established fallback render path if any experimental adapter
   fails. Plan Accelerator V3 missing frames and set an explicit budget.
5. Render only after normal review. Record actual setup, render, encode,
   revision and API costs separately; do not infer savings from cache targets.
   No automatic promotion or delivery approval.

Ten isolated pure tests passed; core and native adapter syntax compiled.
The native adapter, FX integration, actual crowd render and complete
Reserve production remain untested in Blender. No footage generated, no
original media edited, no paid dependencies introduced. No first-render
speed improvement is claimed. This candidate is deliberately additive.
