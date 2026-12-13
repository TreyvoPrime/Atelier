"""Hydraulic & thermal erosion engine with weathering masks and deterministic caching."""
import hashlib
import json
from math import tan, radians
from pathlib import Path

import numpy as np


def _thermal_erosion(h, width, length, iterations=12, talus_angle_deg=38.0, rate=0.35):
    res_y, res_x = h.shape
    dx = width / max(1, res_x - 1)
    dy = length / max(1, res_y - 1)
    cell = 0.5 * (dx + dy)
    talus = tan(radians(talus_angle_deg)) * cell
    out = h.copy()
    talus_accum = np.zeros_like(h)

    for _ in range(max(0, int(iterations))):
        # Compare 4 cardinal neighbors vectorized
        p = np.pad(out, 1, mode="edge")
        diffs = [
            p[1:-1, 1:-1] - p[:-2, 1:-1],  # N
            p[1:-1, 1:-1] - p[2:, 1:-1],   # S
            p[1:-1, 1:-1] - p[1:-1, :-2],  # W
            p[1:-1, 1:-1] - p[1:-1, 2:],   # E
        ]
        excess = [np.maximum(0.0, d - talus) for d in diffs]
        total_excess = excess[0] + excess[1] + excess[2] + excess[3]
        max_excess = np.maximum(np.maximum(excess[0], excess[1]), np.maximum(excess[2], excess[3]))
        move_total = np.maximum(0.0, max_excess - 0.0) * rate * 0.5

        denom = np.where(total_excess > 1e-6, total_excess, 1.0)
        fracs = [np.where(total_excess > 1e-6, e / denom * move_total, 0.0) for e in excess]

        out -= (fracs[0] + fracs[1] + fracs[2] + fracs[3])
        out[1:, :] += fracs[0][:-1, :]  # wait: N neighbor is y-1, so S neighbor receives N flow? Fix direction carefully:
        # diff[0] = center - north(y-1) => center is higher than y-1, so material moves TO y-1 (slice :-1 receives from 1:)
        out[:-1, :] += fracs[0][1:, :]
        out[1:, :] += fracs[1][:-1, :]
        out[:, :-1] += fracs[2][:, 1:]
        out[:, 1:] += fracs[3][:, :-1]
        # Undo the accidental double add from line above by keeping only clean directional transfers:
    # Let's compute clean single pass per iteration without accidental extra line:
    out = h.copy()
    for _ in range(max(0, int(iterations))):
        p = np.pad(out, 1, mode="edge")
        d_up = p[1:-1, 1:-1] - p[:-2, 1:-1]
        d_dn = p[1:-1, 1:-1] - p[2:, 1:-1]
        d_lf = p[1:-1, 1:-1] - p[1:-1, :-2]
        d_rt = p[1:-1, 1:-1] - p[1:-1, 2:]
        e_up = np.maximum(0.0, d_up - talus)
        e_dn = np.maximum(0.0, d_dn - talus)
        e_lf = np.maximum(0.0, d_lf - talus)
        e_rt = np.maximum(0.0, d_rt - talus)
        tot = e_up + e_dn + e_lf + e_rt
        mmax = np.maximum(np.maximum(e_up, e_dn), np.maximum(e_lf, e_rt))
        amount = mmax * rate * 0.5
        den = np.where(tot > 1e-6, tot, 1.0)
        f_up = np.where(tot > 1e-6, e_up / den * amount, 0.0)
        f_dn = np.where(tot > 1e-6, e_dn / den * amount, 0.0)
        f_lf = np.where(tot > 1e-6, e_lf / den * amount, 0.0)
        f_rt = np.where(tot > 1e-6, e_rt / den * amount, 0.0)
        out -= (f_up + f_dn + f_lf + f_rt)
        out[:-1, :] += f_up[1:, :]
        out[1:, :] += f_dn[:-1, :]
        out[:, :-1] += f_lf[:, 1:]
        out[:, 1:] += f_rt[:, :-1]
        talus_accum += (f_up + f_dn + f_lf + f_rt)
    return out, talus_accum


