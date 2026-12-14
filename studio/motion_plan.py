"""Deterministic, contact-aware motion planning in metres and frames.
Pure Python: no Blender or external services. Plan targets are not posed meshes.
"""
from math import atan2, cos, floor, hypot, isfinite, pi, sin
from studio.motion_timing import travel_progress, swing_progress, swing_lift

GAITS = {
    "walk": (0.64, {"L": 0.0, "R": 0.5}),
    "run": (0.40, {"L": 0.0, "R": 0.5}),
    "wolf_walk": (0.72, {"FL": 0.0, "HR": 0.75, "FR": 0.5, "HL": 0.25}),
    "wolf_trot": (0.45, {"FL": 0.0, "HR": 0.0, "FR": 0.5, "HL": 0.5}),
    "horse_walk": (0.72, {"HL": 0.0, "FL": 0.25, "HR": 0.5, "FR": 0.75}),
    "horse_trot": (0.45, {"FL": 0.0, "HR": 0.0, "FR": 0.5, "HL": 0.5}),
}


def _finite(values):
    if not all(isfinite(float(v)) for v in values):
        raise ValueError("Nonfinite motion input")


def _clamp(x):
    return max(0.0, min(1.0, x))


class Curve:
    """Sample a rounded, arc-length parameterized 2D Catmull-Rom path."""
    def __init__(self, points):
        points = [tuple(map(float, p)) for p in points]
        if len(points) < 2 or any(len(p) != 2 for p in points):
            raise ValueError("Path needs at least two XY points")
        for p in points:
            _finite(p)
        if any(hypot(b[0]-a[0], b[1]-a[1]) < 1e-5 for a,b in zip(points, points[1:])):
            raise ValueError("Duplicate path waypoint")
        self.points = [points[0]]
        for i in range(len(points)-1):
            a,b,c,d = points[max(0,i-1)], points[i], points[i+1], points[min(i+2,len(points)-1)]
            for k in range(1,33):
                t = k/32
                self.points.append(tuple(0.5*((2*b[j])+(-a[j]+c[j])*t+
                    (2*a[j]-5*b[j]+4*c[j]-d[j])*t*t+
                    (-a[j]+3*b[j]-3*c[j]+d[j])*t*t*t) for j in range(2)))
        self.distances = [0.0]
        for a,b in zip(self.points,self.points[1:]):
            self.distances.append(self.distances[-1]+hypot(b[0]-a[0],b[1]-a[1]))
        self.length = self.distances[-1]

    def sample(self, progress):
        from bisect import bisect_right
        target = _clamp(progress)*self.length
        i = min(len(self.points)-2, max(0,bisect_right(self.distances,target)-1))
        a,b = self.points[i:i+2]
        w = (target-self.distances[i])/max(1e-12,self.distances[i+1]-self.distances[i])
        x,y = (a[j]+(b[j]-a[j])*w for j in range(2))
        # A heading relative to Blender's conventional -Y forward.
        return x,y,atan2(b[0]-a[0], -(b[1]-a[1]))


def plan(path, offsets, *, gait="walk", start=1, stop=121, stride_m=0.60,
         clearance_m=0.065, ramp=0.15, bob_m=0.018, ground=None):
    """Return root and fixed stance / smooth swing world targets.

    Offsets: per-limb (x right, y back, z ankle above local ground), relative
    to the initial heading. Ground is a callable returning support elevation.
    Running/trotting include flight phases; this is a kinematic prototype,
    not a dynamics or balance simulation.
    """
    if gait not in GAITS:
        raise ValueError("Unknown gait")
    duty, phases = GAITS[gait]
    if set(offsets) != set(phases):
        raise ValueError("Provide explicit offsets for every gait limb")
    if type(start) is not int or type(stop) is not int or stop-start < 12:
        raise ValueError("Allow at least 12 frame intervals")
    _finite((stride_m, clearance_m, ramp, bob_m))
    if stride_m <= 0 or not 0 <= clearance_m <= 0.3 or not 0 <= bob_m <= 0.12:
        raise ValueError("Invalid gait dimensions")
    for v in offsets.values():
        if len(v) != 3 or v[2] < 0:
            raise ValueError("Expected three-dimensional nonnegative-height ankle offsets")
        _finite(v)
    curve = Curve(path)
    cycles = max(1, round(curve.length/stride_m))
    if (stop-start)*(1-ramp)/cycles*(1-duty) < 3:
        raise ValueError("Insufficient frames per swing; increase duration or stride")
    ground = ground or (lambda x,y: 0.0)

    def height(x,y):
        z = ground(x,y)
        if z is None or not isfinite(z):
            raise ValueError("Missing or nonfinite ground support")
        return z

    def anchor(side, p):
        x,y,yaw = curve.sample(p)
        ox,oy,oz = offsets[side]
        x,y = x+cos(yaw)*ox-sin(yaw)*oy, y+sin(yaw)*ox+cos(yaw)*oy
        return (x,y,height(x,y)+oz)

    # Each limb independently holds its last world contact until its next swing.
    schedules = {}
    for side,offset in phases.items():
        windows = []
        for k in range(-1,cycles+1):
            a,b = max(0.0,k+duty-offset),min(float(cycles),k+1-offset)
            if b-a > 1e-8:
                windows.append((a,b))
        tracks = []
        previous = anchor(side,0)
        for i,(a,b) in enumerate(windows):
            p = 1.0 if i == len(windows)-1 else _clamp((b+duty/2)/cycles)
            target = anchor(side,p)
            tracks.append((a,b,previous,target))
            previous = target
        schedules[side] = tracks

    rows = []
    for f in range(start,stop+1):
        t = (f-start)/(stop-start)
        p = travel_progress(t,ramp)
        phase = p*cycles
        x,y,yaw = curve.sample(p)
        feet = {}
        for side,tracks in schedules.items():
            pos, contact = anchor(side,0), True
            for a,b,old,new in tracks:
                if phase <= a:
                    break
                if phase >= b:
                    pos = new
                    continue
                u = (phase-a)/(b-a)
                w = swing_progress(u)
                pos = tuple(q+(r-q)*w for q,r in zip(old,new))
                pos = (pos[0],pos[1],pos[2]+swing_lift(u,clearance_m))
                contact = False
                break
            feet[side] = {"position": pos, "contact": contact}
        # Small, smooth vertical component; no claim of dynamic balance.
        envelope = sin(pi*t)**2
        bob = bob_m*envelope*(0.5-0.5*cos(4*pi*phase))
        if gait in ("run","wolf_trot","horse_trot") and not any(q["contact"] for q in feet.values()):
            bob += bob_m*envelope
        rows.append({"frame":f,"root":(x,y,height(x,y)+bob),"yaw":yaw,"feet":feet})
    return {"gait":gait,"length_m":curve.length,"cycles":cycles,"frames":rows}


def measure(result):
    """Planner-space diagnostics. Actual rig tracking must be measured separately."""
    rows = result["frames"]
    drift, aerial, stance_count = 0.0,0,0
    for row in rows:
        aerial += not any(v["contact"] for v in row["feet"].values())
    for a,b in zip(rows,rows[1:]):
        for side,u in a["feet"].items():
            v = b["feet"][side]
            if u["contact"] and v["contact"]:
                stance_count += 1
                drift=max(drift,hypot(v["position"][0]-u["position"][0],
                                      v["position"][1]-u["position"][1]))
    return {"stance_drift_m":drift,"stance_pairs":stance_count,
            "flight_fraction":aerial/len(rows),"length_m":result["length_m"],
            "cycles":result["cycles"]}
