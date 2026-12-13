# Local atmosphere and particles

Use an atmosphere recipe in the existing cinematic scene specification. Start with a preset and tune the volume and particle field to the shot.

```json
{
  "preset": "sunrise",
  "fog": 0.025,
  "layered_fog": true,
  "fog_extent": [125, 125, 14],
  "particle": "petals",
  "particle_extent": [12, 20, 8],
  "particle_count": 120,
  "seed": 843,
  "origin": [0, 0, 0],
  "quality": "preview"
}
```

Extents are width, depth and height in Blender units. Place the origin at ground level. Fog height falls off inside the box and noise modulates the density. Particle motion uses seeded variation and Blender drivers that evaluate at any frame. Available quality tiers are draft, preview, production and cinematic. Detail remains available for existing projects. Particle counts can be overridden independently.

Run `.venv/Scripts/python.exe -m studio.vfx_benchmark PATH_TO_EEVEE_STAGE.blend build/vfx-comparison` on a stage without an existing Atelier atmosphere. The command writes stills for uniform and layered fog and an editable benchmark scene with a short H.264 render.

## Verification

The Radawn comparison rendered at 640 by 360 with eight Eevee samples. The uniform and layered stills took 6.0 s and 3.5 s respectively, including first-frame startup. These timings do not establish a speedup. The 24-frame clip took 3.7 s and decoded cleanly. Inspecting the stills caught an opaque fog boundary caused by the default surface shader. The volume material now has only a volume shader, and the regression test checks that. This benchmark verifies one city setup. It does not validate surface or character collisions, animated weather audio, water, compositing inspection or the remaining requested scenes.
