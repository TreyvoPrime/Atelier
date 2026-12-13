"""Part XX Acceptance Runner (Sections 75-83): Residential, Multi-Story, Commercial, Stylized, Modern, Edits, Character, Acoustics, Reuse."""
import argparse
import json
from pathlib import Path
import time

import bpy

from forge.engine import ArchitectureForge
from forge.inputs import create_from_template
from interior.engine import InteriorForge
from interior.library import InteriorLibrary, export_interior, reuse_interior_in_scene
from interior.spec import InteriorHistory, InteriorSpec, iter_collection_objects
from interior.styles import mix_interior_styles
from studio.cinema import sky


def _reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def test_75_residential(out_dir):
    """Section 75: Editable residential multi-room interior with doors, windows, furniture, lighting & nav."""
    out = Path(out_dir).resolve() / "75_residential"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "res-75", "name": "Cottage Residence", "category": "residential", "style_profile": "residential_rustic", "art_direction": "stylized_fantasy"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.0, "footprint": [[-4.8, -3.8], [4.8, -3.8], [4.8, 3.8], [-4.8, 3.8]]}]},
    })
    forge = InteriorForge(scene, history_db=out / "history.sqlite")
    res = forge.generate(spec)
    fp_png = forge.render_floorplan(out / "residential_floorplan_2d.png")
    img = forge.render_view(out / "residential_75.png", cutaway=True)
    img_doll = forge.render_view(out / "residential_dollhouse_75.png", camera_pos=(7.2, -7.8, 9.8), aim_pos=(0.0, 0.0, 0.6), lens_mm=32.0, cutaway=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "residential_75.blend"), compress=True)
    return {
        "passed": res["inspection"]["passed"],
        "rooms": len(res["floor_plans"][0]["rooms"]),
        "furniture_items": len(res["furnishings"]["placements"]),
        "unreachable_rooms": res["inspection"]["blocking_defects"],
        "render": str(img),
        "dollhouse_render": str(img_doll),
        "floorplan_2d": str(fp_png),
    }


def test_76_multi_story_synced(out_dir):
    """Section 76: Multi-level building synced cleanly with ArchitectureForge exterior openings & stairs."""
    out = Path(out_dir).resolve() / "76_multi_story"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    b_spec = create_from_template(
        "residential",
        name="MultiStoryHall",
        building_id="building-76",
        overrides={
            "dimensions": {"width": 9.8, "length": 8.0, "floor_count": 2, "floor_heights": [3.2, 2.9]},
            "architecture": {"footprint": "rectangular", "stairs": {"enabled": True, "type": "straight", "exterior": False}},
        },
    )
    arch = ArchitectureForge(scene)
    arch_res = arch.generate(b_spec)

    int_forge = InteriorForge(scene)
    res = int_forge.generate_from_building(arch, style_profile="residential_rustic", category="residential")

    # Ground-floor interior camera looking across synced shell & windows
    img_gf = int_forge.render_view(out / "multi_story_ground_76.png", camera_pos=(-3.6, -2.9, 1.75), aim_pos=(1.6, 1.5, 1.05), cutaway=False)

    # Temporarily hide ArchitectureForge Roof + Upper floor for clean cutaway inspection of multi-story interior!
    roof_col = bpy.data.collections.get("Forge | MultiStoryHall | Roof")
    if roof_col:
        for o in iter_collection_objects(roof_col):
            o.hide_viewport = True
            o.hide_render = True
    img_cut = int_forge.render_view(out / "multi_story_cutaway_76.png", camera_pos=(7.5, -8.5, 10.5), aim_pos=(0.0, 0.0, 2.8), cutaway=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "multi_story_76.blend"), compress=True)

    return {
        "passed": res["inspection"]["passed"] and arch_res["validation"]["passed"],
        "floors_synced": len(res["floor_plans"]),
        "exterior_synced_openings": sum(1 for fp in res["floor_plans"] for op in fp["openings"] if op.get("exterior_synced")),
        "connectivity_edges": len(res["connectivity"]["edges"]),
        "renders": [str(img_gf), str(img_cut)],
    }


