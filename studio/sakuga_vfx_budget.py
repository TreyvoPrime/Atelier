"""Pure-Python low-to-mid poly sakuga VFX budget, overdraw, emission, and impact-frame validator.

Zero hard bpy dependencies so headless CI and pytest can verify VFX budgets
before running Blender 4.5+ / EEVEE Next native renders.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class VfxBurstSpec:
    name: str
    triangle_count: int
    layer_count: int
    screen_coverage: float  # 0.0 .. 1.0 fraction of frame area per layer
    peak_emission: float
    is_ribbon: bool = False
    is_faceted: bool = True


@dataclass(frozen=True)
class VfxBudgetReport:
    name: str
    within_tri_budget: bool
    triangle_count: int
    max_triangles: int
    overdraw_factor: float
    within_overdraw_budget: bool
    normalized_emission: float
    ribbon_policy_ok: bool
    warnings: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return (
            self.within_tri_budget
            and self.within_overdraw_budget
            and self.ribbon_policy_ok
        )


def estimate_overdraw_factor(layer_count: int, screen_coverage: float) -> float:
    """Estimate effective per-frame fragment overdraw for stacked VFX meshes/cards."""
    if layer_count < 0:
        raise ValueError("layer_count must be non-negative")
    cov = max(0.0, min(1.0, float(screen_coverage)))
    return round(float(layer_count) * cov, 4)


def normalize_emission_peak(
    peak_emission: float,
    budget_peak: float = 12.0,
    soft_knee: float = 0.85,
) -> float:
    """Normalize emission spikes using a smooth soft-knee roll-off to prevent bloom washout."""
    if peak_emission < 0.0:
        raise ValueError("peak_emission must be non-negative")
    if budget_peak <= 0.0:
        raise ValueError("budget_peak must be positive")
    if not (0.0 < soft_knee <= 1.0):
        raise ValueError("soft_knee must be in (0.0, 1.0]")

    knee = budget_peak * soft_knee
    if peak_emission <= knee:
        return round(peak_emission, 4)

    headroom = budget_peak - knee
    if headroom <= 1e-9:
        return round(min(peak_emission, budget_peak), 4)

    excess = peak_emission - knee
    compressed = knee + headroom * math.tanh(excess / headroom)
    return round(min(compressed, budget_peak), 4)


def evaluate_vfx_burst(
    spec: VfxBurstSpec,
    *,
    max_triangles: int = 2400,
    max_overdraw: float = 3.5,
    max_emission_budget: float = 12.0,
    allow_ribbons: bool = False,
) -> VfxBudgetReport:
    """Evaluate a stylized sakuga VFX burst against triangle, overdraw, emission, and style gates."""
    if spec.triangle_count < 0:
        raise ValueError("triangle_count must be non-negative")
    if max_triangles <= 0:
        raise ValueError("max_triangles must be positive")
    if max_overdraw <= 0.0:
        raise ValueError("max_overdraw must be positive")

    overdraw = estimate_overdraw_factor(spec.layer_count, spec.screen_coverage)
    norm_emission = normalize_emission_peak(spec.peak_emission, budget_peak=max_emission_budget)
    within_tri = spec.triangle_count <= max_triangles
    within_overdraw = overdraw <= max_overdraw
    ribbon_ok = allow_ribbons or (not spec.is_ribbon)

    warnings: list[str] = []
    if not within_tri:
        warnings.append(
            f"Triangle count {spec.triangle_count} exceeds low-to-mid poly cap {max_triangles}."
        )
    if not within_overdraw:
        warnings.append(
            f"Estimated overdraw {overdraw:.2f}x exceeds EEVEE Next budget {max_overdraw:.2f}x."
        )
    if not ribbon_ok:
        warnings.append("Ribbon geometry violates Atelier non-ribbon stylized sakuga policy.")
    if not spec.is_faceted:
        warnings.append("Burst is marked non-faceted; verify silhouette crispness in EEVEE Next.")
    if norm_emission < spec.peak_emission:
        warnings.append(
            f"Peak emission {spec.peak_emission:.2f} soft-clamped to {norm_emission:.2f}."
        )

    return VfxBudgetReport(
        name=spec.name,
        within_tri_budget=within_tri,
        triangle_count=spec.triangle_count,
        max_triangles=max_triangles,
        overdraw_factor=overdraw,
        within_overdraw_budget=within_overdraw,
        normalized_emission=norm_emission,
        ribbon_policy_ok=ribbon_ok,
        warnings=tuple(warnings),
    )


def validate_impact_frame_contrast(
    luminances: Sequence[float],
    *,
    min_contrast_ratio: float = 0.72,
    low_threshold: float = 0.15,
    high_threshold: float = 0.85,
) -> dict[str, object]:
    """Check whether a binary/high-contrast sakuga impact frame hits crisp dark/bright separation."""
    if not luminances:
        raise ValueError("luminances must not be empty")
    clamped = [max(0.0, min(1.0, float(v))) for v in luminances]
    dark_count = sum(1 for v in clamped if v <= low_threshold)
    bright_count = sum(1 for v in clamped if v >= high_threshold)
    mid_count = len(clamped) - dark_count - bright_count

    p_range = max(clamped) - min(clamped)
    binary_purity = (dark_count + bright_count) / len(clamped)
    passed = (
        p_range >= min_contrast_ratio
        and dark_count > 0
        and bright_count > 0
        and binary_purity >= 0.75
    )

    return {
        "passed": passed,
        "dynamic_range": round(p_range, 4),
        "binary_purity": round(binary_purity, 4),
        "dark_fraction": round(dark_count / len(clamped), 4),
        "bright_fraction": round(bright_count / len(clamped), 4),
        "midtone_fraction": round(mid_count / len(clamped), 4),
    }
