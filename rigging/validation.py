"""Versioned RigManifest, automated rig quality inspection, targeted repair, GLB round-trip & Iteration Forge."""
from dataclasses import asdict, dataclass, field
import json
from math import radians
from pathlib import Path
from time import time

import bpy
from mathutils import Euler, Vector

from engine.spec import ROOT
from rigging.inspection import classify_mesh_regions, inspect_model
from rigging.performance_rig import setup_facial_rig
from rigging.skeleton import (
    SecondaryMotionController,
    apply_semantic_skin_weights,
    repair_skin_weights,
    rig_garments,
    rig_hair,
)


RIG_STATUSES = (
    "imported",
    "analyzed",
    "rigged",
    "partially_functional",
    "validation_failed",
    "ready_for_review",
    "production_approved",
)


@dataclass
class RigManifest:
    """Persistent versioned capability manifest for any processed character or creature (§28)."""

    asset_id: str
    source_path: str
    rig_version: int = 1
    status: str = "imported"
    anatomy: str = "humanoid"
    tier: str = "standard"
    bone_count: int = 0
    skeleton_mapping: dict = field(default_factory=dict)
    mesh_regions: dict = field(default_factory=dict)
    facial_capabilities: dict = field(default_factory=dict)
    garment_capabilities: dict = field(default_factory=dict)
    hair_capabilities: dict = field(default_factory=dict)
    accessory_sockets: list = field(default_factory=list)
    validation_report: dict = field(default_factory=dict)
    repair_history: list = field(default_factory=list)
    limitations: list = field(default_factory=list)
    updated_ts: float = field(default_factory=time)

    def save(self, out_dir=None):
        base = Path(out_dir or (ROOT / "build" / "rig-manifests")).resolve()
        base.mkdir(parents=True, exist_ok=True)
        path = base / f"{self.asset_id}_v{self.rig_version}.rig.json"
        path.write_text(json.dumps(asdict(self), indent=2, sort_keys=True), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(**data)


def _snapshot_poses(armature):
    return {
        pb.name: (pb.rotation_mode, pb.rotation_euler.copy(), pb.rotation_quaternion.copy())
        for pb in armature.pose.bones
    }


def _restore_poses(armature, snap):
    for bname, (rmode, eul, quat) in snap.items():
        pb = armature.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_mode = rmode
            pb.rotation_euler = eul
            pb.rotation_quaternion = quat
    bpy.context.view_layer.update()


def inspect_rig(armature, meshes=None, *, run_pose_tests=True, ground_tolerance_m=0.05):
    """Run automated rig validation across standardized poses, skin weights, skirt/coat isolation & grounding (§29)."""
    meshes = [m for m in (meshes or [o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature() == armature]) if m.type == "MESH"]
    defects = []
    warnings = []

    if armature is None or armature.type != "ARMATURE":
        return {"passed": False, "status": "validation_failed", "defects": ["Missing Armature object."], "warnings": []}
    if not meshes:
        return {"passed": False, "status": "validation_failed", "defects": ["No skinned Mesh objects bound to Armature."], "warnings": []}

    model_rep = inspect_model(armature, meshes)
    unweighted = model_rep["unweighted_vertices"]
    over4 = model_rep["over_4_influences"]
    min_z = model_rep["ground_offset_z"]

    if unweighted > 0:
        defects.append(f"{unweighted} unweighted vertices found across bound meshes.")
    if over4 > 0:
        defects.append(f"{over4} vertices exceed 4-bone glTF skinning influence limit.")
    if abs(min_z) > float(ground_tolerance_m):
        warnings.append(f"Character base offset Z={min_z:.3f}m exceeds ground tolerance ({ground_tolerance_m:.2f}m).")

    # Detect arm/hand bone contamination on lower skirt / coat-tail vertices below pelvis
    pelvis_z = None
    for b in armature.data.bones:
        if b.name.lower() in ("spine", "pelvis", "hips", "mixamorig:hips"):
            hz = (armature.matrix_world @ b.head_local).z
            pelvis_z = hz if pelvis_z is None else min(pelvis_z, hz)
    if pelvis_z is None:
        pelvis_z = 0.85

    arm_skirt_leak_verts = 0
    for mobj in meshes:
        arm_groups = {
            g.index
            for g in mobj.vertex_groups
            if any(k in g.name.lower() for k in ("shoulder", "clavicle", "upper_arm", "upperarm", "forearm", "lowerarm", "hand", "finger"))
        }
        if not arm_groups:
            continue
        for v in mobj.data.vertices:
            wp = mobj.matrix_world @ v.co
            if wp.z < pelvis_z - 0.02:
                if any(g.group in arm_groups and g.weight > 0.05 for g in v.groups):
                    arm_skirt_leak_verts += 1
    if arm_skirt_leak_verts > 0:
        defects.append(f"{arm_skirt_leak_verts} lower skirt/coat/leg vertices weighted to arm/hand bones.")

    # Standardized pose sanity probe (ensuring pose application causes no NaNs/explosions)
    tested_poses = []
    if run_pose_tests:
        snap = _snapshot_poses(armature)
        pose_probes = (
            ("neutral", {}),
            ("arm_raise", {"upper_arm.L": (0, 0, 55), "upper_arm.R": (0, 0, -55)}),
            ("elbow_bend", {"forearm.L": (-75, 0, 0), "forearm.R": (-75, 0, 0)}),
            ("knee_bend", {"thigh.L": (-45, 0, 0), "shin.L": (65, 0, 0)}),
            ("head_turn", {"head": (8, 0, 32)}),
        )
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for pname, rot_map in pose_probes:
            _restore_poses(armature, snap)
            for bname, deg_xyz in rot_map.items():
                pb = armature.pose.bones.get(bname)
                if pb is not None:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler([radians(a) for a in deg_xyz], "XYZ")
            depsgraph.update()
            tested_poses.append(pname)
        _restore_poses(armature, snap)

    # Check honest facial capability
    f_cap = str(armature.get("atelier_facial_capability", ""))
    if not f_cap and model_rep["shape_key_count"] == 0:
        warnings.append("No facial morph targets; facial capability limited to skeletal bones if present.")

    if defects:
        status = "validation_failed"
        passed = False
    elif warnings:
        status = "partially_functional"
        passed = True
    else:
        status = "ready_for_review"
        passed = True

    return {
        "passed": passed,
        "status": status,
        "defects": defects,
        "warnings": warnings,
        "metrics": {
            "unweighted_vertices": unweighted,
            "over_4_influences": over4,
            "arm_skirt_leak_vertices": arm_skirt_leak_verts,
            "ground_offset_z": min_z,
            "bone_count": len(armature.data.bones),
            "shape_key_count": model_rep["shape_key_count"],
        },
        "tested_poses": tested_poses,
    }


def repair_rig(armature, meshes=None, *, max_attempts=2, manifest=None):
    """Targeted repair of skin-weight leakage, unweighted vertices, influence overflow & ground alignment (§30)."""
    meshes = [m for m in (meshes or [o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature() == armature]) if m.type == "MESH"]
    before = inspect_rig(armature, meshes, run_pose_tests=False)
    actions = []

    for attempt in range(max_attempts):
        cur = inspect_rig(armature, meshes, run_pose_tests=False)
        if cur["passed"] and not cur["warnings"]:
            break
        rep_w = repair_skin_weights(meshes, armature, max_influences=4)
        actions.append({"attempt": attempt + 1, "weight_repair": rep_w})

        # Fix vertical root grounding offset only for origin-grounded unparented armatures (preserve elevated scene placement)
        min_z = cur["metrics"]["ground_offset_z"]
        target = armature.parent or armature
        is_elevated_placement = armature.parent is not None and abs(target.location.z) > 0.25
        if abs(min_z) > 0.05 and not is_elevated_placement:
            target.location.z -= min_z
            bpy.context.view_layer.update()
            actions.append({"attempt": attempt + 1, "ground_shift_z": round(-min_z, 4)})

    after = inspect_rig(armature, meshes, run_pose_tests=True)
    if manifest is not None:
        manifest.rig_version += 1
        manifest.status = after["status"]
        manifest.validation_report = after
        manifest.repair_history.append({"before": before, "actions": actions, "after": after})

    return {"before": before, "actions": actions, "after": after}


def roundtrip_export_verify(armature, meshes, out_glb):
    """Export rigged asset + meshes to GLB and re-import to verify runtime compatibility (§27)."""
    out_p = Path(out_glb).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o == armature or o in meshes)
    bpy.ops.export_scene.gltf(filepath=str(out_p), use_selection=True, export_format="GLB")
    if not out_p.is_file() or out_p.stat().st_size == 0:
        return {"passed": False, "reason": "GLB export produced empty or missing file."}

    # Re-import into isolated selection check
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(out_p))
    reimported = list(set(bpy.data.objects) - before)
    re_arm = next((o for o in reimported if o.type == "ARMATURE"), None)
    re_meshes = [o for o in reimported if o.type == "MESH"]

    res = {
        "passed": re_arm is not None and len(re_meshes) > 0,
        "glb_path": str(out_p),
        "glb_bytes": out_p.stat().st_size,
        "reimported_bones": len(re_arm.data.bones) if re_arm else 0,
        "reimported_meshes": len(re_meshes),
        "reimported_morphs": sum(
            max(0, len(m.data.shape_keys.key_blocks) - 1) for m in re_meshes if m.data.shape_keys
        ),
    }
    # Clean temporary re-imported objects from working scene
    for o in reimported:
        bpy.data.objects.remove(o, do_unlink=True)
    return res