def test_77_commercial(out_dir):
    """Section 77: Distinct commercial tavern/shop topology (bar hall, cellar storeroom, office)."""
    out = Path(out_dir).resolve() / "77_commercial"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "tavern-77", "name": "Wayfarer Tavern", "category": "commercial", "style_profile": "commercial_tavern_shop", "narrative_context": "heavily_used"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.5, "footprint": [[-5.5, -4.2], [5.5, -4.2], [5.5, 4.2], [-5.5, 4.2]]}]},
    })
    forge = InteriorForge(scene)
    res = forge.generate(spec)
    fp_png = forge.render_floorplan(out / "commercial_floorplan_2d.png")
    img = forge.render_view(out / "commercial_77.png", camera_pos=(-4.4, -3.3, 2.8), aim_pos=(1.5, 0.5, 0.9), cutaway=True)
    return {
        "passed": res["inspection"]["passed"],
        "room_roles": [r["role"] for r in res["floor_plans"][0]["rooms"]],
        "render": str(img),
        "floorplan_2d": str(fp_png),
    }


def test_78_stylized(out_dir):
    """Section 78: Rich stylized palace/noble fantasy interior with ArtDirectionProfile & mixed style."""
    out = Path(out_dir).resolve() / "78_stylized"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {
            "id": "palace-78",
            "name": "Ceremonial Hall",
            "category": "monumental",
            "style_profile": "historic_palace",
            "art_direction": "cinematic_anime",
            "narrative_context": "luxurious",
        },
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 4.2, "ceiling_type": "vaulted", "footprint": [[-6.0, -5.0], [6.0, -5.0], [6.0, 5.0], [-6.0, 5.0]]}]},
        "appearance": {"detail_density": 0.95},
    })
    forge = InteriorForge(scene)
    res = forge.generate(spec)
    img = forge.render_view(out / "stylized_78.png", camera_pos=(-4.8, -3.8, 3.0), aim_pos=(0.8, 0.6, 1.1), cutaway=True)
    return {
        "passed": res["inspection"]["passed"],
        "measured_metrics": res["inspection"]["performance"]["measured"],
        "render": str(img),
    }


def test_79_modern(out_dir):
    """Section 79: Contemporary minimalist apartment + Sci-Fi check proving style independence."""
    out = Path(out_dir).resolve() / "79_modern"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec_mod = InteriorSpec({
        "identity": {
            "id": "modern-79",
            "name": "Minimalist Loft",
            "category": "office",
            "style_profile": "modern_contemporary",
            "art_direction": "realistic_pbr",
            "narrative_context": "minimalist",
        },
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.1, "ceiling_type": "flat", "footprint": [[-5.2, -4.4], [5.2, -4.4], [5.2, 4.4], [-5.2, 4.4]]}]},
        "appearance": {"detail_density": 0.42},
    })
    forge = InteriorForge(scene)
    res_mod = forge.generate(spec_mod)
    img_mod = forge.render_view(out / "modern_79.png", cutaway=True)

    # Also test Sci-Fi starship interior independence
    _reset()
    spec_sci = InteriorSpec({
        "identity": {"id": "scifi-79", "name": "Starship Deck", "category": "scifi", "style_profile": "scifi_starship", "art_direction": "scifi_modern"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 2.9, "ceiling_type": "scifi_ribbed", "footprint": [[-5.0, -4.0], [5.0, -4.0], [5.0, 4.0], [-5.0, 4.0]]}]},
    })
    f_sci = InteriorForge(bpy.context.scene)
    res_sci = f_sci.generate(spec_sci)
    img_sci = f_sci.render_view(out / "scifi_79.png", cutaway=True)

    return {
        "passed": res_mod["inspection"]["passed"] and res_sci["inspection"]["passed"],
        "modern_rooms": [r["role"] for r in res_mod["floor_plans"][0]["rooms"]],
        "scifi_rooms": [r["role"] for r in res_sci["floor_plans"][0]["rooms"]],
        "renders": [str(img_mod), str(img_sci)],
    }


