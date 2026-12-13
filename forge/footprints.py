"""Procedural 2D building footprints, multi-wing massing, and geometric plausibility checks."""
from math import cos, pi, sin


FOOTPRINT_TYPES = (
    "rectangular",
    "square",
    "l_shaped",
    "u_shaped",
    "t_shaped",
    "courtyard",
    "circular",
    "polygonal",
    "asymmetrical",
    "custom_polygon",
)


def _signed_area(pts):
    area = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def _ensure_ccw(pts):
    return list(pts) if _signed_area(pts) >= 0 else list(reversed(pts))


def _segments_intersect(a, b, c, d):
    def ccw(p1, p2, p3):
        return (p3[1] - p1[1]) * (p2[0] - p1[0]) > (p2[1] - p1[1]) * (p3[0] - p1[0])
    return ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d)


def check_footprint_plausibility(points, inner_hole=None):
    """Run geometric plausibility checks (explicitly not certified structural engineering)."""
    issues = []
    n = len(points)
    if n < 3:
        issues.append("Footprint requires at least 3 vertices.")
        return {"plausible": False, "kind": "geometric_plausibility", "issues": issues}

    area = abs(_signed_area(points))
    if area < 1.0:
        issues.append(f"Degenerate footprint area ({area:.3f} m^2).")

    for i in range(n):
        p1, p2 = points[i], points[(i + 1) % n]
        seg_len = ((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2) ** 0.5
        if seg_len < 0.35:
            issues.append(f"Wall segment {i} is too short ({seg_len:.2f}m < 0.35m).")
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            q1, q2 = points[j], points[(j + 1) % n]
            if _segments_intersect(p1, p2, q1, q2):
                issues.append(f"Self-intersecting walls between edges {i} and {j}.")

    if inner_hole is not None:
        hole_area = abs(_signed_area(inner_hole))
        if hole_area >= area * 0.85:
            issues.append("Courtyard inner opening is too wide relative to outer perimeter.")

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    span = min(max(xs) - min(xs), max(ys) - min(ys))
    warnings = []
    if span > 18.0:
        warnings.append(f"Unsupported single-volume span ~{span:.1f}m may require interior columns.")

    return {
        "plausible": len(issues) == 0,
        "kind": "geometric_plausibility",
        "area_m2": round(area, 2),
        "issues": issues,
        "warnings": warnings,
    }


def generate_footprint(spec):
    """Build 2D polygon footprint(s) and wing rectangles from a BuildingSpec."""
    dims = spec.data["dimensions"]
    arch = spec.data["architecture"]
    kind = arch["footprint"]
    w = float(dims["width"])
    l = float(dims["length"])
    hw, hl = w * 0.5, l * 0.5
    ww = min(w * 0.65, float(arch.get("wing_width", w * 0.48)))
    wl = min(l * 0.65, float(arch.get("wing_length", l * 0.48)))

    inner_hole = None
    wings = []

    if kind == "rectangular":
        pts = [(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)]
    elif kind == "square":
        s = max(w, l) * 0.5
        pts = [(-s, -s), (s, -s), (s, s), (-s, s)]
    elif kind == "l_shaped":
        # Main bottom bar + left upper wing
        pts = [
            (-hw, -hl),
            (hw, -hl),
            (hw, -hl + wl),
            (-hw + ww, -hl + wl),
            (-hw + ww, hl),
            (-hw, hl),
        ]
        wings = [
            {"center": (0.0, -hl + wl * 0.5), "width": w, "length": wl, "role": "main"},
            {"center": (-hw + ww * 0.5, wl * 0.5), "width": ww, "length": l - wl, "role": "wing"},
        ]
    elif kind == "u_shaped":
        arm_w = max(1.8, ww * 0.55)
        bar_l = max(2.0, wl * 0.65)
        pts = [
            (-hw, -hl),
            (hw, -hl),
            (hw, hl),
            (hw - arm_w, hl),
            (hw - arm_w, -hl + bar_l),
            (-hw + arm_w, -hl + bar_l),
            (-hw + arm_w, hl),
            (-hw, hl),
        ]
        wings = [
            {"center": (0.0, -hl + bar_l * 0.5), "width": w, "length": bar_l, "role": "main"},
            {"center": (-hw + arm_w * 0.5, bar_l * 0.5), "width": arm_w, "length": l - bar_l, "role": "wing_left"},
            {"center": (hw - arm_w * 0.5, bar_l * 0.5), "width": arm_w, "length": l - bar_l, "role": "wing_right"},
        ]
    elif kind == "t_shaped":
        stem_hw = max(1.2, ww * 0.5)
        pts = [
            (-stem_hw, -hl),
            (stem_hw, -hl),
            (stem_hw, hl - wl),
            (hw, hl - wl),
            (hw, hl),
            (-hw, hl),
            (-hw, hl - wl),
            (-stem_hw, hl - wl),
        ]
        wings = [
            {"center": (0.0, hl - wl * 0.5), "width": w, "length": wl, "role": "main"},
            {"center": (0.0, -wl * 0.5), "width": stem_hw * 2.0, "length": l - wl, "role": "stem"},
        ]
    elif kind == "courtyard":
        pts = [(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)]
        ihw, ihl = hw * 0.42, hl * 0.42
        inner_hole = [(-ihw, -ihl), (-ihw, ihl), (ihw, ihl), (ihw, -ihl)]
    elif kind == "circular":
        segs = 20
        pts = [(hw * cos(2 * pi * i / segs), hl * sin(2 * pi * i / segs)) for i in range(segs)]
    elif kind == "polygonal":
        segs = 8
        pts = [(hw * cos(2 * pi * i / segs + pi / segs), hl * sin(2 * pi * i / segs + pi / segs)) for i in range(segs)]
    elif kind == "asymmetrical":
        pts = [
            (-hw, -hl * 0.9),
            (hw * 0.85, -hl),
            (hw, hl * 0.55),
            (hw * 0.15, hl),
            (-hw * 0.9, hl * 0.7),
        ]
    elif kind == "custom_polygon":
        raw = arch.get("custom_polygon") or []
        if len(raw) < 3:
            raise ValueError("custom_polygon footprint requires at least 3 [x, y] points")
        pts = [(float(p[0]), float(p[1])) for p in raw]
    else:
        raise ValueError(f"Unsupported footprint type: {kind}")

    pts = _ensure_ccw([(round(x, 4), round(y, 4)) for x, y in pts])
    if inner_hole is not None:
        inner_hole = [(round(x, 4), round(y, 4)) for x, y in inner_hole]

    plausibility = check_footprint_plausibility(pts, inner_hole)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {
        "kind": kind,
        "points": pts,
        "inner_hole": inner_hole,
        "wings": wings,
        "bounds": {
            "min_x": min(xs),
            "max_x": max(xs),
            "min_y": min(ys),
            "max_y": max(ys),
            "width": round(max(xs) - min(xs), 3),
            "length": round(max(ys) - min(ys), 3),
        },
        "plausibility": plausibility,
    }