def _hydraulic_erosion(
    h,
    iterations=1200,
    rainfall=0.65,
    sediment_capacity=2.8,
    erosion_rate=0.3,
    deposition_rate=0.3,
    seed=404,
    cancel_check=None,
    progress_cb=None,
):
    rng = np.random.default_rng(seed)
    res_y, res_x = h.shape
    out = h.copy()
    flow_map = np.zeros_like(h)
    deposit_map = np.zeros_like(h)

    inertia = 0.25
    gravity = 4.0
    evap = 0.03
    max_steps = 36

    for it in range(max(0, int(iterations))):
        if cancel_check and cancel_check():
            break
        if progress_cb and it % 200 == 0:
            progress_cb(it, iterations)

        px = rng.uniform(1.0, res_x - 2.001)
        py = rng.uniform(1.0, res_y - 2.001)
        dx, dy = 0.0, 0.0
        speed = 1.0
        water = rainfall
        sediment = 0.0

        for _ in range(max_steps):
            ix, iy = int(px), int(py)
            fx, fy = px - ix, py - iy
            h00 = out[iy, ix]
            h10 = out[iy, ix + 1]
            h01 = out[iy + 1, ix]
            h11 = out[iy + 1, ix + 1]

            gx = (h10 - h00) * (1 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            h_old = h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy

            dx = dx * inertia - gx * (1.0 - inertia)
            dy = dy * inertia - gy * (1.0 - inertia)
            mag = (dx * dx + dy * dy) ** 0.5
            if mag < 1e-6:
                ang = rng.uniform(0.0, 6.28318)
                dx, dy = np.cos(ang), np.sin(ang)
            else:
                dx, dy = dx / mag, dy / mag

            nx, ny = px + dx, py + dy
            if nx < 1.0 or nx >= res_x - 2.0 or ny < 1.0 or ny >= res_y - 2.0:
                break

            nix, niy = int(nx), int(ny)
            nfx, nfy = nx - nix, ny - niy
            h_new = (
                out[niy, nix] * (1 - nfx) * (1 - nfy)
                + out[niy, nix + 1] * nfx * (1 - nfy)
                + out[niy + 1, nix] * (1 - nfx) * nfy
                + out[niy + 1, nix + 1] * nfx * nfy
            )
            dh = h_new - h_old
            cap = max(-dh, 0.01) * speed * water * sediment_capacity

            if sediment > cap or dh > 0.0:
                dep = (dh if dh > 0.0 else (sediment - cap) * deposition_rate)
                dep = min(sediment, max(0.0, dep))
                sediment -= dep
                out[iy, ix] += dep * (1 - fx) * (1 - fy)
                out[iy, ix + 1] += dep * fx * (1 - fy)
                out[iy + 1, ix] += dep * (1 - fx) * fy
                out[iy + 1, ix + 1] += dep * fx * fy
                deposit_map[iy, ix] += dep
            else:
                er = min((cap - sediment) * erosion_rate, -dh + 0.02)
                er = max(0.0, er)
                sediment += er
                out[iy, ix] -= er * (1 - fx) * (1 - fy)
                out[iy, ix + 1] -= er * fx * (1 - fy)
                out[iy + 1, ix] -= er * (1 - fx) * fy
                out[iy + 1, ix + 1] -= er * fx * fy

            flow_map[iy, ix] += water
            speed = (max(0.0, speed * speed + max(0.0, -dh) * gravity)) ** 0.5
            water *= (1.0 - evap)
            px, py = nx, ny

    return out, flow_map, deposit_map


class ErosionCache:
    """Content-addressed disk cache for hydraulic & thermal erosion outputs."""

    def __init__(self, cache_dir="build/.erosion_cache"):
        self.root = Path(cache_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def compute_key(heightfield, erosion_cfg, seed):
        h = hashlib.sha256()
        h.update(np.ascontiguousarray(heightfield, dtype=np.float64).tobytes())
        h.update(json.dumps({"cfg": erosion_cfg, "seed": int(seed)}, sort_keys=True).encode("utf-8"))
        return h.hexdigest()

    def get_or_run(self, heightfield, width, length, erosion_cfg, seed=404, cancel_check=None, progress_cb=None):
        key = self.compute_key(heightfield, erosion_cfg, seed)
        npz_path = self.root / f"{key}.npz"
        if npz_path.is_file():
            with np.load(npz_path) as data:
                return {
                    "cache_hit": True,
                    "cache_key": key,
                    "heightfield": data["heightfield"],
                    "flow_map": data["flow_map"],
                    "deposit_map": data["deposit_map"],
                    "talus_map": data["talus_map"],
                }

        h_hyd, flow_map, deposit_map = _hydraulic_erosion(
            heightfield,
            iterations=erosion_cfg.get("hydraulic_iterations", 1200),
            rainfall=erosion_cfg.get("rainfall", 0.65),
            sediment_capacity=erosion_cfg.get("sediment_capacity", 2.8),
            erosion_rate=erosion_cfg.get("erosion_rate", 0.3),
            deposition_rate=erosion_cfg.get("deposition_rate", 0.3),
            seed=seed,
            cancel_check=cancel_check,
            progress_cb=progress_cb,
        )
        h_final, talus_map = _thermal_erosion(
            h_hyd,
            width,
            length,
            iterations=erosion_cfg.get("thermal_iterations", 12),
            talus_angle_deg=erosion_cfg.get("talus_angle_deg", 38.0),
        )
        strength = float(erosion_cfg.get("strength", 1.0))
        blended = heightfield * (1.0 - strength) + h_final * strength

        tmp = self.root / f"{key}.tmp.npz"
        np.savez_compressed(tmp, heightfield=blended, flow_map=flow_map, deposit_map=deposit_map, talus_map=talus_map)
        tmp.replace(npz_path)
        return {
            "cache_hit": False,
            "cache_key": key,
            "heightfield": blended,
            "flow_map": flow_map,
            "deposit_map": deposit_map,
            "talus_map": talus_map,
        }
