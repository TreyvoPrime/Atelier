"""Temporal QC regression fixtures; no Blender rendering required by the fixtures."""
from PIL import Image
from studio.inspection_chamber import inspect_temporal_flicker


def frames(tmp_path, values):
    paths = []
    for i, value in enumerate(values):
        path = tmp_path / f"{i:05}.png"
        Image.new("RGB", (64, 36), (value,) * 3).save(path)
        paths.append(path)
    return paths


def test_missing_and_short_evidence(tmp_path):
    paths = frames(tmp_path, [0, 0, 0])
    assert not inspect_temporal_flicker(paths[:2])["passed"]
    paths[1].unlink()
    assert not inspect_temporal_flicker(paths)["passed"]


def test_transient_flash_uses_absolute_frame(tmp_path):
    paths = frames(tmp_path, [0, 255, 0, 0, 0])
    report = inspect_temporal_flicker(paths, frame_numbers=[100, 101, 102, 103, 104])
    assert not report["passed"]
    assert report["flicker_events"][0]["frame_index"] == 101


def test_sustained_light_change_is_not_flicker(tmp_path):
    paths = frames(tmp_path, [0, 0, 255, 255, 255])
    assert inspect_temporal_flicker(paths)["passed"]


def test_cut_exemption(tmp_path):
    paths = frames(tmp_path, [0, 255, 0, 0, 0])
    assert inspect_temporal_flicker(paths, cut_frames=[2])["passed"]