def test_80_editing_and_regeneration(out_dir):
    """Section 80: Move wall, swap flooring without rebuilding furniture, replace furniture, add door, update ceiling height."""
    out = Path(out_dir).resolve() / "80_editing"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "edit-80", "name": "Editable Suite", "category": "residential", "style_profile": "residential_rustic"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.0, "footprint": [[-4.5, -3.5], [4.5, -3.5], [4.5, 3.5], [-4.5, 3.5]]}]},
    })
    forge = InteriorForge(scene, history_db=out / "history.sqlite")
    res0 = forge.generate(spec)
    first_item = res0["furnishings"]["placements"][0]
    first_eid = forge.furnishings["objects"][first_item["id"]]["atelier_entity_id"]
    first_pos_before = tuple(forge.furnishings["objects"][first_item["id"]].location)

    # 1. Change flooring via NL edit -> furniture preserved cleanly without rebuild!
    res_mat = forge.edit_nl("Replace the flooring with stone")
    first_pos_after_mat = tuple(forge.furnishings["objects"][first_item["id"]].location)
    first_eid_after_mat = forge.furnishings["objects"][first_item["id"]]["atelier_entity_id"]

    # 2. Replace one furniture item in place
    rep = forge.replace_furniture(first_item["id"], "desk")

    # 3. Move interior partition wall along Y +0.4m cleanly
    part_y = forge.floor_plans[0]["partitions"][0]["p0"][1]
    res_wall = forge.move_wall("y", part_y, 0.4)

    # 4. Add a doorway along partition
    new_part = forge.floor_plans[0]["partitions"][0]
    mid_x = 0.5 * (new_part["p0"][0] + new_part["p1"][0])
    mid_y = 0.5 * (new_part["p0"][1] + new_part["p1"][1])
    res_door = forge.add_doorway((mid_x, mid_y, 0.0), normal=(0.0, 1.0, 0.0))

    # 5. Update ceiling height
    res_ceil = forge.update_ceiling_height(3.45, floor_index=0)
    img = forge.render_view(out / "edited_80.png", cutaway=True)

    return {
        "passed": res_ceil["inspection"]["passed"] and first_pos_before == first_pos_after_mat and first_eid == first_eid_after_mat and not res_mat["geometry_rebuilt"],
        "material_edit_geometry_rebuilt": res_mat["geometry_rebuilt"],
        "furniture_identity_preserved_on_mat_edit": first_eid == first_eid_after_mat,
        "replaced_mesh": rep["mesh"],
        "updated_ceiling_height_m": forge.floor_plans[0]["ceiling_height"],
        "render": str(img),
    }


def test_81_animation_compatibility(out_dir):
    """Section 81: Real rigged character placement inside interior validating floor Z, doors, nav, and anchors."""
    out = Path(out_dir).resolve() / "81_character"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "char-81", "name": "Staged Room", "category": "residential", "style_profile": "residential_rustic", "art_direction": "cinematic_anime"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.1, "footprint": [[-4.8, -3.8], [4.8, -3.8], [4.8, 3.8], [-4.8, 3.8]]}]},
    })
    forge = InteriorForge(scene)
    res = forge.generate(spec)

    char_blend = Path("build/rose-models/kordian.blend").resolve()
    if not char_blend.is_file():
        char_blend = Path("build/volume2/astera.blend").resolve()
    char_res = forge.place_character(char_blend, facing_deg=35.0)
    px, py, pz = char_res["position"]
    r_char = next(r for fp in forge.floor_plans for r in fp["rooms"] if r["id"] == char_res["room_id"])
    rb = r_char["bounds"]
    cx = max(rb["min_x"] + 0.35, min(rb["max_x"] - 0.35, px - 1.9))
    cy = max(rb["min_y"] + 0.35, min(rb["max_y"] - 0.35, py - 1.8))
    img = forge.render_view(out / "character_interior_81.png", camera_pos=(cx, cy, 1.85), aim_pos=(px, py, pz + 1.05), cutaway=True)

    return {
        "passed": bool(char_res["floor_contact_verified"] and char_res["door_clearance_ok"] and char_res["ceiling_clearance_ok"] and char_res["navigation_walkable_points"] > 0),
        "character_report": char_res,
        "render": str(img),
    }


