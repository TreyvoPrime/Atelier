"""Universal Scene Compiler (atelier.genesis/2) — Intent-to-Plan & Generalized Action Framework.

Decouples high-level narrative/performance intentions from asset-specific bindings,
supports SemanticWorld resolution, dynamic unheld object pickup/carry/transfer/place,
general 3D gaze solving, silent emotional reactions, and backward compatibility
with Performance Score v1 (atelier.performance/1).
"""
from dataclasses import asdict, dataclass, field
import json

from director.score import Invalid, compile_score, fingerprint
from studio.semantic_world import SemanticWorld


VERSION_V2 = "atelier.genesis/2"

GENESIS_ACTIONS = {
    "walk": {"layer": "locomotion", "requires": ("armature",), "updates_world": True},
    "turn": {"layer": "locomotion", "requires": ("armature",), "updates_world": True},
    "sit": {"layer": "posture", "requires": ("armature",), "updates_world": True},
    "stand": {"layer": "posture", "requires": ("armature",), "updates_world": True},
    "reach": {"layer": "arm", "requires": ("armature", "hands"), "updates_world": False},
    "pick_up": {"layer": "attachment", "requires": ("armature", "hands"), "updates_world": True},
    "grasp": {"layer": "attachment", "requires": ("armature", "hands"), "updates_world": True},
    "carry": {"layer": "locomotion", "requires": ("armature", "hands"), "updates_world": True},
    "transfer": {"layer": "attachment", "requires": ("armature", "hands"), "updates_world": True},
    "place": {"layer": "attachment", "requires": ("armature", "hands"), "updates_world": True},
    "look": {"layer": "head", "requires": ("head",), "updates_world": False},
    "notice": {"layer": "head", "requires": ("head",), "updates_world": False},
    "listen": {"layer": "head", "requires": ("head",), "updates_world": False},
    "speak": {"layer": "speech", "requires": ("jaw",), "updates_world": False},
    "express": {"layer": "face", "requires": (), "updates_world": False},
    "react": {"layer": "face", "requires": (), "updates_world": False},
    "background_walk": {"layer": "crowd", "requires": ("armature",), "updates_world": True},
    "dash": {"layer": "combat_locomotion", "requires": ("armature",), "updates_world": True},
    "strike": {"layer": "combat", "requires": ("armature", "hands"), "updates_world": False},
    "parry": {"layer": "combat", "requires": ("armature", "hands"), "updates_world": False},
    "clash": {"layer": "combat", "requires": ("armature", "hands"), "updates_world": True},
    "recoil": {"layer": "combat_motion", "requires": ("armature",), "updates_world": True},
    "hit_stop": {"layer": "temporal", "requires": (), "updates_world": False},
}


@dataclass(frozen=True)
class UniversalCue:
    actor: str
    action: str
    start: int
    end: int
    target: str
    strength: float = 1.0
    params: dict = field(default_factory=dict)


@dataclass(frozen=True)
class UniversalExecutionPlan:
    version: str
    fps: int
    frames: int
    cues: tuple[UniversalCue, ...]
    resolved_paths: dict
    resolved_gaze: dict
    world_transitions: tuple[dict, ...]
    unsupported_cases: tuple[dict, ...]
    fingerprint: str


