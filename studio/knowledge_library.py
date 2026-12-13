"""Permanent Production Knowledge Library — versioned, provenance-tracked studio capabilities."""
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from engine.spec import ROOT


DEFAULT_REGISTRY_PATH = ROOT / "studio" / "knowledge_registry.json"


@dataclass
class KnowledgeCapability:
    capability_id: str
    version: str
    interface: str
    dependencies: list[str]
    supported_asset_types: list[str]
    limitations: list[str]
    test_cases: list[str]
    visual_evidence: list[str] = field(default_factory=list)
    regression_guard: str = ""
    provenance: str = ""
    verified: bool = False


BUILTIN_CAPABILITIES = [
    KnowledgeCapability(
        capability_id="universal_gaze_solver",
        version="2.0",
        interface="studio.semantic_world.SemanticWorld.solve_gaze_angles(actor_id, target_id)",
        dependencies=["studio.semantic_world"],
        supported_asset_types=["humanoid_rig", "quadruped_rig"],
        limitations=["Requires head or eye bone; extreme >55 deg yaw recommends body turn."],
        test_cases=["tests/test_genesis.py::GenesisEngineTests::test_universal_gaze_and_path"],
        regression_guard="No pre-calibrated actor.gaze lookup required",
        provenance="atelier.genesis/2",
        verified=True,
    ),
    KnowledgeCapability(
        capability_id="dynamic_prop_transfer",
        version="2.0",
        interface="director.genesis.compile_universal_scene + studio.genesis_performer.execute_universal_plan",
        dependencies=["director.genesis", "studio.genesis_performer", "studio.physical_validator"],
        supported_asset_types=["rigid_prop", "humanoid_rig"],
        limitations=["Actors without finger bones use wrist socket grip proxy."],
        test_cases=["tests/test_genesis.py::GenesisEngineTests::test_object_exchange_neither_holds"],
        regression_guard="Precondition checks prevent orphan place or double grasp",
        provenance="atelier.genesis/2",
        verified=True,
    ),
    KnowledgeCapability(
        capability_id="surface_aware_sit_stand",
        version="2.0",
        interface="director.genesis._expand_high_level_intent('enter_and_sit', ...)",
        dependencies=["studio.semantic_world", "studio.genesis_performer", "studio.physical_validator"],
        supported_asset_types=["seat_mesh", "humanoid_rig"],
        limitations=["Assumes standard upright chair/bench Z-up orientation."],
        test_cases=["tests/test_genesis.py::GenesisEngineTests::test_enter_and_sit_different_room"],
        regression_guard="Seat occupancy state & obstacle-avoidance path checked",
        provenance="atelier.genesis/2",
        verified=True,
    ),
    KnowledgeCapability(
        capability_id="mesh_contact_validator",
        version="2.0",
        interface="studio.physical_validator",
        dependencies=["mathutils.bvhtree"],
        supported_asset_types=["evaluated_mesh"],
        limitations=["Deformed cloth meshes use evaluated vertex bounds."],
        test_cases=["tests/test_genesis.py::GenesisEngineTests::test_mesh_physical_validation"],
        regression_guard="Bone-only checks cannot certify mesh contact",
        provenance="atelier.genesis/2",
        verified=True,
    ),
    KnowledgeCapability(
        capability_id="non_destructive_pbr_enhance",
        version="2.0",
        interface="studio.shading.stylize_material(..., preserve_pbr=True)",
        dependencies=["studio.shading"],
        supported_asset_types=["principled_bsdf_pbr"],
        limitations=["Skips forced cel rebuild unless force=True."],
        test_cases=["tests/test_visual_pipeline.py::VisualPipelineTests::test_stylize_material_preserves_untextured_diffuse_color"],
        visual_evidence=["build/quality-showcase-10s/comparisons/before_after_overhaul.png"],
        regression_guard="Slavic World excluded; authored normal/roughness preserved",
        provenance="atelier.overhaul/ee50e5a",
        verified=True,
    ),
    KnowledgeCapability(
        capability_id="radawn_urban_ward_assembler",
        version="2.0",
        interface="forge.radawn_urban.build_radawn_district_plan",
        dependencies=["forge.modular_kitbash", "terrain.engine"],
        supported_asset_types=["medieval_village_megakit", "fantasy_props_megakit", "stylized_nature_megakit"],
        limitations=["Requires local Quaternius MegaKits + Atelier_Medieval_Materials."],
        test_cases=["tests/test_genesis.py::GenesisEngineTests::test_radawn_urban_ward_plan"],
        visual_evidence=["build/quality-showcase-10s/EvenRosesDie_QualityShowcase_10s_1920x1080.mp4"],
        regression_guard="Zero Slavic World assets; layered terrace & winding street layout",
        provenance="atelier.genesis/2",
        verified=True,
    ),
]


class ProductionKnowledgeLibrary:
    """Versioned registry storing only verified, test-backed production capabilities."""

    def __init__(self, registry_path=None):
        self.path = Path(registry_path or DEFAULT_REGISTRY_PATH).resolve()
        self.capabilities = {}
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for row in data.get("capabilities", []):
                cap = KnowledgeCapability(**row)
                self.capabilities[cap.capability_id] = cap
        else:
            for cap in BUILTIN_CAPABILITIES:
                self.capabilities[cap.capability_id] = cap
            self.save()

    def promote(self, cap: KnowledgeCapability):
        """Promote a capability only if it is verified and includes test_cases and provenance."""
        if not cap.verified:
            raise ValueError(f"Refusing to promote unverified capability: {cap.capability_id}")
        if not cap.test_cases or not cap.provenance:
            raise ValueError(f"Promoted capability {cap.capability_id} requires test_cases and provenance")
        self.capabilities[cap.capability_id] = cap
        self.save()
        return cap

    def list_capabilities(self):
        return [asdict(c) for c in self.capabilities.values()]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": "atelier.knowledge/1",
            "capabilities": [asdict(c) for c in self.capabilities.values()],
        }
        self.path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return self.path
