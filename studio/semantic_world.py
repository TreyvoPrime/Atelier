"""Semantic World Understanding for Atelier Genesis.

Provides a unified, inspectable representation of environments, objects,
interaction anchors, walkable areas, seating surfaces, graspable props, and
character anatomical/rig capabilities — usable both headless (pure Python specs)
and directly inside live Blender scenes.
"""
from dataclasses import asdict, dataclass, field
from math import atan2, cos, degrees, radians, sin, sqrt


@dataclass
class SemanticObject:
    """Semantic model of a prop, furniture piece, architectural element, or surface."""

    object_id: str
    purpose: str  # seat | table | prop | architecture | terrain | doorway | landmark
    position: tuple[float, float, float]
    dimensions: tuple[float, float, float]
    walkable: bool = False
    occludes: bool = True
    facing_deg: float = 0.0
    seating_surface: dict | None = None  # {"z": float, "normal": (0,0,1), "approach_offset": (dx, dy)}
    graspable_regions: list = field(default_factory=list)
    interaction_anchors: dict = field(default_factory=dict)
    material_properties: dict = field(default_factory=dict)
    state: str = "idle"
    held_by: str | None = None
    supported_by: str | None = None

    @property
    def aabb(self):
        cx, cy, cz = self.position
        w, d, h = self.dimensions
        return (
            (cx - w * 0.5, cy - d * 0.5, cz),
            (cx + w * 0.5, cy + d * 0.5, cz + h),
        )

    def approach_point(self, offset_m=0.65):
        if "approach" in self.interaction_anchors:
            return tuple(self.interaction_anchors["approach"])
        if self.seating_surface and "approach_offset" in self.seating_surface:
            dx, dy = self.seating_surface["approach_offset"]
            return (self.position[0] + dx, self.position[1] + dy, self.position[2])
        rad = radians(self.facing_deg)
        return (
            round(self.position[0] + sin(rad) * offset_m, 4),
            round(self.position[1] - cos(rad) * offset_m, 4),
            round(self.position[2], 4),
        )

    def top_surface_z(self):
        if self.seating_surface and "z" in self.seating_surface:
            return float(self.seating_surface["z"])
        return float(self.position[2] + self.dimensions[2])


@dataclass
class SemanticCharacter:
    """Anatomical, rig, locomotion, and expression profile for an actor."""

    actor_id: str
    position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    facing_deg: float = 0.0
    height_m: float = 1.70
    eye_height_m: float = 1.56
    hip_height_m: float = 0.90
    arm_reach_m: float = 0.68
    stride_m: float = 0.62
    rig_capabilities: dict = field(default_factory=lambda: {
        "armature": True,
        "eyes": True,
        "head": True,
        "neck": True,
        "jaw": True,
        "hands": True,
        "fingers": False,
        "shape_keys": [],
    })
    locomotion_profile: dict = field(default_factory=lambda: {"walk_speed_mps": 1.25, "turn_rate_deg_s": 180.0})
    expression_controls: list = field(default_factory=lambda: ["brow_inner", "brow_outer", "blink", "smile", "frown"])
    limitations: list = field(default_factory=list)
    posture: str = "standing"  # standing | seated | walking
    holding: str | None = None
    seated_on: str | None = None

    def eye_world_position(self):
        z_off = self.eye_height_m - (0.42 if self.posture == "seated" else 0.0)
        return (self.position[0], self.position[1], self.position[2] + z_off)


