"""Model Capability Equalization, Weak-Model Quality Guards & Cross-Model Trial Harness."""
import json
from pathlib import Path

from director.comparison import compare
from director.genesis import GENESIS_ACTIONS, VERSION_V2
from director.score import Invalid, fingerprint
from studio.knowledge_library import ProductionKnowledgeLibrary


def discover_capabilities():
    """Return a structured studio capability manifest usable by any AI model."""
    lib = ProductionKnowledgeLibrary()
    return {
        "compiler_version": VERSION_V2,
        "primary_delivery": {"width": 1920, "height": 1080, "aspect": "16:9", "fps": 24, "captions_mandatory": False},
        "actions": sorted(GENESIS_ACTIONS.keys()),
        "high_level_intents": [
            "enter_and_sit",
            "exchange_object",
            "notice_in_passing",
            "silent_reaction",
            "background_stroll",
        ],
        "verified_knowledge": lib.list_capabilities(),
        "examples": {
            "enter_and_sit": {"intent": "enter_and_sit", "actor": "ActorA", "target": "Chair_1", "start": 1, "end": 72},
            "exchange_object": {"intent": "exchange_object", "actor": "ActorA", "receiver": "ActorB", "target": "Scroll_1", "place_target": "Table_1", "start": 1, "end": 96},
        },
    }


def validate_no_silent_bypass(plan, quality_report, physical_report=None):
    """Ensure weaker models or fallback executions cannot silently bypass essential quality gates."""
    bypasses = []
    if not quality_report or not quality_report.get("passed", False):
        bypasses.append("stage_inspector_failed_or_missing")
    if plan.unsupported_cases:
        for item in plan.unsupported_cases:
            if item.get("blocking"):
                bypasses.append(f"blocking_unsupported:{item}")
    if physical_report is not None and not physical_report.get("passed", False):
        bypasses.append("physical_interaction_validation_failed")
    return {"passed": len(bypasses) == 0, "bypasses": bypasses}


def classify_quality_gates(
    *,
    technical_report: dict,
    physical_report: dict | None,
    generalization_passed: bool,
    cross_model_status: str = "pending",
    artistic_approved: bool = False,
    emotional_readability_approved: bool = False,
):
    """Explicitly separate all 7 validation dimensions — never substitute one for another."""
    return {
        "technical_correctness": bool(technical_report.get("passed", False)),
        "physical_plausibility": bool(physical_report.get("passed", False)) if physical_report is not None else False,
        "artistic_quality": bool(artistic_approved),
        "emotional_readability": bool(emotional_readability_approved),
        "cross_scene_generalization": bool(generalization_passed),
        "cross_model_reproducibility": cross_model_status,  # "verified" | "pending" | "failed"
        "creator_approval": bool(artistic_approved and emotional_readability_approved),
        "ready_for_final_release": bool(
            technical_report.get("passed", False)
            and (physical_report or {}).get("passed", False)
            and generalization_passed
            and artistic_approved
            and emotional_readability_approved
        ),
    }


def prepare_cross_model_trial_package(out_dir, models=("Astra", "Hydrogen")):
    """Create identical matched benchmark packages for cross-model trials."""
    root = Path(out_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    caps = discover_capabilities()
    creative_spec = {
        "benchmark_id": "atelier_genesis_matched_trial_v1",
        "version": VERSION_V2,
        "fps": 24,
        "frames": 96,
        "objective": "Have ActorA walk from the doorway, pick up the unheld ledger from Table_1, hand it to ActorB, and react silently.",
        "budget": {"max_render_minutes": 5, "max_paid_api_credits": 0},
        "approval_requirements": ["technical_correctness", "physical_plausibility", "creator_approval"],
    }
    brief_sha = fingerprint(creative_spec)
    (root / "creative_spec.json").write_text(json.dumps(creative_spec, indent=2), encoding="utf-8")
    (root / "studio_capabilities.json").write_text(json.dumps(caps, indent=2), encoding="utf-8")

    packages = {}
    for model_name in models:
        mdir = root / model_name.lower()
        mdir.mkdir(parents=True, exist_ok=True)
        manifest = {
            "operator": model_name,
            "brief_sha256": brief_sha,
            "status": "pending_execution",
            "instructions": (
                f"Run compile_universal_scene(creative_spec, world) for {model_name} using studio_capabilities.json "
                "without adding custom animation code, then record interventions, custom_lines, and execution output."
            ),
        }
        (mdir / "trial_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        packages[model_name] = str(mdir / "trial_manifest.json")

    return {"root": str(root), "brief_sha256": brief_sha, "packages": packages}


def evaluate_cross_model_trials(runs):
    """Compare completed cross-model runs or honestly report pending status when <2 models ran."""
    completed = [r for r in runs if r.get("execution")]
    if len(completed) < 2:
        return {
            "status": "pending",
            "completed_operators": [r.get("operator") for r in completed],
            "pending_operators": [r.get("operator") for r in runs if not r.get("execution")],
            "comparison": [],
        }
    return {
        "status": "verified",
        "completed_operators": [r.get("operator") for r in completed],
        "pending_operators": [],
        "comparison": compare(completed),
    }
