# Motion Sculpting V2 — Adaptive Deformation Fields

Research prototype, independent of Unity. V1 is unchanged. V2 implements post-skin velocity/angular-velocity-driven sparse vertex offsets, regional material mixtures, metric geodesic protection falloff, first-order deformation memory, per-vertex displacement caps, and conservative geometry backtracking. The exact first-order response assumes linear target interpolation; clamps and guard backtracking are not strictly frame-rate invariant. Root-relative input is recommended for rigid locomotion. Closed oriented shell volume is checked; actual surface self-intersection, cloth collisions, seam welding, and production rig integration are not implemented. The V1 ancestor protection helper is opt-in and not connected to Blender.

## Research lineage
Velocity Skinning (Rohmer et al., 2021, https://velocityskinning.com/); dual quaternion skinning (Kavan et al., 2008, https://doi.org/10.1145/1409625.1409627); pose-space deformation (Lewis et al., 2000, https://doi.org/10.1145/344779.344862); ARAP (Sorkine and Alexa, 2007, https://igl.ethz.ch/projects/ARAP/); Projective Dynamics (Bouaziz et al., 2014, https://www.projectivedynamics.org/). Existing approaches motivate this simplified independent implementation, not a claim of world-first invention.

## Validation
32 focused numerical tests pass (15 V1 + 17 V2). Synthetic closed cylinders, CPU step including guard: 5,002 vertices 5.91 ms; 20,002 23.82 ms; 50,002 58.47 ms; 100,002 116.82 ms median. Retained field array storage: 1.34, 5.36, 13.40, 26.80 MiB respectively. These are not rendering or RX 6600 benchmarks. The 100K case initially fell back to zero deformation; metric geodesic falloff resolved that fixture. Three intensity presets on the same synthetic geometry preserved locked vertices exactly and returned to rest within 3e-15 m. Kordian, Rosery, Flamora names denote test presets, not actual character assets. Native Blender execution and Render Bridge qualification remain outstanding.

## Next
Qualify real Persona assets and non-destructive evaluated mesh caching, actual collision/seam constraints and localized correction, temporal guard continuity, calibrated region profiles, then Accelerator profiling and visual approval.