def _expand_high_level_intent(intent_row, world: SemanticWorld, fps: int, max_frames: int):
    """Expand high-level creative intentions into atomic generalized cues."""
    kind = intent_row.get("intent")
    actor_id = intent_row.get("actor")
    start = int(intent_row.get("start", 1))
    end = int(intent_row.get("end", max_frames))
    target = intent_row.get("target", "")
    if not kind:
        return [intent_row]

    mid = start + max(1, (end - start) // 2)
    if kind == "enter_and_sit":
        seat = world.objects.get(target)
        approach = seat.approach_point() if seat else (0.0, 0.0, 0.0)
        walk_end = min(end - 12, start + max(12, int((end - start) * 0.68)))
        return [
            {"actor": actor_id, "action": "walk", "start": start, "end": walk_end, "target": target, "params": {"destination": approach}},
            {"actor": actor_id, "action": "look", "start": start + 2, "end": walk_end, "target": target, "strength": 0.85},
            {"actor": actor_id, "action": "sit", "start": walk_end + 1, "end": end, "target": target},
        ]
    if kind == "exchange_object":
        receiver = intent_row.get("receiver")
        prop_id = target
        t_pick = start + max(8, int((end - start) * 0.25))
        t_walk = t_pick + max(8, int((end - start) * 0.25))
        t_xfer = t_walk + max(8, int((end - start) * 0.25))
        return [
            {"actor": actor_id, "action": "walk", "start": start, "end": t_pick - 1, "target": prop_id},
            {"actor": actor_id, "action": "pick_up", "start": t_pick, "end": t_pick + 6, "target": prop_id},
            {"actor": actor_id, "action": "carry", "start": t_pick + 7, "end": t_walk, "target": receiver, "params": {"prop": prop_id}},
            {"actor": actor_id, "action": "transfer", "start": t_walk + 1, "end": t_xfer, "target": prop_id, "params": {"receiver": receiver}},
            {"actor": receiver, "action": "look", "start": t_pick, "end": end, "target": actor_id, "strength": 0.9},
            {"actor": receiver, "action": "place", "start": t_xfer + 1, "end": end, "target": intent_row.get("place_target", prop_id), "params": {"prop": prop_id}},
        ]
    if kind == "notice_in_passing":
        return [
            {"actor": actor_id, "action": "walk", "start": start, "end": end, "target": intent_row.get("destination_id", target), "params": {"destination": intent_row.get("destination")}},
            {"actor": actor_id, "action": "notice", "start": max(start + 4, mid - 12), "end": min(end, mid + 24), "target": target, "strength": 0.95},
        ]
    if kind == "silent_reaction":
        return [
            {"actor": actor_id, "action": "look", "start": start, "end": end, "target": target, "strength": 0.85},
            {"actor": actor_id, "action": "express", "start": start + 2, "end": end, "target": intent_row.get("emotion", "concern"), "strength": float(intent_row.get("strength", 0.85)), "params": {"asymmetry": float(intent_row.get("asymmetry", 0.25))}},
        ]
    if kind == "background_stroll":
        return [
            {"actor": actor_id, "action": "background_walk", "start": start, "end": end, "target": target, "params": {"destination": intent_row.get("destination")}},
        ]
    if kind == "sakuga_clash":
        defender = intent_row.get("defender") or target
        t_dash = start + max(3, int((end - start) * 0.25))
        t_strike = t_dash + max(2, int((end - start) * 0.15))
        hold_frames = int(intent_row.get("hit_stop_frames", 4))
        t_hold_end = min(end - 2, t_strike + hold_frames)
        return [
            {"actor": actor_id, "action": "dash", "start": start, "end": t_dash, "target": defender, "params": {"destination": intent_row.get("destination")}},
            {"actor": actor_id, "action": "look", "start": start, "end": end, "target": defender, "strength": 0.95},
            {"actor": actor_id, "action": "strike", "start": t_dash + 1, "end": t_strike, "target": defender, "strength": 1.0},
            {"actor": defender, "action": "parry", "start": max(start + 1, t_dash), "end": t_strike, "target": actor_id, "strength": 0.95},
            {"actor": actor_id, "action": "hit_stop", "start": t_strike, "end": t_hold_end, "target": defender, "params": {"hit_stop_frames": hold_frames, "stepped_cadence": int(intent_row.get("stepped_cadence", 2))}},
            {"actor": actor_id, "action": "clash", "start": t_strike, "end": t_hold_end, "target": defender, "strength": 1.0},
            {"actor": defender, "action": "recoil", "start": t_hold_end + 1, "end": end, "target": actor_id, "strength": 0.85, "params": {"impulse": intent_row.get("impulse", [0.0, 1.4, 0.2])}},
        ]
    raise Invalid("unsupported", "intent", f"Unknown high-level intent: {kind}")


def compile_universal_scene(spec, world: SemanticWorld | None = None, *, bindings=None):
    """Compile either a Performance Score v1 recipe or an Atelier Genesis v2 universal specification."""
    if not isinstance(spec, dict):
        raise Invalid("schema", "$", "Scene specification must be a JSON object")

    # Backward compatibility bridge for Performance Score v1
    if spec.get("version") == "atelier.performance/1":
        if bindings is None:
            raise Invalid("binding", "$", "atelier.performance/1 requires explicit bindings")
        v1 = compile_score(spec, bindings)
        cues = tuple(UniversalCue(c.actor, c.action, c.start, c.end, c.target, c.strength) for c in v1.cues)
        return UniversalExecutionPlan(
            version=v1.version,
            fps=v1.fps,
            frames=v1.frames,
            cues=cues,
            resolved_paths={},
            resolved_gaze={},
            world_transitions=(),
            unsupported_cases=(),
            fingerprint=v1.fingerprint,
        )

    if spec.get("version") != VERSION_V2:
        raise Invalid("schema", "version", f"Expected {VERSION_V2} or atelier.performance/1")

    fps = int(spec.get("fps", 24))
    frames = int(spec.get("frames", 240))
    if fps <= 0 or frames <= 1:
        raise Invalid("timeline", "$", "fps > 0 and frames > 1 required")

    sim_world = world.clone() if world is not None else SemanticWorld.from_spec(spec.get("world", {}))
    raw_items = spec.get("actions") or spec.get("intentions") or []
    if not isinstance(raw_items, list) or not raw_items:
        raise Invalid("schema", "actions", "Provide nonempty actions or intentions")

    expanded = []
    for row in raw_items:
        if "intent" in row:
            expanded.extend(_expand_high_level_intent(row, sim_world, fps, frames))
        else:
            expanded.append(row)

    cues = []
    for idx, row in enumerate(expanded):
        path = f"actions[{idx}]"
        act = row.get("action")
        actor_id = row.get("actor")
        target = str(row.get("target", ""))
        start = int(row.get("start", 0))
        end = int(row.get("end", 0))
        strength = float(row.get("strength", 1.0))
        params = dict(row.get("params") or {})

        if act not in GENESIS_ACTIONS:
            raise Invalid("unsupported", path, f"Unsupported action: {act}")
        if actor_id not in sim_world.characters:
            raise Invalid("binding", path, f"Actor {actor_id!r} missing from SemanticWorld")
        if not 1 <= start <= end <= frames:
            raise Invalid("range", path, f"Invalid frame range [{start}, {end}] for frames={frames}")
        if not (0.0 < strength <= 1.0):
            raise Invalid("strength", path, "Strength must be in (0, 1]")

        char = sim_world.characters[actor_id]
        for req in GENESIS_ACTIONS[act]["requires"]:
            if not char.rig_capabilities.get(req, False):
                raise Invalid("capability", path, f"{actor_id} lacks required rig capability '{req}' for '{act}'")
        cues.append(UniversalCue(actor_id, act, start, end, target, strength, params))

    cues.sort(key=lambda c: (c.start, c.actor, c.action))

    resolved_paths = {}
    resolved_gaze = {}
    transitions = []
    unsupported = []

    for cue in cues:
        char = sim_world.characters[cue.actor]
        if cue.action in ("walk", "carry", "background_walk", "dash"):
            dest = cue.params.get("destination")
            if dest is None:
                if cue.target in sim_world.objects:
                    dest = sim_world.objects[cue.target].approach_point()
                elif cue.target in sim_world.characters:
                    tx, ty, tz = sim_world.characters[cue.target].position
                    dest = (tx - 0.8, ty, tz)
                else:
                    raise Invalid("target", cue.target, f"Cannot resolve destination for {cue.action}")
            pts = sim_world.walkable_path(char.position[:2], dest[:2])
            resolved_paths[f"{cue.actor}:{cue.start}:{cue.end}"] = pts
            old_pos = char.position
            char.position = (float(dest[0]), float(dest[1]), float(dest[2] if len(dest) > 2 else old_pos[2]))
            char.posture = "walking"
            transitions.append({"frame": cue.end, "actor": cue.actor, "event": cue.action, "pos": char.position})

        elif cue.action == "sit":
            seat = sim_world.objects.get(cue.target)
            if seat is None or seat.purpose != "seat":
                raise Invalid("target", cue.target, "Sit requires a semantic seat object")
            if seat.state.startswith("occupied_by:") and seat.state != f"occupied_by:{cue.actor}":
                raise Invalid("precondition", cue.target, f"Seat already occupied ({seat.state})")
            char.posture = "seated"
            char.seated_on = cue.target
            char.position = (seat.position[0], seat.position[1], seat.top_surface_z() - char.hip_height_m * 0.45)
            seat.state = f"occupied_by:{cue.actor}"
            transitions.append({"frame": cue.start, "actor": cue.actor, "event": "sit", "seat": cue.target})

        elif cue.action == "stand":
            if char.seated_on and char.seated_on in sim_world.objects:
                sim_world.objects[char.seated_on].state = "idle"
            char.seated_on = None
            char.posture = "standing"
            transitions.append({"frame": cue.start, "actor": cue.actor, "event": "stand"})

        elif cue.action in ("pick_up", "grasp"):
            prop = sim_world.objects.get(cue.target)
            if prop is None:
                raise Invalid("target", cue.target, "Prop missing from SemanticWorld")
            if prop.held_by is not None and prop.held_by != cue.actor:
                raise Invalid("ownership", cue.target, f"Prop already held by {prop.held_by}")
            prop.held_by = cue.actor
            prop.state = f"held_by:{cue.actor}"
            char.holding = cue.target
            if not char.rig_capabilities.get("fingers"):
                unsupported.append({"actor": cue.actor, "action": cue.action, "note": "No finger bones; using wrist socket grip proxy."})
            transitions.append({"frame": cue.start, "actor": cue.actor, "event": cue.action, "prop": cue.target})

        elif cue.action == "transfer":
            prop = sim_world.objects.get(cue.target)
            receiver_id = cue.params.get("receiver")
            if prop is None or receiver_id not in sim_world.characters:
                raise Invalid("target", cue.target, "Transfer requires valid prop and receiver character")
            if prop.held_by != cue.actor:
                raise Invalid("ownership", cue.target, f"{cue.actor} does not hold {cue.target} to transfer")
            rec = sim_world.characters[receiver_id]
            if not rec.rig_capabilities.get("hands"):
                raise Invalid("capability", receiver_id, "Receiver lacks hand capability")
            prop.held_by = receiver_id
            prop.state = f"held_by:{receiver_id}"
            char.holding = None
            rec.holding = cue.target
            transitions.append({"frame": cue.end, "from": cue.actor, "to": receiver_id, "event": "transfer", "prop": cue.target})

        elif cue.action == "place":
            prop_id = cue.params.get("prop") or char.holding or cue.target
            prop = sim_world.objects.get(prop_id)
            if prop is None or prop.held_by != cue.actor:
                raise Invalid("ownership", prop_id, f"{cue.actor} is not holding {prop_id} to place")
            surf = sim_world.objects.get(cue.target)
            if surf is not None and surf.object_id != prop.object_id:
                prop.position = (surf.position[0], surf.position[1], surf.top_surface_z())
                prop.supported_by = surf.object_id
            prop.held_by = None
            prop.state = "idle"
            char.holding = None
            transitions.append({"frame": cue.end, "actor": cue.actor, "event": "place", "prop": prop_id, "surface": cue.target})

        elif cue.action in ("look", "notice", "listen"):
            g = sim_world.solve_gaze_angles(cue.actor, cue.target)
            if g is not None:
                resolved_gaze[f"{cue.actor}:{cue.action}:{cue.start}"] = g

        elif cue.action in ("clash", "hit_stop", "recoil", "strike", "parry"):
            transitions.append({
                "frame": cue.start,
                "end_frame": cue.end,
                "actor": cue.actor,
                "event": cue.action,
                "target": cue.target,
                "params": cue.params,
            })

    fp_payload = {
        "version": VERSION_V2,
        "fps": fps,
        "frames": frames,
        "cues": [asdict(c) for c in cues],
        "resolved_paths": resolved_paths,
        "resolved_gaze": resolved_gaze,
    }
    return UniversalExecutionPlan(
        version=VERSION_V2,
        fps=fps,
        frames=frames,
        cues=tuple(cues),
        resolved_paths=resolved_paths,
        resolved_gaze=resolved_gaze,
        world_transitions=tuple(transitions),
        unsupported_cases=tuple(unsupported),
        fingerprint=fingerprint(fp_payload),
    )
