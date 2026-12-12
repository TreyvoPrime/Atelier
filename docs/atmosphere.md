# Atmosphere Engine

The atmosphere layer adds editable Eevee lights, materials, sky nodes, particles, animation and compositor exposure to an existing stage. Start from an untreated stage for each variation. The source Blender file stays available as the baseline.

```powershell
$p = ".venv/Scripts/python"
& $p -m studio.atmosphere --describe "early morning with drifting fog and gentle wind"
& $p -m studio.atmosphere build/commons3/stage.blend build/lakstin-morning.blend --describe "early morning with drifting fog and gentle wind" --still --frame 80
& $p -m studio.atmosphere build/capital3/stage.blend build/radawn-night.blend --recipe productions/roses/moonlit-weather.json --still
```

Use an unused output path. A standalone variation is for Blender review. For the normal storyboard and sequence workflow, add an `atmosphere` object or instruction string to a copy of the cinematic brief. Run the commands in cinema.md. Weather shares the global frame clock across shots. The rules-based English parser supports the preset vocabulary and common modifiers. Inspect its JSON before staging.

Preset IDs are in cinematography/atmosphere.json. Override hour, fog, cloud, wind, wet, snow, moon, exposure and temperature. A transition sets an absolute end frame and numeric values under `to`. The particle kind stays fixed through that transition. Review sunsets and sunrise transitions in context, since palette changes interpolate between keyed states.

Place practicals with `fixtures`. Each entry takes a kind, position in metres, optional direction vector and optional power. Kinds are window, candle, fireplace, lantern, rim and shaft. Shafts need fog. Candlelit interior uses an editable point light near origin by default. Set origin to the desired point and place fixtures to match the set. Fixture lighting uses Eevee scene shadows. Artist-authored hair or cloth objects can opt into simple wind offsets with a numeric `atelier_wind` custom property. Final deformation still belongs to the rig.

Built-in procedural skies run offline. The optional `hdri` block takes a local .hdr or .exr file relative to the recipe and a record matching engine.spec.validate_record. The loader verifies the digest and packs the map. The camera still sees the procedural sky. Poly Haven and ambientCG publish their assets under CC0. Verify a specific file and record its source before use. No provider files or extensions ship with this change. Dynamic Sky compatibility remains unverified. See [Poly Haven licensing](https://polyhaven.com/license) and [ambientCG licensing information](https://ambientcg.com/).

Preview mode batches particles and uses 24 volumetric samples. Detail mode uses more particles and 64 samples. Local Eevee stills were reviewed on the desktop. OmniBook performance and provider HDRIs still need an on-device check. Snow is material tint and falling sprites. Rain uses moving cards and road bump rings. Track actual accumulation, puddle geometry, gust deformation, precipitation occlusion and temporal stability as follow-up work. Night visibility needs shot-specific fill where silhouettes merge.
