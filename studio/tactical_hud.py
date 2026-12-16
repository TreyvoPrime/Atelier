"""Wave 3: Pure-Python + NumPy Procedural Diegetic Tactical HUD Overlay (Zero PIL).

Generates anti-aliased circular formation diagrams, hero-unit highlights, and
off-face callout leader lines anchored safely within 9:16 or 16:9 safe zones,
with a non-destructive Blender Compositor hook.
"""
import json
import math
import numpy as np


def compute_off_face_hud_anchor(
    face_uv,
    aspect_ratio=9.0 / 16.0,
    ring_radius_norm=0.14,
    face_clearance=0.06,
    top_margin=None,
    bottom_margin=None,
    side_margin=None,
):
    """Compute a safe off-face normalized (u, v) anchor for the tactical HUD ring.

    u=0 left, u=1 right; v=0 top, v=1 bottom.
    """
    fu = float(np.clip(face_uv[0], 0.0, 1.0))
    fv = float(np.clip(face_uv[1], 0.0, 1.0))
    is_vertical = float(aspect_ratio) < 1.0

    t_margin = float(top_margin if top_margin is not None else (0.14 if is_vertical else 0.06))
    b_margin = float(bottom_margin if bottom_margin is not None else (0.22 if is_vertical else 0.10))
    s_margin = float(side_margin if side_margin is not None else (0.08 if is_vertical else 0.06))

    r = float(np.clip(ring_radius_norm, 0.05, 0.25))
    min_u = s_margin + r
    max_u = 1.0 - s_margin - r
    min_v = t_margin + r
    max_v = 1.0 - b_margin - r

    if min_u > max_u:
        min_u = max_u = 0.5
    if min_v > max_v:
        min_v = max_v = 0.5

    side = "right" if fu <= 0.5 else "left"
    u_hud = max_u if side == "right" else min_u

    v_hud = float(np.clip(fv, min_v, max_v))
    min_dist = r + float(face_clearance)
    dist = math.hypot(u_hud - fu, v_hud - fv)
    if dist < min_dist:
        cand_top = min_v
        cand_bot = max_v
        d_top = math.hypot(u_hud - fu, cand_top - fv)
        d_bot = math.hypot(u_hud - fu, cand_bot - fv)
        v_hud = cand_top if d_top >= d_bot else cand_bot
        dist = math.hypot(u_hud - fu, v_hud - fv)

    dx = fu - u_hud
    dy = fv - v_hud
    d_raw = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / d_raw, dy / d_raw
    callout_start = (round(u_hud + ux * r, 4), round(v_hud + uy * r, 4))
    callout_end_dist = max(r, d_raw - float(face_clearance))
    callout_end = (round(u_hud + ux * callout_end_dist, 4), round(v_hud + uy * callout_end_dist, 4))

    return {
        "center_uv": (round(u_hud, 4), round(v_hud, 4)),
        "face_uv": (round(fu, 4), round(fv, 4)),
        "radius_norm": round(r, 4),
        "side": side,
        "face_distance": round(dist, 4),
        "face_clearance_ok": dist >= (r + float(face_clearance) * 0.85),
        "callout_start_uv": callout_start,
        "callout_end_uv": callout_end,
        "safe_bounds": {
            "min_u": round(min_u - r, 4),
            "max_u": round(max_u + r, 4),
            "min_v": round(min_v - r, 4),
            "max_v": round(max_v + r, 4),
        },
    }


def _draw_aa_mask(dist_px, half_width_px):
    """Smooth anti-aliased coverage mask from signed distance in pixels."""
    return np.clip(1.0 - (dist_px - half_width_px), 0.0, 1.0).astype(np.float32)


def _blend_layer(canvas, mask, color_rgba):
    """Alpha-composite a solid color_rgba layer with pixel mask onto float32 RGBA canvas."""
    a = np.clip(mask * float(color_rgba[3]), 0.0, 1.0)
    inv = 1.0 - a
    for c in range(3):
        canvas[..., c] = canvas[..., c] * inv + float(color_rgba[c]) * a
    canvas[..., 3] = np.clip(canvas[..., 3] + a * (1.0 - canvas[..., 3]), 0.0, 1.0)


