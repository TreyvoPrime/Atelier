# Genesis V3 expansion

The new environmental hierarchy extends Architecture V2 without replacing the existing Forge, world ledger or approved production paths.

- Inherited roof/wall vocabulary, floor caps, palette, ornament and exposure.
- Connected authored road graphs and shared parcel reservations.
- Opening-aware staggered facade masonry geometry, bounded per wall.
- Deterministic pigment variation based on age, exposure and maintenance. This is not a layered physical weathering simulation.
- Reserved civic, palace, temple and tower parcels using existing native Forge archetypes. No new complex landmark geometry compiler.
- Synapse city plan and city audit handlers.
- Local native Forge study with editable blend, optional beauty render and report.

From a reviewed checkout, using the existing Atelier Python environment:

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m unittest discover -s tests -p "test_environment*.py" -v
& $py -m production.environment_render benchmarks/environment-v3-monument.json --out build/genesis-preview --count 8 --render
```

Use a fresh output path. The fixture is synthetic, not Radawn canon. The benchmark resets the current Blender scene, so launch in a separate Python process. It builds a bounded subset of wards and up to four landmarks on a neutral flat stage. The road representation is a simple review proxy. Native validation and parcel envelope checks reject invalid geometry. No complete city, terrain-accessibility simulation, advanced materials or artistic improvement is established. The new automated tests and Blender benchmark are authored but not executed by the remote author. Inspect the actual report and pixels before adopting.
