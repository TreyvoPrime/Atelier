"""Hardware-aware rendering configuration, capability detection, and render caching."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil

import bpy

from studio.art_direction import profile_digest, resolve_profile
from studio.hardware import probe


QUALITY_TIERS = {
    "viewport": {
        "size": (480, 270),
        "eevee_samples": 4,
        "cycles_samples": 8,
        "raytracing": False,
        "gtao": False,
        "fast_gi": False,
        "volumetrics": False,
        "volumetric_samples": 8,
        "shadow_resolution_scale": 0.5,
        "motion_blur": False,
    },
    "preview": {
        "size": (640, 360),
        "eevee_samples": 12,
        "cycles_samples": 16,
        "raytracing": False,
        "gtao": True,
        "fast_gi": False,
        "volumetrics": True,
        "volumetric_samples": 24,
        "shadow_resolution_scale": 0.75,
        "motion_blur": False,
    },
    "cinematic": {
        "size": (1280, 720),
        "eevee_samples": 48,
        "cycles_samples": 48,
        "raytracing": True,
        "gtao": True,
        "fast_gi": True,
        "volumetrics": True,
        "volumetric_samples": 64,
        "shadow_resolution_scale": 1.0,
        "motion_blur": True,
    },
}
QUALITY_TIERS["final"] = QUALITY_TIERS["cinematic"]


def detect_graphics_capabilities(include_system_probe=True):
    """Detect actual Blender version, render engines, GPU/CPU compute backends, and supported features."""
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    cycles_available = "cycles" in bpy.context.preferences.addons
    if cycles_available and "CYCLES" not in engines:
        engines.append("CYCLES")

    gpu_devices = []
    cpu_devices = []
    preferred_backend = "NONE"
    if cycles_available:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "NONE"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
            except Exception:
                continue
            for dev in prefs.devices:
                entry = {"name": dev.name, "type": dev.type, "backend": backend}
                if dev.type == "CPU":
                    if entry["name"] not in {d["name"] for d in cpu_devices}:
                        cpu_devices.append(entry)
                else:
                    if (entry["name"], entry["type"]) not in {(d["name"], d["type"]) for d in gpu_devices}:
                        gpu_devices.append(entry)
                    if preferred_backend == "NONE":
                        preferred_backend = backend

    view_transforms = [
        item.identifier
        for item in bpy.context.scene.view_settings.bl_rna.properties["view_transform"].enum_items
        if item.identifier != "NONE"
    ] or ["AgX", "Standard", "Filmic"]
    looks = [
        item.identifier
        for item in bpy.context.scene.view_settings.bl_rna.properties["look"].enum_items
    ] or ["None"]

    info = {
        "blender_version": bpy.app.version_string,
        "engines": engines,
        "cycles_available": cycles_available,
        "cycles_backend": preferred_backend,
        "gpu_devices": gpu_devices,
        "cpu_devices": cpu_devices,
        "recommended_cycles_device": "GPU" if gpu_devices else "CPU",
        "view_transforms": view_transforms,
        "looks": looks,
        "features": {
            "eevee_gtao": hasattr(bpy.types.SceneEEVEE, "use_gtao"),
            "eevee_raytracing": hasattr(bpy.types.SceneEEVEE, "use_raytracing"),
            "eevee_fast_gi": hasattr(bpy.types.SceneEEVEE, "use_fast_gi"),
            "eevee_volumetric_shadows": hasattr(bpy.types.SceneEEVEE, "use_volumetric_shadows"),
            "light_linking_cycles": True,
            "light_linking_eevee": False,
            "compositor_glare": hasattr(bpy.types, "CompositorNodeGlare"),
            "compositor_color_balance": hasattr(bpy.types, "CompositorNodeColorBalance"),
        },
    }
    if include_system_probe:
        try:
            sys_info = probe()
            info["system"] = {
                "os": sys_info.get("os"),
                "cpu": sys_info.get("cpu"),
                "threads": sys_info.get("threads"),
                "free_bytes": sys_info.get("free_bytes"),
                "recommended_profile": sys_info.get("recommended"),
            }
        except Exception as exc:
            info["system_probe_error"] = str(exc)
    return info


def resolve_quality_settings(tier="preview", custom_settings=None):
    """Resolve quality tier settings with optional user overrides."""
    base = deepcopy(QUALITY_TIERS.get("preview" if tier == "custom" else tier))
    if base is None:
        raise ValueError(f"Unknown quality tier: {tier}")
    if custom_settings:
        for key, val in custom_settings.items():
            if key == "size" and isinstance(val, (list, tuple)) and len(val) == 2:
                base["size"] = (int(val[0]), int(val[1]))
            else:
                base[key] = val
    return base


def _safe_set_view_management(scene, color_mgmt, capabilities):
    for candidate in (color_mgmt.get("view_transform", "AgX"), "AgX", "Standard"):
        try:
            scene.view_settings.view_transform = candidate
            break
        except TypeError:
            continue

    for look in (color_mgmt.get("look", "None"), "None"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue
    scene.view_settings.exposure = float(color_mgmt.get("exposure", 0.0))
    scene.view_settings.gamma = float(color_mgmt.get("gamma", 1.0))


def configure_render_engine(scene, profile, tier="preview", custom_settings=None, capabilities=None):
    """Apply hardware-aware render engine, shadow, GI, color management, and quality settings."""
    profile = resolve_profile(profile)
    caps = capabilities or detect_graphics_capabilities(include_system_probe=False)
    q = resolve_quality_settings(tier, custom_settings)

    requested_engine = q.get("engine") or profile.get("engine", "BLENDER_EEVEE_NEXT")
    if requested_engine not in caps["engines"]:
        requested_engine = "BLENDER_EEVEE_NEXT"
    scene.render.engine = requested_engine

    scene.render.resolution_x, scene.render.resolution_y = q["size"]
    scene.render.resolution_percentage = 100

    shadow_cfg = profile["shadow_characteristics"]
    atm_cfg = profile["atmosphere"]
    post_cfg = profile["post_processing"]

    if requested_engine == "BLENDER_EEVEE_NEXT":
        eevee = scene.eevee
        eevee.taa_render_samples = int(q["eevee_samples"])
        eevee.use_shadows = True
        eevee.shadow_resolution_scale = float(q["shadow_resolution_scale"] * shadow_cfg.get("resolution_scale", 1.0))
        if hasattr(eevee, "use_gtao"):
            eevee.use_gtao = bool(q["gtao"])
            eevee.gtao_distance = float(shadow_cfg.get("contact_ao_distance", 0.55))
        if hasattr(eevee, "use_raytracing"):
            eevee.use_raytracing = bool(q["raytracing"])
        if hasattr(eevee, "use_fast_gi"):
            eevee.use_fast_gi = bool(q["fast_gi"])
            eevee.fast_gi_distance = 6.0
        if hasattr(eevee, "volumetric_samples"):
            eevee.volumetric_samples = int(q["volumetric_samples"])
        if hasattr(eevee, "use_volumetric_shadows"):
            eevee.use_volumetric_shadows = bool(q["volumetrics"] and atm_cfg.get("volumetrics", True))
        scene.render.use_motion_blur = bool(q["motion_blur"] and post_cfg.get("motion_blur", False))
    elif requested_engine == "CYCLES":
        cycles = scene.cycles
        cycles.samples = int(q["cycles_samples"])
        cycles.use_adaptive_sampling = True
        cycles.use_denoising = True
        backend = caps["cycles_backend"]
        if backend != "NONE" and caps["gpu_devices"] and not q.get("force_cpu"):
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = backend
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = (dev.type != "CPU")
            cycles.device = "GPU"
        else:
            cycles.device = "CPU"
        scene.render.use_motion_blur = bool(q["motion_blur"] and post_cfg.get("motion_blur", False))

    _safe_set_view_management(scene, profile["color_management"], caps)

    scene["atelier_profile_id"] = profile["id"]
    scene["atelier_profile_digest"] = profile_digest(profile)
    scene["atelier_quality_tier"] = tier
    return {
        "engine": requested_engine,
        "device": scene.cycles.device if requested_engine == "CYCLES" else "EEVEE_GPU",
        "cycles_backend": caps["cycles_backend"] if requested_engine == "CYCLES" else None,
        "resolution": list(q["size"]),
        "samples": int(q["cycles_samples"] if requested_engine == "CYCLES" else q["eevee_samples"]),
        "profile_id": profile["id"],
        "profile_digest": scene["atelier_profile_digest"],
        "tier": tier,
    }


def capture_resource_snapshot(scene=None):
    """Collect current Blender scene resource usage and available disk/system metrics."""
    scene = scene or bpy.context.scene
    sys_info = probe()
    return {
        "objects": len(scene.objects),
        "meshes": len(bpy.data.meshes),
        "materials": len(bpy.data.materials),
        "images": len(bpy.data.images),
        "lights": sum(1 for o in scene.objects if o.type == "LIGHT"),
        "free_disk_bytes": sys_info.get("free_bytes"),
        "free_ram_kib": sys_info.get("freeKiB"),
        "total_ram_kib": sys_info.get("totalKiB"),
    }


def compute_render_cache_key(scene, profile, tier, camera_name, extra=None):
    """Compute a deterministic SHA-256 render cache key."""
    cam = scene.objects.get(camera_name) if camera_name else scene.camera
    cam_sig = None
    if cam is not None:
        cam_sig = {
            "loc": [round(v, 4) for v in cam.location],
            "rot": [round(v, 4) for v in cam.rotation_euler],
            "lens": round(cam.data.lens, 3) if cam.type == "CAMERA" else None,
        }
    payload = {
        "blender": bpy.app.version_string,
        "engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "frame": scene.frame_current,
        "profile_digest": profile_digest(resolve_profile(profile)),
        "tier": tier,
        "camera": cam_sig,
        "lights": sorted(
            (o.name, round(o.data.energy, 3), [round(c, 3) for c in o.data.color])
            for o in scene.objects if o.type == "LIGHT" and not o.hide_render
        ),
        "extra": extra or {},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def cached_render(scene, output_path, profile, tier="preview", cache_dir=None, extra=None, force=False):
    """Render scene to output_path with deterministic disk caching."""
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cache_root = Path(cache_dir).resolve() if cache_dir else Path("build/.render_cache").resolve()
    cache_root.mkdir(parents=True, exist_ok=True)
    key = compute_render_cache_key(scene, profile, tier, scene.camera.name if scene.camera else None, extra=extra)
    cached_file = cache_root / f"{key}.png"

    if cached_file.is_file() and not force:
        shutil.copy2(cached_file, output_path)
        return {"cache_hit": True, "cache_key": key, "path": str(output_path)}

    tmp_file = cache_root / f"{key}.tmp.png"
    scene.render.filepath = str(tmp_file)
    bpy.ops.render.render(write_still=True)
    tmp_file.replace(cached_file)
    shutil.copy2(cached_file, output_path)
    return {"cache_hit": False, "cache_key": key, "path": str(output_path)}