def generate_tactical_hud_rgba(
    width=1080,
    height=1920,
    *,
    face_uv=(0.35, 0.42),
    ring_radius_norm=0.14,
    face_clearance=0.06,
    squad_count=12,
    hero_index=0,
    primary_color=(0.86, 0.93, 1.0, 0.92),
    hero_color=(0.94, 0.14, 0.28, 0.98),
    backing_color=(0.04, 0.07, 0.11, 0.28),
    line_thickness_px=2.0,
):
    """Rasterize a pure-NumPy anti-aliased RGBA tactical formation HUD overlay."""
    w = max(32, int(width))
    h = max(32, int(height))
    aspect = w / float(h)
    anchor = compute_off_face_hud_anchor(
        face_uv,
        aspect_ratio=aspect,
        ring_radius_norm=ring_radius_norm,
        face_clearance=face_clearance,
    )

    cx = anchor["center_uv"][0] * w
    cy = anchor["center_uv"][1] * h
    min_dim = float(min(w, h))
    r_px = anchor["radius_norm"] * min_dim
    half_lw = max(0.75, float(line_thickness_px) * 0.5)

    canvas = np.zeros((h, w, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    dx = xx.astype(np.float32) - np.float32(cx)
    dy = yy.astype(np.float32) - np.float32(cy)
    dist = np.hypot(dx, dy)
    theta = np.arctan2(dy, dx)

    disk_mask = _draw_aa_mask(dist - r_px, 0.5)
    _blend_layer(canvas, disk_mask, backing_color)

    outer_ring = _draw_aa_mask(np.abs(dist - r_px), half_lw)
    dash_pattern = (np.sin(theta * 12.0) > -0.35).astype(np.float32)
    _blend_layer(canvas, outer_ring * dash_pattern, primary_color)

    inner_r = r_px * 0.62
    inner_ring = _draw_aa_mask(np.abs(dist - inner_r), half_lw * 0.85)
    _blend_layer(canvas, inner_ring, primary_color)

    cross_h = _draw_aa_mask(np.abs(dy), half_lw * 0.7) * ((np.abs(dx) >= inner_r * 0.55) & (np.abs(dx) <= r_px * 1.08))
    cross_v = _draw_aa_mask(np.abs(dx), half_lw * 0.7) * ((np.abs(dy) >= inner_r * 0.55) & (np.abs(dy) <= r_px * 1.08))
    _blend_layer(canvas, np.maximum(cross_h, cross_v), primary_color)

    n_units = max(1, int(squad_count))
    marker_r = max(3.0, r_px * 0.085)
    for idx in range(n_units):
        ring_f = 0.81 if (idx % 2 == 0) else 0.40
        ang = (2.0 * math.pi * idx) / n_units - math.pi * 0.5
        ux = cx + math.cos(ang) * (r_px * ring_f)
        uy = cy + math.sin(ang) * (r_px * ring_f)
        is_hero = (idx == (hero_index % n_units))
        mr = marker_r * (1.45 if is_hero else 1.0)
        col = hero_color if is_hero else primary_color
        if is_hero:
            ud = np.abs(xx - ux) + np.abs(yy - uy)
            m = _draw_aa_mask(ud - mr * 1.25, 0.5)
        else:
            ud = np.hypot(xx - ux, yy - uy)
            m = _draw_aa_mask(ud - mr, 0.5)
        _blend_layer(canvas, m, col)

    p0 = np.array([anchor["callout_start_uv"][0] * w, anchor["callout_start_uv"][1] * h], dtype=np.float32)
    p1 = np.array([anchor["callout_end_uv"][0] * w, anchor["callout_end_uv"][1] * h], dtype=np.float32)
    seg = p1 - p0
    seg_len2 = float(np.dot(seg, seg))
    if seg_len2 > 1.0:
        t_proj = np.clip(((xx - p0[0]) * seg[0] + (yy - p0[1]) * seg[1]) / seg_len2, 0.0, 1.0)
        proj_x = p0[0] + t_proj * seg[0]
        proj_y = p0[1] + t_proj * seg[1]
        line_d = np.hypot(xx - proj_x, yy - proj_y)
        line_mask = _draw_aa_mask(line_d, half_lw * 0.9)
        _blend_layer(canvas, line_mask, hero_color)

    return {
        "rgba": np.clip(canvas, 0.0, 1.0).astype(np.float32),
        "anchor": anchor,
        "width": w,
        "height": h,
        "squad_count": n_units,
        "hero_index": hero_index % n_units,
    }


def attach_tactical_hud_to_compositor(
    scene,
    hud_rgba,
    *,
    blend_alpha=0.88,
    name="Atelier_Tactical_HUD",
):
    """Attach a NumPy RGBA tactical HUD buffer to Blender's Compositor node tree."""
    import bpy

    arr = np.asarray(hud_rgba, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise ValueError(f"Expected (H, W, 4) RGBA array, got shape {arr.shape}")
    h, w, _ = arr.shape

    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    link = tree.links.new

    img = None
    if hasattr(bpy.data, "images"):
        existing = None
        if hasattr(bpy.data.images, "get"):
            existing = bpy.data.images.get(name)
        if existing is not None and getattr(existing, "size", None) == (w, h):
            img = existing
        else:
            img = bpy.data.images.new(name, width=w, height=h, alpha=True)
        img.pixels = np.flipud(arr).ravel().tolist()

    comp = next((n for n in nodes if getattr(n, "type", "") == "COMPOSITE" or "Composite" in getattr(n, "name", "")), None)
    if comp is None:
        comp = nodes.new("CompositorNodeComposite")
        comp.location = (800, 0)

    upstream_socket = None
    if hasattr(tree, "links"):
        for lk in list(tree.links):
            if getattr(lk, "to_node", None) is comp:
                upstream_socket = lk.from_socket
                if hasattr(tree.links, "remove"):
                    tree.links.remove(lk)
                break
    if upstream_socket is None:
        rl = next((n for n in nodes if "RLayers" in getattr(n, "name", "")), None)
        if rl is None:
            rl = nodes.new("CompositorNodeRLayers")
            rl.location = (-600, 0)
        upstream_socket = rl.outputs["Image"]

    hud_node = nodes.new("CompositorNodeImage")
    hud_node.location = (540, -260)
    hud_node.image = img

    alpha_mul = nodes.new("CompositorNodeMath")
    alpha_mul.operation = "MULTIPLY"
    alpha_mul.use_clamp = True
    alpha_mul.location = (620, -220)
    alpha_mul.inputs[1].default_value = float(np.clip(blend_alpha, 0.0, 1.0))
    link(hud_node.outputs["Alpha"], alpha_mul.inputs[0])

    mix = nodes.new("CompositorNodeMixRGB")
    mix.blend_type = "MIX"
    mix.location = (700, 0)
    link(alpha_mul.outputs["Value"], mix.inputs["Fac"])
    link(upstream_socket, mix.inputs[1])
    link(hud_node.outputs["Image"], mix.inputs[2])
    link(mix.outputs["Image"], comp.inputs["Image"])

    meta = {
        "name": name,
        "width": w,
        "height": h,
        "blend_alpha": round(float(blend_alpha), 4),
    }
    scene["atelier_tactical_hud"] = json.dumps(meta)
    return meta
