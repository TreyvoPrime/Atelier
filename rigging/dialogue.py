"""Localized facial deformations fitted to calibrated front-view landmarks."""

import numpy as np

from rigging.performance_rig import generate_lipsync_tracks


def fit(mesh, mouth, eyes, separation, depth, blinks, cues):
    if mesh.data.shape_keys:
        raise ValueError("Preserve existing keys; map this rig explicitly")
    mesh.shape_key_add(name="Basis")
    points = np.empty(len(mesh.data.vertices) * 3, np.float32)
    mesh.data.vertices.foreach_get("co", points)
    x, y, z = points.reshape(-1, 3).T
    front = np.clip((depth - y) / 0.025, 0, 1)
    lips = front * np.exp(-((x / 0.024) ** 2) - ((z - mouth) / 0.018) ** 2)
    lids = front * np.exp(
        -(((abs(x) - separation) / 0.022) ** 4) - ((z - eyes) / 0.016) ** 4
    )
    if min(lips.sum(), lids.sum()) < 4:
        raise ValueError("Facial landmarks outside mesh")

    def morph(name, axis, offset):
        key = mesh.shape_key_add(name=name, from_mix=False)
        data = points.copy()
        data[axis::3] += offset
        key.data.foreach_set("co", data)
        return key

    jaw = morph(
        "jawOpen", 2, -0.019 * lips * np.clip((mouth + 0.003 - z) / 0.006, 0, 1)
    )
    morph("mouthFunnel", 0, -0.38 * lips * x)
    morph("mouthFrown", 2, -0.008 * lips * np.minimum(abs(x) / 0.015, 1))
    blink = morph("blink", 2, (eyes - z) * lids * 0.95)
    glance = morph("glance", 0, 0.005 * lids)
    for f in blinks:
        for off, v in [(-2, 0), (0, 1), (3, 0)]:
            blink.value = v
            blink.keyframe_insert("value", frame=f + off)
        for off, v in [(-7, 0), (-3, 0.9), (8, 0.7), (16, 0)]:
            glance.value = v
            glance.keyframe_insert("value", frame=f + off)
    result = []
    for start, wav, line in cues:
        track = generate_lipsync_tracks(
            [mesh], wav_path=str(wav), transcript=line, start_frame=start, emotion="sad"
        )
        for f in (start - 1, start + track["frames"]):
            for key in (jaw, mesh.data.shape_keys.key_blocks["mouthFunnel"]):
                key.value = 0
                key.keyframe_insert("value", frame=f)
        result.append(track)
    return result
