"""Director Forge — lazy public API; native compilers need not import bpy."""
from importlib import import_module

_EXPORTS = {
    'ARBITRATION_PRIORITY': 'director.core',
    'BUILTIN_DIRECTION_PROFILES': 'director.core',
    'CONFLICT_CATEGORIES': 'director.core',
    'EmotionalBeat': 'director.core',
    'ForgeRequest': 'director.core',
    'ForgeResponse': 'director.core',
    'ProductionDirectionProfile': 'director.core',
    'SceneIntentManifest': 'director.core',
    'analyze_narrative_script': 'director.core',
    'build_scene_intent': 'director.core',
    'discover_studio_forges': 'director.core',
    'resolve_creative_conflict': 'director.core',
    'CameraCandidateEvaluator': 'director.orchestrator',
    'DirectorForge': 'director.orchestrator',
    'DirectionMemory': 'director.orchestrator',
    'apply_artistic_restraint': 'director.orchestrator',
    'direct_scene_acting': 'director.orchestrator',
    'director_workbench_snapshot': 'director.orchestrator',
    'plan_shots_with_direction': 'director.orchestrator',
    'review_against_intent': 'director.orchestrator',
}
__all__ = list(_EXPORTS)

def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value

def __dir__():
    return sorted(set(globals()) | set(__all__))