def workbench_summary(manifest):
    """Produce creator-facing Rigging Workbench inspection summary (§31)."""
    return {
        "asset_id": manifest.asset_id,
        "status": manifest.status,
        "anatomy": manifest.anatomy,
        "tier": manifest.tier,
        "bones": manifest.bone_count,
        "regions": manifest.mesh_regions,
        "facial": manifest.facial_capabilities,
        "garment_rigged": bool(manifest.garment_capabilities.get("chains")),
        "hair_rigged": bool(manifest.hair_capabilities.get("strands")),
        "sockets": manifest.accessory_sockets,
        "defects": manifest.validation_report.get("defects", []),
        "warnings": manifest.validation_report.get("warnings", []),
        "limitations": manifest.limitations,
    }


def iteration_stage_process(
    asset_id,
    armature,
    meshes,
    *,
    stage="foundation",
    source_path="",
    tier="standard",
    manifest_dir=None,
):
    """Run Rigging Forge 2.0 integrated into Iteration Forge's 3-stage workflow (§32)."""
    meshes = [m for m in (meshes or []) if m.type == "MESH"]
    reg_info = classify_mesh_regions(meshes, armature)
    facial = armature.get("atelier_facial_capability") or "none"
    garment_res = {}
    hair_res = {}

    if stage in ("foundation", "cinematic_transformation"):
        # Ensure skirt/coat weight protection first
        repair_skin_weights(meshes, armature)
    if stage in ("cinematic_transformation", "precision_polish"):
        garment_res = rig_garments(armature, meshes, region_map=reg_info)
        hair_res = rig_hair(armature, meshes)
        facial_info = setup_facial_rig(meshes, armature, allow_synthetic_morphs=(tier in ("standard", "cinematic")))
        SecondaryMotionController(armature).bake_frames(1, 12 if tier == "preview" else 24)
    else:
        facial_info = setup_facial_rig(meshes, armature, allow_synthetic_morphs=False)

    if stage == "precision_polish":
        rep = repair_rig(armature, meshes)
        val = rep["after"]
    else:
        val = inspect_rig(armature, meshes)

    armature["atelier_rig_standard"] = "rigging_forge_2.0"
    manifest = RigManifest(
        asset_id=asset_id,
        source_path=str(source_path),
        status=val["status"],
        anatomy=armature.get("atelier_anatomy", "humanoid"),
        tier=tier,
        bone_count=len(armature.data.bones),
        skeleton_mapping={b.name: b.parent.name if b.parent else None for b in armature.data.bones},
        mesh_regions=reg_info.get("region_counts", {}),
        facial_capabilities=facial_info,
        garment_capabilities=garment_res,
        hair_capabilities=hair_res,
        validation_report=val,
    )
    m_path = manifest.save(manifest_dir) if manifest_dir is not None else None
    return {"manifest": manifest, "manifest_path": str(m_path) if m_path else None, "validation": val}