def test_82_acoustic_contract(out_dir):
    """Section 82: Validate Audio Engine contract (room volumes, surface absorption, door states, Sabine RT60)."""
    out = Path(out_dir).resolve() / "82_acoustics"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "acoustics-82", "name": "Acoustic Study Hall", "category": "civic", "style_profile": "historic_palace"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 4.4, "footprint": [[-6.0, -5.0], [6.0, -5.0], [6.0, 5.0], [-6.0, 5.0]]}]},
    })
    forge = InteriorForge(scene)
    res = forge.generate(spec)
    ac = res["acoustic_contract"]
    out_json = out / "acoustic_contract_82.json"
    out_json.write_text(json.dumps(ac, indent=2) + "\n", encoding="utf-8")
    valid = ac["schema_version"] == 1 and len(ac["acoustic_zones"]) >= 2 and all(z["volume_m3"] > 0 and z["rt60_estimate_s"] > 0 for z in ac["acoustic_zones"])
    return {
        "passed": valid,
        "zones": [{"room_id": z["room_id"], "profile": z["acoustic_profile"], "volume_m3": z["volume_m3"], "rt60_estimate_s": z["rt60_estimate_s"]} for z in ac["acoustic_zones"]],
        "contract_file": str(out_json),
    }


def test_83_production_reuse(out_dir):
    """Section 83: Register approved interior into InteriorLibrary and append into a new scene cleanly."""
    out = Path(out_dir).resolve() / "83_reuse"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    spec = InteriorSpec({
        "identity": {"id": "reusable-room-83", "name": "Reusable Study", "category": "office", "style_profile": "residential_noble"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.0, "footprint": [[-3.5, -3.0], [3.5, -3.0], [3.5, 3.0], [-3.5, 3.0]]}]},
    })
    forge = InteriorForge(scene)
    res = forge.generate(spec)
    exp = export_interior(forge.root_collection, out / "master_export", spec, spatial_contract=res["spatial_contract"], acoustic_contract=res["acoustic_contract"], nav_contract=res["navigation_contract"], formats=("blend", "glb"))
    lib = InteriorLibrary(out / "library")
    rec = lib.register(spec, exp["blend"]["path"], tags=("office", "reusable"))
    forked = lib.fork_variant(rec["key"], "reusable-room-83-prodB", "production_B")

    # Reset Blender completely & reuse saved master in fresh scene
    _reset()
    reused = reuse_interior_in_scene(rec["blend"], location=(12.0, 0.0, 0.0), rotation_deg=45.0)
    reused_objs = [o for o in bpy.context.scene.objects if o.get("atelier_entity_id")]
    return {
        "passed": reused["imported_objects"] > 0 and len(reused_objs) > 0 and forked.data["identity"]["production"] == "production_B",
        "reused": reused,
        "preserved_entity_ids": len(reused_objs),
        "glb_warnings": exp["glb"]["warnings"],
    }


def run_all_acceptance(out_dir="build/interior-acceptance"):
    t0 = time.perf_counter()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "75_residential": test_75_residential(out),
        "76_multi_story": test_76_multi_story_synced(out),
        "77_commercial": test_77_commercial(out),
        "78_stylized": test_78_stylized(out),
        "79_modern": test_79_modern(out),
        "80_editing": test_80_editing_and_regeneration(out),
        "81_character": test_81_animation_compatibility(out),
        "82_acoustics": test_82_acoustic_contract(out),
        "83_reuse": test_83_production_reuse(out),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }
    report_path = out / "acceptance-report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Interior acceptance complete in {report['elapsed_seconds']} s")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="build/interior-acceptance")
    args = parser.parse_args()
    run_all_acceptance(args.output)


if __name__ == "__main__":
    main()
