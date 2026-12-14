# Persona Wardrobe 5.0 RC1

Production **candidate**, not approved. Native Python generation, discrete cloth simulation, supporting-character LOD, UV embroidery normal maps, magical emission masks and baked cloth animation. No paid APIs. The full V10 and Wardrobe 2–4 foundation is included.

## Reproduce
From this directory, install requirements.txt and run:

    python -m unittest discover -s tests -v
    python -m persona.wardrobe5 --character designs_v7/rosery.json --pattern patterns_v4/ember.json --out build/ember
    python -m persona.wardrobe5_bake --character designs_v7/rosery.json --pattern patterns_v4/ember.json --out build/ember

Use `--support` on both commands for supporting-cast geometry. `character.glb` has the 13 inherited clips; `character_physics.glb` adds `Wardrobe5_physics_baked`, preserving the other clips. This new clip is a 1-second, 24fps wind/gesture demo, not arbitrary motion. The NPZ cache contains simulated panel vertices in model coordinates. The report records measured strain, sampled collisions, and gate states. Keep the unbaked GLB for native Blender cloth; never mix a baked vertex animation and native cloth on the same panel.

## Native qualification (not executed here)

    blender -b -t 2 --python tools/qualify_wardrobe5.py -- build/ember/character_physics.glb review/ember.blend
    blender -b -t 2 --python tools/qualify_wardrobe5.py -- build/ember/character_physics.glb review/ember_stage.blend /path/to/atelier-stage.blend --toon

The adapter imports into a review collection, selects the baked clip, checks sampled mesh motion, optionally creates opt-in EEVEE toon fabric materials, animates emissive strength, renders and saves a separate file. `tools/native_cloth.py` exposes `attach(objects, cache_dir, material)` for a pristine base GLB with a body-only action; sets up native cloth, pins, collision and self-collision. A native bake, inter-layer collision review, stage placement/camera framing, and actual production integration remain required. Blender was unavailable in the build environment. The normal maps and emissive texture are embedded in GLB; emissive strength animation is implemented in the unexecuted Blender adapter, not baked into glTF.

## Measured CPU qualification
Six variants (five hero outfits and one Ember support). Independent stretch/shear/bend constraints, gravity, wind, capsule-based body envelopes, point self-contact/inter-panel contacts, and bounded strain stabilization. The correction suppresses excessive movement: it is not a continuous triangle collision solver. Only three frames per clip were sampled for garment-to-leg intersection. The hero budget is 25,000 triangles; only Blackthorn and Imperial meet it. The Ember support model reaches 11,918 triangles, with maximum mapped displacement around 2.86 cm; use it for distant shots and review LOD transitions. Do not claim close-up identity preservation for reduced geometry. Hero geometry remains unchanged relative to Wardrobe 4.0. The CPU renders are not native shader qualification. Artistic review, full cloth and scene qualification must pass before a production-ready designation.
