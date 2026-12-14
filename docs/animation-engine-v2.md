# Animation Engine 2.0 — phase 1, experimental grounded walk

This is an opt-in extension of the existing contact solver, not a replacement of the approved renderer or a finished motion engine. The old `LocomotionSolver.bake_cycle` and existing score actions without `motion_timing` retain their behavior.

## What changed

- Integrated velocity easing for acceleration/deceleration of step phase.
- Quintic foot swing and smooth clearance arc; fixed world-space stance targets remain in the existing IK solver.
- Rounded root progression at the endpoints, preserving the legacy progression in the middle of the stride.
- Tunable sway and pelvis dip; reject under-sampled steps before baking.
- A public `LocomotionSolver.bake_grounded_walk` adapter that refuses parented rigs, active actions and active NLA, rather than silently overwriting motion.

## Try it on a working copy

Run the pure timing tests from the checkout root:

```powershell
.venv/Scripts/python -m unittest discover -s tests -p test_motion_timing.py -v
```

In a Blender Python context containing an **unparented, calibrated humanoid armature with both leg chains bound and supported terrain** (not an arbitrary GLB root), on a saved working copy, use:

```python
from rigging.performance_rig import LocomotionSolver
# rig = the actual calibrated armature from the working scene
solver = LocomotionSolver(rig, profile="reserved")
error_m = solver.bake_grounded_walk(
    start_frame=1, end_frame=121, travel=(0.0, -1.6, 0.0),
    step_m=0.24, clearance_m=0.06, ramp=0.15,
)
print("Worst ankle target error, metres:", error_m)
```

Set scene frame range and starting pose before baking; the rig must face the travel direction. Choose distance, time and step size to fit the rig and terrain. The existing contact solver checks target tracking and rejects unsupported landings or out-of-reach limbs. If a bake fails, discard the working copy; partial keys may exist. Do not run on approved stages.

Existing contact-motion action dictionaries can opt in with `"motion_timing": {"ramp": 0.15, "sway_m": 0.016, "dip_m": 0.006}`.

## Evidence and limits

Six pure Python timing tests passed in the development sandbox. Blender, private character assets, and GPU rendering were unavailable in that sandbox. The adapter and evaluated deformation have not been exercised there. No visual quality improvement or animation approval is claimed. Compare the same rig, camera and lighting against the legacy walk on flat ground, then terrain; inspect stance drift, sole contacts, body balance, motion at 24 fps and target tracking. Record actual results before using in Part 01.

This phase does not implement running, turns, arm swing, upper-body acting, facial alignment, quadruped animation or an Animation Academy. Those require separately validated extensions and rig-specific motion evidence. No new dependencies or provider costs.
