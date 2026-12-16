# Motion Sculpting V3 — research prototype

V3 adds a passive mass-normalized coupled spring graph to V2 mesh fields. Constant-force modal motion is solved analytically; two causal low-pass histories add delayed response with substeps at up to 240 Hz. Displacement and outward velocity are capped. Modal damping approximates heterogeneous damping. Dense eigendecomposition costs O(G^3) on setup and matrix transforms O(G^2) per step for at most 256 guides. This is not a full cloth solver.

Research: [Velocity Skinning](https://velocityskinning.com/velocity/), [Dynamic Skinning](https://pubmed.ncbi.nlm.nih.gov/41533618/), [Position Based Dynamics](https://doi.org/10.1016/j.jvcir.2007.01.005), [Spring Decomposed Skinning](https://doi.org/10.1111/cgf.70209). V3 adapts established mathematical ideas; no world-first claim.

Local evidence: 45 focused tests passed (32 inherited, 13 new). Three actual Persona GLBs (Kordian V12 Dev2, Flamora V12 Dev2, Kordian Lakstin RC3), nine clips, 29,982 mesh-part frame evaluations, zero rejected parts, zero protected-vertex drift or detected shared-boundary relative displacement. Maximum sampled edge change 17.51%; maximum closed-part volume change 3.79%. Gesture: V2 zero; V3 secondary clothing displacement 0.863, 0.915, 0.812 mm respectively. Flamora head-turn V3–V2 displacement peaks at 2.586 mm. The semantic graph is explicitly mapped (shoulder/chest to cape, head to hair), with height-based vertex influence and conservative shared-rest-anchor locking, not inferred garment attachments or coupled seam motion.

Run the focused tests with python -m unittest discover -s tests -p 'test_motion_sculpting*.py' -v. Local review package contains real GLB qualification script, asset hashes, numerical reports, synthetic benchmarks, and CPU flat-shaded comparisons. The original character assets are not included.

Open gates: actual Blender execution, full mesh collision, locomotion, Rosery rig, artist-approved cinematic comparison, real hardware measurements, Accelerator integration and native V3 Blender adapter. Current effects are subtle. This is a research checkpoint, not production approval.
