"""Persistent Production Hierarchy (Studio -> Series -> Season -> Episode -> Part -> Scene -> Shot -> Frame)."""
from dataclasses import asdict, dataclass, field
import hashlib
import json
from math import radians
from pathlib import Path
from time import time

from engine.spec import ROOT


APPROVAL_STATES = ("draft", "in_review", "approved_canon", "locked")

DELIVERY_FORMATS = {
    "vertical_social": {"width": 1080, "height": 1920, "aspect": 9 / 16, "safe_margin": 0.14},
    "widescreen_episode": {"width": 1920, "height": 1080, "aspect": 16 / 9, "safe_margin": 0.06},
    "preview_vertical": {"width": 540, "height": 960, "aspect": 9 / 16, "safe_margin": 0.14},
    "preview_widescreen": {"width": 960, "height": 540, "aspect": 16 / 9, "safe_margin": 0.06},
}


@dataclass
class FrameSpec:
    frame_index: int
    timestamp_sec: float


@dataclass
class ShotSpec:
    shot_id: str
    purpose: str
    duration_sec: float = 3.0
    shot_type: str = "medium"
    camera_movement: str = "static"
    subject_id: str | None = None
    listener_id: str | None = None
    dialogue_line_id: str | None = None
    location_id: str = ""
    lighting_mode: str = "exterior_daylight"
    camera_eye: list = field(default_factory=lambda: [0.0, -3.5, 1.5])
    camera_aim: list = field(default_factory=lambda: [0.0, 0.0, 1.4])
    lens_mm: float = 50.0
    status: str = "draft"


@dataclass
class SceneSpec:
    scene_id: str
    location_id: str
    time_of_day: str = "day"
    weather: str = "clear"
    pacing_type: str = "dialogue"
    shots: list = field(default_factory=list)
    status: str = "draft"


@dataclass
class PartSpec:
    """Distribution slice (episode part) inheriting full series/episode canon; 16:9 widescreen primary, vertical optional."""
    part_id: str
    part_number: int
    scenes: list = field(default_factory=list)
    hook_note: str = ""
    ending_note: str = ""
    delivery_format: str = "widescreen_episode"

    def duration_sec(self):
        return round(sum(sh.duration_sec for sc in self.scenes for sh in sc.shots), 3)


@dataclass
class EpisodeSpec:
    episode_id: str
    episode_number: int
    title: str
    parts: list = field(default_factory=list)
    fps: int = 24
    visual_dna_id: str = "cinematic_anime"
    status: str = "draft"

    def total_duration_sec(self):
        return round(sum(p.duration_sec() for p in self.parts), 3)

    def all_scenes_uninterrupted(self):
        return [sc for p in self.parts for sc in p.scenes]


@dataclass
class SeasonSpec:
    season_id: str
    season_number: int
    episodes: list = field(default_factory=list)


@dataclass
class SeriesSpec:
    series_id: str
    title: str
    visual_dna_style: str = "cinematic_anime"
    seasons: list = field(default_factory=list)
    canonical_characters: dict = field(default_factory=dict)
    canonical_locations: dict = field(default_factory=dict)
    voice_assignments: dict = field(default_factory=dict)
    pronunciation_dict: dict = field(default_factory=dict)


