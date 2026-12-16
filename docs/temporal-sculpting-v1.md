# Temporal Sculpting V1 — mathematical foundation candidate

Base: Actors Guilde V3, 093b200c42b4f0416287634cd051bd0105acf967. Isolated implementation; not production-qualified. No Motion Sculpting files changed.

The pure-Python module implements monotone Hermite output-to-source mapping, exact timing anchors, holds, scalar/vector interpolation, basic sampled motion analysis, dynamic programming for variable 1–3-frame exposure, and an experimental finite-candidate solver. The latter enforces hard time anchors, rejects sampled contact drift, and scores guide mismatch, cadence and roughness. It does not solve skeletal physics or generate candidate curves automatically.

Research: Hsu et al., Guided Time Warping for Motion Editing (2007), https://dspace.mit.edu/entities/publication/fcd8b712-d952-4446-9429-e32413f305f9 ; McCann et al., Physics-Based Motion Retiming (2006), https://publications.ri.cmu.edu/physics-based-motion-retiming ; Kovar et al., Footskate Cleanup, https://research.cs.wisc.edu/graphics/Gallery/kovar.vol/Cleanup/ . These inform the implementation but are not reproduced in full.

Run:
    python -m unittest discover -s tests -p 'test_temporal_sculpting.py' -v
    python -m animation.temporal_sculpting benchmarks/temporal-request.json --out temporal-plan.json

Contract atelier.temporal/1: source_id, positive fps, zero-based sampled track, output/source anchor pairs, optional protected integer frames and rhythm profile. Result includes time map, exposure indices, sampled channels, source and output digests. Preserve original tracks. Use homogeneous normalized channels; don't interpolate quaternion components through this generic planner. Cadence protection is not proof of real mesh contact. Holds are not uniquely invertible.

22 local focused tests passed, including 100 randomized monotonicity curves, identity, hold, event frames, deterministic output, infeasibility and contact rejection. Four synthetic 97-frame clips at 24 FPS measured 35–43 pose updates after combined retiming and cadence. No artistic superiority, rendering acceleration, full-repository regression, native Blender, Render Bridge or real Motion Sculpting integration has been established. Blender was unavailable in the execution environment. Rig-aware Temporal Fields, signatures, dialogue and native contact correction are future work. Do not merge into production without qualification.
