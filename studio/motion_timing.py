"""Pure, deterministic timing for contact-aware animation. No Blender dependency."""
from math import isfinite, pi, sin


def _unit(value):
    if not isfinite(value):
        raise ValueError('Non-finite timing value')
    return max(0.0, min(1.0, value))


def travel_progress(t, ramp=0.15):
    """Integrated smoothstep velocity: ease in/out, constant speed in between."""
    t = _unit(t)
    if not isfinite(ramp) or not 0 <= ramp <= 0.49:
        raise ValueError('ramp must be between 0 and 0.49')
    if ramp == 0:
        return t
    if t > 1 - ramp:
        return 1 - travel_progress(1 - t, ramp)
    if t < ramp:
        u = t / ramp
        return ramp * (u**3 - 0.5 * u**4) / (1 - ramp)
    return (t - ramp / 2) / (1 - ramp)


def swing_progress(t):
    """Quintic interpolation with zero endpoint velocity and acceleration."""
    t = _unit(t)
    return t**3 * (10 + t * (-15 + 6 * t))


def swing_lift(t, clearance):
    if not isfinite(clearance) or not 0 <= clearance <= 0.3:
        raise ValueError('Invalid swing clearance')
    return clearance * sin(pi * _unit(t))**4


def step_schedule(start, stop, steps, ramp=0.15):
    """One phase per frame, rejecting under-sampled contact transitions."""
    if any(type(v) is not int for v in (start, stop, steps)) or stop <= start or steps < 2:
        raise ValueError('Expected integer frames and at least two steps')
    phases = [steps * travel_progress((f - start) / (stop - start), ramp)
              for f in range(start, stop + 1)]
    if max(b - a for a, b in zip(phases, phases[1:])) > 1/3 + 1e-9:
        raise ValueError('Allow more frames or longer steps for smooth contacts')
    return phases


def root_progress(phase, steps):
    """Round the legacy half-step endpoint clamps without changing mid-stride travel."""
    if type(steps) is not int or steps < 2:
        raise ValueError('Expected at least two steps')
    return travel_progress(phase / steps, min(0.49, 1 / steps))
