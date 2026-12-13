"""Persistent Continuity Forge: cross-shot, cross-part & cross-episode state validation (§16)."""


class ContinuityTracker:
    """Tracks canonical character, location, weather, voice, costume & creature state across parts/episodes."""

    def __init__(self, series_id):
        self.series_id = series_id
        self.snapshots = []

    def record_state(
        self,
        *,
        part_id,
        scene_id,
        shot_id,
        location_id,
        architecture_digest="",
        time_of_day="day",
        weather="clear",
        lighting_direction=None,
        characters=None,
        creatures=None,
        delivered_dialogue_ids=None,
        transition_justified=False,
    ):
        snap = {
            "part_id": str(part_id),
            "scene_id": str(scene_id),
            "shot_id": str(shot_id),
            "location_id": str(location_id),
            "architecture_digest": str(architecture_digest),
            "time_of_day": str(time_of_day),
            "weather": str(weather),
            "lighting_direction": list(lighting_direction) if lighting_direction else None,
            "characters": dict(characters or {}),
            "creatures": dict(creatures or {}),
            "delivered_dialogue_ids": list(delivered_dialogue_ids or []),
            "transition_justified": bool(transition_justified),
        }
        self.snapshots.append(snap)
        return snap


def audit_continuity(snapshots):
    """Detect continuity contradictions across shots, scenes, parts & revisits (§16)."""
    contradictions = []
    seen_locations = {}
    delivered_lines = set()
    prev = None

    for snap in snapshots:
        sid = snap["shot_id"]
        loc_id = snap["location_id"]

        # 1. Persistent world revisits must keep architectural identity
        if loc_id in seen_locations and snap["architecture_digest"]:
            if seen_locations[loc_id] and seen_locations[loc_id] != snap["architecture_digest"]:
                contradictions.append({
                    "shot_id": sid,
                    "type": "building_architecture_drift",
                    "detail": f"Location '{loc_id}' architecture changed between visits without revision.",
                })
        elif snap["architecture_digest"]:
            seen_locations[loc_id] = snap["architecture_digest"]

        # 2. Dialogue deduplication across serialized parts
        for dl in snap["delivered_dialogue_ids"]:
            if dl in delivered_lines:
                contradictions.append({
                    "shot_id": sid,
                    "type": "duplicate_dialogue_line",
                    "detail": f"Dialogue line '{dl}' delivered twice without intentional flashback.",
                })
            delivered_lines.add(dl)

        # 3. Shot-to-shot continuity within same scene (unless cut/transition justified)
        if prev is not None and not snap["transition_justified"]:
            if prev["scene_id"] == snap["scene_id"] and prev["weather"] != snap["weather"]:
                contradictions.append({
                    "shot_id": sid,
                    "type": "unexpected_weather_jump",
                    "detail": f"Weather jumped from '{prev['weather']}' to '{snap['weather']}' mid-scene.",
                })
            if prev["scene_id"] == snap["scene_id"] and prev["lighting_direction"] and snap["lighting_direction"]:
                d = sum(abs(a - b) for a, b in zip(prev["lighting_direction"], snap["lighting_direction"]))
                if d > 1.2:
                    contradictions.append({
                        "shot_id": sid,
                        "type": "lighting_direction_flip",
                        "detail": f"Key light direction flipped steeply mid-scene (delta={d:.2f}).",
                    })

            for cid, cstate in snap["characters"].items():
                pstate = prev["characters"].get(cid)
                if not pstate:
                    continue
                if prev["scene_id"] == snap["scene_id"]:
                    for attr, err_code in (
                        ("costume", "costume_changed_unexplained"),
                        ("hairstyle", "hairstyle_changed_unexplained"),
                        ("voice_id", "voice_id_changed"),
                    ):
                        if pstate.get(attr) and cstate.get(attr) and pstate[attr] != cstate[attr]:
                            contradictions.append({
                                "shot_id": sid,
                                "character_id": cid,
                                "type": err_code,
                                "detail": f"{cid} {attr} changed '{pstate[attr]}' -> '{cstate[attr]}'.",
                            })
                    prev_acc = set(pstate.get("accessories", []))
                    cur_acc = set(cstate.get("accessories", []))
                    missing_acc = prev_acc - cur_acc
                    if missing_acc:
                        contradictions.append({
                            "shot_id": sid,
                            "character_id": cid,
                            "type": "accessory_disappeared",
                            "detail": f"{cid} lost accessories mid-scene: {sorted(missing_acc)}.",
                        })
                    if pstate.get("position") and cstate.get("position"):
                        dist_m = sum((a - b) ** 2 for a, b in zip(pstate["position"], cstate["position"])) ** 0.5
                        if dist_m > 3.5:
                            contradictions.append({
                                "shot_id": sid,
                                "character_id": cid,
                                "type": "character_teleportation",
                                "detail": f"{cid} jumped {dist_m:.2f}m between shots without blocking transition.",
                            })
                elif pstate.get("voice_id") and cstate.get("voice_id") and pstate["voice_id"] != cstate["voice_id"]:
                    contradictions.append({
                        "shot_id": sid,
                        "character_id": cid,
                        "type": "voice_id_changed_across_scenes",
                        "detail": f"{cid} voice changed across scenes '{pstate['voice_id']}' -> '{cstate['voice_id']}'.",
                    })

            for cr_id, cr_s in snap["creatures"].items():
                pcr = prev["creatures"].get(cr_id)
                if pcr and abs(float(pcr.get("scale", 1.0)) - float(cr_s.get("scale", 1.0))) > 0.25:
                    contradictions.append({
                        "shot_id": sid,
                        "creature_id": cr_id,
                        "type": "inconsistent_creature_scale",
                        "detail": f"Creature '{cr_id}' scale drifted from {pcr.get('scale')} to {cr_s.get('scale')}.",
                    })

        prev = snap

    return {
        "passed": len(contradictions) == 0,
        "checked_snapshots": len(snapshots),
        "contradictions": contradictions,
    }
