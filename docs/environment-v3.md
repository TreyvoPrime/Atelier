# Genesis V3 — first environmental hierarchy slice

Opt-in extension of Architecture V2. The environment profile resolver inherits a constrained roof/wall vocabulary, maximum floor count, palette and ornament density. The city planner consumes an explicitly authored connected street graph, reuses the ward grammar, and rejects parcel overlaps across all streets and wards. It records the pinned world revision but does not write canon. Existing native Forge receives optional resolved palette and ornament parameters through the ward adapter. Synapse exposes environment_city_plan with input scope+'.city'. The detail-tier helper is distance-based advice, not an implemented LOD system.

Run from a reviewed checkout:
```
python -m unittest discover -s tests -p test_environment_v3.py -v
python -m production.environment_v3 benchmarks/environment-v3.json --out build/environment-study
```

The JSON fixture is synthetic, not Radawn canon. Use existing instantiate_ward on each returned ward in a fresh scene after inspection. All streets must share explicit nodes for connectivity; crossings without nodes are not connected. Actual terrain accessibility, multi-volume architecture, microgeometry, landmarks, weathering, city-scale Blender rendering, Academy comparisons and artistic approval remain outstanding. Tests are authored but not executed by the remote author. Do not claim visual improvement from this planning slice alone.
