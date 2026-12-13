from pathlib import Path

import bpy
from mathutils import Vector

from production.radawn import tavern
from studio.cinema import bind_shots, sky
from studio.kit_stage import assemble

OUT = Path("build/letter").resolve()
OUT.mkdir(parents=True, exist_ok=True)


def light(name, pos, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )
    data.energy, data.size, data.color = energy, size, color


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    s.render.resolution_percentage = 100
    s.eevee.taa_render_samples = 5
    s.view_settings.look = "AgX - Medium High Contrast"
    assemble(s, tavern(), OUT)
    sky({"hour": 16, "weather": "clear"})
    s.objects["Sun"].rotation_euler = (
        Vector((0.64, -1, -0.33)).to_track_quat("-Z", "Y").to_euler()
    )
    light("Windows", (0, 4.4, 2), (0, 0, 1), 520, 5, (1, 0.76, 0.51))
    light("Bounce", (-1, -3, 2.7), (0, 0, 1), 76, 4, (0.72, 0.82, 1))
    light("Hearth", (4, 1.3, 2), (2, 0, 1), 240, 2, (1, 0.43, 0.16))
    light("Counter", (-4, 1, 2.8), (-4, 3, 1), 200, 2, (1, 0.59, 0.24))
    shots = [
        ("arrival", 4, (1.3, -5, 1.55), (-0.55, 0, 1.1), 32),
        ("letter", 4, (0, -3.8, 1.38), (0, 0, 1.04), 49),
        ("answer", 5, (-1.36, -0.405, 1.30), (0.76, 0, 1.10), 69),
        ("reaction", 4, (0.94, -0.63, 1.28), (-0.76, 0, 1.23), 70),
        ("silence", 3, (-0.74, -3.8, 1.43), (0, 0, 1.05), 44),
    ]
    bind_shots(
        s,
        {
            "fps": 24,
            "shots": [
                {
                    "id": n,
                    "seconds": t,
                    "eye": e,
                    "aim": a,
                    "lens": l,
                    "subject": None,
                    "transition": "cut",
                    "aperture": 3.8 if i in (2, 3) else 6,
                    "movement": "push" if i == 0 else "static",
                    "distance": 0.42,
                }
                for i, (n, t, e, a, l) in enumerate(shots)
            ],
        },
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "ward.blend"))
    return s


if __name__ == "__main__":
    build()