class SemanticWorld:
    """Queryable spatial and relational model of actors, objects, and walkable zones."""

    def __init__(self, *, objects=None, characters=None, walkable_bounds=((-60.0, -60.0), (60.0, 60.0))):
        self.objects = {o.object_id: o for o in (objects or ())}
        self.characters = {c.actor_id: c for c in (characters or ())}
        self.walkable_bounds = walkable_bounds

    def clone(self):
        return SemanticWorld(
            objects=[SemanticObject(**asdict(o)) for o in self.objects.values()],
            characters=[SemanticCharacter(**asdict(c)) for c in self.characters.values()],
            walkable_bounds=self.walkable_bounds,
        )

    def get_target_position(self, target_id):
        if target_id in self.characters:
            c = self.characters[target_id]
            return c.eye_world_position()
        if target_id in self.objects:
            o = self.objects[target_id]
            if o.purpose == "prop":
                return (o.position[0], o.position[1], o.position[2] + o.dimensions[2] * 0.5)
            return o.position
        return None

    def solve_gaze_angles(self, actor_id, target_id):
        """Compute world-space yaw and pitch (radians) from actor eye position to any 3D target."""
        actor = self.characters.get(actor_id)
        tgt_pos = self.get_target_position(target_id)
        if actor is None or tgt_pos is None:
            return None
        ex, ey, ez = actor.eye_world_position()
        dx = tgt_pos[0] - ex
        dy = tgt_pos[1] - ey
        dz = tgt_pos[2] - ez
        horiz = max(1e-4, sqrt(dx * dx + dy * dy))
        world_yaw = atan2(dx, dy)
        actor_rad = radians(actor.facing_deg)
        rel_yaw = atan2(sin(world_yaw - actor_rad), cos(world_yaw - actor_rad))
        pitch = atan2(dz, horiz)
        return {
            "relative_yaw_rad": round(rel_yaw, 4),
            "relative_yaw_deg": round(degrees(rel_yaw), 2),
            "pitch_rad": round(pitch, 4),
            "pitch_deg": round(degrees(pitch), 2),
            "distance_m": round(sqrt(dx * dx + dy * dy + dz * dz), 3),
            "needs_body_turn": abs(degrees(rel_yaw)) > 55.0,
        }

    def walkable_path(self, start_xy, end_xy, *, clearance_m=0.38):
        """Compute collision-free 2D waypoints avoiding non-walkable occluding objects."""
        sx, sy = float(start_xy[0]), float(start_xy[1])
        ex, ey = float(end_xy[0]), float(end_xy[1])
        obstacles = [
            o for o in self.objects.values()
            if o.occludes and not o.walkable and o.purpose in ("architecture", "table", "seat", "landmark")
        ]

        def _segment_hits(ax, ay, bx, by, obs):
            (ox0, oy0, _), (ox1, oy1, _) = obs.aabb
            ox0 -= clearance_m
            oy0 -= clearance_m
            ox1 += clearance_m
            oy1 += clearance_m
            for step in range(1, 16):
                t = step / 16.0
                px = ax + (bx - ax) * t
                py = ay + (by - ay) * t
                if ox0 <= px <= ox1 and oy0 <= py <= oy1:
                    return True
            return False

        blocking = [o for o in obstacles if _segment_hits(sx, sy, ex, ey, o)]
        if not blocking:
            return [(round(sx, 3), round(sy, 3)), (round(ex, 3), round(ey, 3))]

        # Route cleanly around the first blocking obstacle via nearest clear corner
        obs = blocking[0]
        (ox0, oy0, _), (ox1, oy1, _) = obs.aabb
        pad = clearance_m + 0.25
        corners = [
            (ox0 - pad, oy0 - pad),
            (ox1 + pad, oy0 - pad),
            (ox0 - pad, oy1 + pad),
            (ox1 + pad, oy1 + pad),
        ]
        valid = [
            c for c in corners
            if not any(_segment_hits(sx, sy, c[0], c[1], o) or _segment_hits(c[0], c[1], ex, ey, o) for o in obstacles)
        ]
        best = min(
            valid or corners,
            key=lambda c: hypot_dist(sx, sy, c[0], c[1]) + hypot_dist(c[0], c[1], ex, ey),
        )
        return [
            (round(sx, 3), round(sy, 3)),
            (round(best[0], 3), round(best[1], 3)),
            (round(ex, 3), round(ey, 3)),
        ]

    @classmethod
    def from_spec(cls, spec):
        """Construct a SemanticWorld from a pure-Python scene specification dict."""
        objs = [SemanticObject(**row) for row in spec.get("objects", [])]
        chars = [SemanticCharacter(**row) for row in spec.get("characters", [])]
        bounds = tuple(tuple(b) for b in spec.get("walkable_bounds", ((-60.0, -60.0), (60.0, 60.0))))
        return cls(objects=objs, characters=chars, walkable_bounds=bounds)

    @classmethod
    def from_blender_scene(cls, scene):
        """Extract semantic world objects and characters directly from a live Blender scene."""
        import bpy
        from mathutils import Vector

        objs = []
        chars = []
        for obj in scene.objects:
            if obj.hide_render:
                continue
            low = obj.name.lower()
            if obj.type == "ARMATURE":
                meshes = [m for m in scene.objects if m.type == "MESH" and m.find_armature() == obj]
                pts = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
                h = (max(p.z for p in pts) - min(p.z for p in pts)) if pts else 1.70
                bones = {b.name for b in obj.data.bones}
                skeys = []
                for m in meshes:
                    if m.data.shape_keys:
                        skeys.extend(k.name for k in m.data.shape_keys.key_blocks if k.name != "Basis")
                root = obj.parent or obj
                pos = root.matrix_world.translation
                chars.append(SemanticCharacter(
                    actor_id=obj.get("actor_id") or root.name,
                    position=(round(pos.x, 3), round(pos.y, 3), round(pos.z, 3)),
                    facing_deg=round(degrees(root.rotation_euler.z), 1),
                    height_m=round(h, 3),
                    eye_height_m=round(h * 0.91, 3),
                    hip_height_m=round(h * 0.52, 3),
                    rig_capabilities={
                        "armature": True,
                        "eyes": any("eye" in b.lower() for b in bones) or any("look" in s.lower() for s in skeys),
                        "head": any("head" in b.lower() for b in bones),
                        "neck": any("neck" in b.lower() for b in bones),
                        "jaw": any("jaw" in b.lower() for b in bones) or "jawOpen" in skeys,
                        "hands": any("hand" in b.lower() for b in bones),
                        "fingers": any("index" in b.lower() or "thumb" in b.lower() for b in bones),
                        "shape_keys": sorted(set(skeys)),
                    },
                ))
            elif obj.type == "MESH":
                pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
                if not pts:
                    continue
                xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
                w, d, h = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
                cx, cy, min_z = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
                purpose = obj.get("semantic_purpose")
                if not purpose:
                    if any(t in low for t in ("chair", "bench", "stool", "seat")):
                        purpose = "seat"
                    elif any(t in low for t in ("table", "counter", "desk", "stall")):
                        purpose = "table"
                    elif any(t in low for t in ("floor", "terrain", "cobble", "road")):
                        purpose = "terrain"
                    elif any(t in low for t in ("wall", "roof", "house", "palace", "arch")):
                        purpose = "architecture"
                    else:
                        purpose = "prop"
                seating = {"z": round(min_z + h * 0.48, 3), "normal": (0, 0, 1)} if purpose == "seat" else None
                objs.append(SemanticObject(
                    object_id=obj.name,
                    purpose=purpose,
                    position=(round(cx, 3), round(cy, 3), round(min_z, 3)),
                    dimensions=(round(w, 3), round(d, 3), round(h, 3)),
                    walkable=(purpose == "terrain" or bool(obj.get("walkable"))),
                    occludes=(purpose not in ("terrain", "prop")),
                    facing_deg=round(degrees(obj.rotation_euler.z), 1),
                    seating_surface=seating,
                ))
        return cls(objects=objs, characters=chars)


def hypot_dist(x0, y0, x1, y1):
    return sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
