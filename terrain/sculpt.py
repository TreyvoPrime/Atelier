"""Non-destructive terrain sculpting brushes, dependency-aware edit layers, and terrain stamps."""
from copy import deepcopy
from math import cos, radians, sin

import numpy as np

from terrain.landforms import smooth_heightfield


BRUSH_OPS = (
    "raise",
    "lower",
    "smooth",
    "flatten",
    "terrace",
    "sharpen",
    "erode_local",
    "noise",
    "stamp",
    "ramp",
    "slope_adjust",
)

LAYER_ORDER_PRECEDENCE = {
    "landform": 0,
    "erosion": 1,
    "hydrology": 2,
    "roads": 3,
    "architecture": 4,
    "sculpt": 5,
}


def _protected_mask(gx, gy, protected_regions):
    """Return [0..1] editable mask where 0 = locked/protected, 1 = editable."""
    editable = np.ones_like(gx, dtype=np.float64)
    for reg in protected_regions or ():
        cx, cy = float(reg.get("center_x", 0.0)), float(reg.get("center_y", 0.0))
        rad = max(0.5, float(reg.get("radius", 5.0)))
        dist = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
        editable[dist <= rad] = 0.0
    return editable


def _brush_falloff(gx, gy, cx, cy, radius, falloff="smooth", shape="circle"):
    if shape == "square":
        dist = np.maximum(np.abs(gx - cx), np.abs(gy - cy))
    else:
        dist = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
    t = np.clip(1.0 - dist / max(0.1, float(radius)), 0.0, 1.0)
    if falloff == "linear":
        return t
    if falloff == "sharp":
        return t * t
    return t * t * (3.0 - 2.0 * t)


def apply_sculpt_brush(
    heightfield,
    width,
    length,
    op,
    center=(0.0, 0.0),
    radius=8.0,
    strength=1.0,
    falloff="smooth",
    shape="circle",
    symmetry="none",
    target_height=None,
    end_point=None,
    steps=5,
    protected_regions=(),
    seed=11,
):
    """Apply a non-destructive brush stroke onto a heightfield delta/copy while obeying protected regions."""
    if op not in BRUSH_OPS:
        raise ValueError(f"Unsupported sculpt operation: {op}")

    res_y, res_x = heightfield.shape
    xs = np.linspace(-width * 0.5, width * 0.5, res_x, dtype=np.float64)
    ys = np.linspace(-length * 0.5, length * 0.5, res_y, dtype=np.float64)
    gx, gy = np.meshgrid(xs, ys)
    prot = _protected_mask(gx, gy, protected_regions)

    centers = [tuple(center)]
    if symmetry == "x":
        centers.append((-center[0], center[1]))
    elif symmetry == "y":
        centers.append((center[0], -center[1]))

    out = heightfield.copy()
    for cx, cy in centers:
        w = _brush_falloff(gx, gy, cx, cy, radius, falloff=falloff, shape=shape) * prot
        if not np.any(w > 0):
            continue
        if op == "raise":
            out += w * strength
        elif op == "lower":
            out -= w * strength
        elif op == "smooth":
            sm = smooth_heightfield(out, iterations=max(1, int(round(strength * 3))))
            out = out * (1.0 - w) + sm * w
        elif op == "flatten":
            # Target center height if unspecified
            ix = int(np.clip((cx / width + 0.5) * (res_x - 1), 0, res_x - 1))
            iy = int(np.clip((cy / length + 0.5) * (res_y - 1), 0, res_y - 1))
            t_h = float(out[iy, ix]) if target_height is None else float(target_height)
            alpha = np.clip(w * min(1.0, abs(strength)), 0.0, 1.0)
            out = out * (1.0 - alpha) + t_h * alpha
        elif op == "terrace":
            step_h = max(0.4, 2.0 / max(1, int(steps)))
            terraced = np.round(out / step_h) * step_h
            alpha = np.clip(w * min(1.0, abs(strength)), 0.0, 1.0)
            out = out * (1.0 - alpha) + terraced * alpha
        elif op == "sharpen":
            sm = smooth_heightfield(out, iterations=1)
            out = out + (out - sm) * w * strength * 1.5
        elif op == "erode_local":
            sm = smooth_heightfield(out, iterations=2)
            diff = np.minimum(0.0, sm - out)
            out = out + diff * w * min(1.0, strength)
        elif op == "noise":
            rng = np.random.default_rng(seed)
            out += rng.normal(0.0, 0.35 * strength, size=out.shape) * w
        elif op == "ramp":
            ex, ey = end_point if end_point is not None else (cx + radius, cy)
            vx, vy = ex - cx, ey - cy
            len2 = max(1e-4, vx * vx + vy * vy)
            proj = np.clip(((gx - cx) * vx + (gy - cy) * vy) / len2, 0.0, 1.0)
            ix0 = int(np.clip((cx / width + 0.5) * (res_x - 1), 0, res_x - 1))
            iy0 = int(np.clip((cy / length + 0.5) * (res_y - 1), 0, res_y - 1))
            ix1 = int(np.clip((ex / width + 0.5) * (res_x - 1), 0, res_x - 1))
            iy1 = int(np.clip((ey / length + 0.5) * (res_y - 1), 0, res_y - 1))
            h0 = float(out[iy0, ix0])
            h1 = float(out[iy1, ix1]) if target_height is None else float(target_height)
            ramp_h = h0 + (h1 - h0) * proj
            alpha = np.clip(w * min(1.0, abs(strength)), 0.0, 1.0)
            out = out * (1.0 - alpha) + ramp_h * alpha
        elif op == "slope_adjust":
            # Tilts local region gently toward center gradient
            dy, dx = np.gradient(out)
            out = out - (dx * (gx - cx) + dy * (gy - cy)) * 0.05 * w * strength
    return out


