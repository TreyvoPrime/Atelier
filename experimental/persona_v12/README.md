# Persona V12 Dev2 — ProfileCraft checkpoint

Frozen review-only development checkpoint. The profile field and standalone GLB revision adapter reproduce all four existing benchmark models from the supplied V12 Dev1 baselines. This is not a complete native Persona integration or a production approval.

## Reproduction

Install numpy, scipy and trimesh. Extract the baseline GLBs from the separately delivered Persona_V12_ProfileCraft_Dev2.zip. Run:

```sh
python apply_profile.py kordian /path/to/Kordian_Persona_V12.glb /path/to/Kordian_Persona_V12_Dev2.glb
```

Repeat for flamora, miller and merchant. Compare output SHA-256 with validation.json. All four outputs were locally reproduced byte-for-byte before this commit. Baseline and generated binary GLBs, rendered comparisons, and the full local source chain are in the separate package, not this Git commit. Earlier local V11/V12 experiments are not all mirrored on this branch.

The adapter preserves frontal face X/Z coordinates and animation buffers, revises the side depth and side hair shading, and transports morph endpoints through the geometry field. It does not rebuild topology, certify deformation playback, or qualify the Blender/Atelier runtime.

## Coordinated development recommendation

Freeze Persona's independent feature expansion at this checkpoint. Future changes should be driven by shared production benchmarks through USS, with compatible asset contracts, visual regression gates, deterministic outputs and Accelerator-aware caching. Advance character, creature, architecture, vegetation, terrain and area assembly systems in coordinated releases, preserving each validated component. Keep independent branches until integration tests qualify the exact pinned revisions. This recommendation is a plan, not an implemented cross-Sona release.