class ProductionHierarchy:
    """Manages Studio -> Series -> Season -> Episode -> Part -> Scene -> Shot -> Frame persistence (§1)."""

    def __init__(self, studio_name="Atelier StoryForge", root_dir=None):
        self.studio_name = studio_name
        self.root = Path(root_dir or (ROOT / "build" / "storyforge-projects")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.series_registry = {}

    def register_series(self, series: SeriesSpec):
        self.series_registry[series.series_id] = series
        return series

    def build_part_and_episode_plans(self, series_id, episode_id):
        """Export shared inherited configuration for both individual vertical Parts and uninterrupted full Episode."""
        series = self.series_registry[series_id]
        ep = next(
            (e for s in series.seasons for e in s.episodes if e.episode_id == episode_id),
            None,
        )
        if ep is None:
            raise KeyError(f"Episode '{episode_id}' not found in series '{series_id}'")

        shared_ctx = {
            "studio": self.studio_name,
            "series_id": series.series_id,
            "visual_dna_style": series.visual_dna_style,
            "voice_assignments": dict(series.voice_assignments),
            "canonical_characters": list(series.canonical_characters.keys()),
            "canonical_locations": list(series.canonical_locations.keys()),
            "pronunciation_dict": dict(series.pronunciation_dict),
            "fps": ep.fps,
        }

        part_plans = []
        for p in ep.parts:
            fmt = DELIVERY_FORMATS.get(p.delivery_format, DELIVERY_FORMATS["vertical_social"])
            shots_out = []
            for sc in p.scenes:
                for sh in sc.shots:
                    refr = reframe_camera_for_aspect(sh.camera_eye, sh.camera_aim, sh.lens_mm, fmt["aspect"])
                    shots_out.append({**asdict(sh), "reframed": refr, "scene_id": sc.scene_id})
            part_plans.append({
                **shared_ctx,
                "mode": "serialized_part",
                "part_id": p.part_id,
                "part_number": p.part_number,
                "format": fmt,
                "duration_sec": p.duration_sec(),
                "shots": shots_out,
            })

        full_fmt = DELIVERY_FORMATS["widescreen_episode"]
        full_shots = []
        for sc in ep.all_scenes_uninterrupted():
            for sh in sc.shots:
                refr = reframe_camera_for_aspect(sh.camera_eye, sh.camera_aim, sh.lens_mm, full_fmt["aspect"])
                full_shots.append({**asdict(sh), "reframed": refr, "scene_id": sc.scene_id})

        return {
            "episode_id": ep.episode_id,
            "parts": part_plans,
            "full_episode": {
                **shared_ctx,
                "mode": "uninterrupted_episode",
                "format": full_fmt,
                "duration_sec": ep.total_duration_sec(),
                "shots": full_shots,
            },
        }

    def save_series(self, series_id):
        series = self.series_registry[series_id]
        path = self.root / f"{series_id}.storyforge.json"
        path.write_text(json.dumps(asdict(series), indent=2), encoding="utf-8")
        return path

    @classmethod
    def load_series(cls, path, root_dir=None):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        seasons = []
        for s in data.get("seasons", []):
            eps = []
            for e in s.get("episodes", []):
                parts = []
                for p in e.get("parts", []):
                    scenes = []
                    for sc in p.get("scenes", []):
                        shots = [ShotSpec(**sh) for sh in sc.get("shots", [])]
                        scenes.append(SceneSpec(**{**sc, "shots": shots}))
                    parts.append(PartSpec(**{**p, "scenes": scenes}))
                eps.append(EpisodeSpec(**{**e, "parts": parts}))
            seasons.append(SeasonSpec(**{**s, "episodes": eps}))
        spec = SeriesSpec(**{**data, "seasons": seasons})
        inst = cls(root_dir=root_dir)
        inst.register_series(spec)
        return inst, spec


def reframe_camera_for_aspect(eye, aim, lens_mm, target_aspect):
    """Deliberately reframe camera distance/FOV/vertical aim for 9:16 vs 16:9 instead of naive cropping (§1, §14)."""
    ex, ey, ez = [float(v) for v in eye]
    ax, ay, az = [float(v) for v in aim]
    dx, dy, dz = ex - ax, ey - ay, ez - az
    dist = max(0.25, (dx * dx + dy * dy + dz * dz) ** 0.5)
    # Portrait (aspect < 1) requires pulling back ~18% and shifting aim slightly down for mobile headroom & caption zone
    if float(target_aspect) < 1.0:
        pull = 1.18
        adj_lens = max(24.0, float(lens_mm) * 0.90)
        new_eye = [round(ax + dx * pull, 4), round(ay + dy * pull, 4), round(ez + 0.04, 4)]
        new_aim = [round(ax, 4), round(ay, 4), round(az - 0.06, 4)]
        safe_zone = {"top": 0.14, "bottom": 0.22, "sides": 0.08}
    else:
        adj_lens = float(lens_mm)
        new_eye = [round(ex, 4), round(ey, 4), round(ez, 4)]
        new_aim = [round(ax, 4), round(ay, 4), round(az, 4)]
        safe_zone = {"top": 0.06, "bottom": 0.10, "sides": 0.06}
    return {
        "eye": new_eye,
        "aim": new_aim,
        "lens_mm": round(adj_lens, 2),
        "target_aspect": round(float(target_aspect), 4),
        "safe_zone": safe_zone,
    }


class ReviewCanonRegistry:
    """Human review workflow separating drafts from locked production canon (§19)."""

    def __init__(self):
        self.items = {}
        self.history = []

    def submit_draft(self, category, asset_id, payload, *, reviewer_note=""):
        key = (category, asset_id)
        cur = self.items.get(key)
        if cur and cur["state"] == "locked":
            raise PermissionError(f"Asset '{category}/{asset_id}' is locked production canon; explicit unlock required.")
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:16]
        ver = (cur["version"] + 1) if cur else 1
        self.items[key] = {
            "category": category,
            "asset_id": asset_id,
            "version": ver,
            "state": "draft",
            "digest": digest,
            "payload": payload,
            "note": reviewer_note,
            "ts": time(),
        }
        self.history.append(("submit_draft", category, asset_id, ver, digest))
        return self.items[key]

    def approve_canon(self, category, asset_id, *, lock=False, reviewer="director"):
        key = (category, asset_id)
        if key not in self.items:
            raise KeyError(f"No submission for '{category}/{asset_id}'")
        self.items[key]["state"] = "locked" if lock else "approved_canon"
        self.items[key]["approved_by"] = reviewer
        self.history.append((self.items[key]["state"], category, asset_id, self.items[key]["version"], reviewer))
        return self.items[key]

    def dependency_invalidate(self, changed_digests: dict, cached_shot_deps: dict):
        """Return only shot IDs whose upstream character/environment/dialogue digest actually changed (§21)."""
        dirty = []
        for shot_id, deps in cached_shot_deps.items():
            if any(changed_digests.get(dep_key) != prev_d for dep_key, prev_d in deps.items()):
                dirty.append(shot_id)
        return sorted(dirty)


class ProductionResourceTracker:
    """Track render time, memory, API usage, and local cache hits across episodes (§21)."""

    def __init__(self):
        self.shots_rendered = 0
        self.shots_reused_from_cache = 0
        self.render_seconds = 0.0
        self.external_api_calls = 0
        self.peak_ram_mb = 0.0

    def record_shot(self, *, duration_s=0.0, from_cache=False, api_calls=0, ram_mb=0.0):
        if from_cache:
            self.shots_reused_from_cache += 1
        else:
            self.shots_rendered += 1
        self.render_seconds += float(duration_s)
        self.external_api_calls += int(api_calls)
        self.peak_ram_mb = max(self.peak_ram_mb, float(ram_mb))

    def summary(self):
        return {
            "shots_rendered": self.shots_rendered,
            "shots_reused_from_cache": self.shots_reused_from_cache,
            "total_render_seconds": round(self.render_seconds, 2),
            "external_api_calls": self.external_api_calls,
            "peak_ram_mb": round(self.peak_ram_mb, 1),
        }