class TerrainStamp:
    """Reusable stamped height pattern (peak, crater, plateau, valley, cliff, embankment, or custom array)."""

    def __init__(self, stamp_id, pattern):
        self.stamp_id = stamp_id
        self.pattern = np.asarray(pattern, dtype=np.float64)

    @classmethod
    def builtin(cls, kind, size=48):
        xs = np.linspace(-1.0, 1.0, size)
        ys = np.linspace(-1.0, 1.0, size)
        gx, gy = np.meshgrid(xs, ys)
        r = np.sqrt(gx * gx + gy * gy)
        falloff = np.clip(1.0 - r, 0.0, 1.0)
        falloff = falloff * falloff * (3.0 - 2.0 * falloff)

        if kind == "crater":
            pat = (-np.exp(-(r ** 2) / 0.16) + 0.45 * np.exp(-((r - 0.52) ** 2) / 0.04)) * falloff
        elif kind == "peak":
            pat = np.power(falloff, 1.5)
        elif kind == "plateau":
            pat = np.clip((0.65 - r) * 3.5, 0.0, 1.0) * falloff
        elif kind == "valley":
            pat = -np.exp(-(gx * gx) / 0.18) * falloff
        elif kind == "cliff":
            pat = np.clip((gx + 0.15) * 2.5, 0.0, 1.0) * falloff
        elif kind == "embankment":
            pat = np.exp(-(gx * gx) / 0.25) * falloff
        else:
            raise ValueError(f"Unknown built-in terrain stamp: {kind}")
        return cls(kind, pat)

    def apply(self, heightfield, width, length, center=(0.0, 0.0), scale_xy=16.0, scale_z=4.0, rotation_deg=0.0, blend="add", protected_regions=()):
        res_y, res_x = heightfield.shape
        xs = np.linspace(-width * 0.5, width * 0.5, res_x) - center[0]
        ys = np.linspace(-length * 0.5, length * 0.5, res_y) - center[1]
        gx, gy = np.meshgrid(xs, ys)

        ang = radians(-rotation_deg)
        rx = (gx * cos(ang) - gy * sin(ang)) / max(0.5, scale_xy * 0.5)
        ry = (gx * sin(ang) + gy * cos(ang)) / max(0.5, scale_xy * 0.5)

        sh, sw = self.pattern.shape
        u = (rx * 0.5 + 0.5) * (sw - 1)
        v = (ry * 0.5 + 0.5) * (sh - 1)
        inside = (u >= 0) & (u <= sw - 1) & (v >= 0) & (v <= sh - 1)

        ui = np.clip(u, 0, sw - 1.001)
        vi = np.clip(v, 0, sh - 1.001)
        x0, y0 = ui.astype(int), vi.astype(int)
        x1, y1 = np.minimum(sw - 1, x0 + 1), np.minimum(sh - 1, y0 + 1)
        fx, fy = ui - x0, vi - y0

        sampled = (
            self.pattern[y0, x0] * (1 - fx) * (1 - fy)
            + self.pattern[y0, x1] * fx * (1 - fy)
            + self.pattern[y1, x0] * (1 - fx) * fy
            + self.pattern[y1, x1] * fx * fy
        ) * inside * scale_z

        prot = _protected_mask(gx + center[0], gy + center[1], protected_regions)
        out = heightfield.copy()
        if blend == "max":
            out = np.where(prot > 0, np.maximum(out, sampled), out)
        elif blend == "min":
            out = np.where(prot > 0, np.minimum(out, sampled), out)
        elif blend == "mix":
            alpha = inside * prot * 0.65
            out = out * (1.0 - alpha) + sampled * alpha
        else:
            out = out + sampled * prot
        return out


class LayerStack:
    """Ordered, lockable terrain modification stack with explicit dependency validation."""

    def __init__(self, layers):
        self.layers = deepcopy(layers)

    def reorder(self, layer_id, new_index):
        idx = next((i for i, l in enumerate(self.layers) if l["id"] == layer_id), None)
        if idx is None:
            raise ValueError(f"Layer not found: {layer_id}")
        if self.layers[idx].get("locked"):
            raise ValueError(f"Layer '{layer_id}' is locked and cannot be reordered.")
        candidate = deepcopy(self.layers)
        item = candidate.pop(idx)
        candidate.insert(max(0, min(len(candidate), new_index)), item)

        # Validate topological dependency precedence
        for pos, l in enumerate(candidate):
            rank = LAYER_ORDER_PRECEDENCE.get(l.get("kind", "sculpt"), 5)
            for earlier in candidate[:pos]:
                e_rank = LAYER_ORDER_PRECEDENCE.get(earlier.get("kind", "sculpt"), 5)
                if e_rank > rank:
                    raise ValueError(
                        f"Dependency conflict: '{l['id']}' ({l.get('kind')}) cannot be evaluated after '{earlier['id']}' ({earlier.get('kind')})."
                    )
        self.layers = candidate
        return self.layers

    def set_enabled(self, layer_id, enabled):
        for l in self.layers:
            if l["id"] == layer_id:
                if l.get("locked"):
                    raise ValueError(f"Layer '{layer_id}' is locked.")
                l["enabled"] = bool(enabled)
                return l
        raise ValueError(f"Layer not found: {layer_id}")
