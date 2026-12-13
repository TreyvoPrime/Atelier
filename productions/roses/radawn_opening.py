import json, sys
from pathlib import Path
from PIL import Image, ImageDraw
import bpy
from engine.spec import read
from studio.architecture import Kit
from studio.world import layout
from studio.cinema import sky, bind_shots
from studio.direction import shot_ranges
from studio.rose_assets import add_assets

out = Path("build/radawn-opening").resolve()
out.mkdir(exist_ok=True)
world = read("productions/roses/radawn.json") | {"hour": 8}
shots = []
for key, seconds, eye, aim, lens, move, distance in [
    ("01-city", 9, (5, -61, 28), (0, 8, 12), 36, "push", 8),
    ("02-civic", 5, (4, -21, 3), (0, 8, 9), 36, "truck", 3),
    ("03-market", 10, (-0.1, -12, 1.85), (2, -1, 1.58), 38, "push", 4),
    ("04-copper", 6, (-1, -5, 1.42), (-2.4, -3.05, 0.92), 58, "push", 0.4),
]:
    shots.append(
        dict(
            id=key,
            seconds=seconds,
            eye=eye,
            aim=aim,
            lens=lens,
            movement=move,
            distance=distance,
            subject=None,
            transition="cut",
        )
    )
plan = dict(
    scene="radawn-opening",
    location="radawn",
    fps=12,
    shots=shots,
    world=world,
    narration={
        "start": 2,
        "line": "All roads in Rexsomian lead to Radawn. So do its petitions.",
    },
)
(out / "plan.json").write_text(json.dumps(plan, indent=2))
(out / "radawn.json").write_text(json.dumps(world, indent=2))
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
kit = Kit(world)
kit.build(layout(world))
sky(world)
from random import Random

rng = Random(734)
kit.group("Paving and civic gardens")
for j in range(31):
    for i in range(21):
        x = (i - 10) * 0.49 + (j % 2) * 0.245
        y = -11 + j * 0.52
        kit.piece(
            "Granite sett",
            (x, y, 0.054 + rng.uniform(0, 0.008)),
            (0.465, 0.496, 0.025),
            rng.choice(("road", "road", "stone")),
            yaw=rng.uniform(-0.023, 0.023),
        )
for x in (-5, 5):
    for y in (-8, -2, 3):
        kit.piece("Planter", (x, y, 0.27), (1.21, 1.2, 0.54), "stone", "round")
        kit.piece("Promenade tree", (x, y, 1.8), (0.22, 0.22, 3.3), "wood", "round")
        for i in range(5):
            kit.piece(
                "Leaves",
                (
                    x + rng.uniform(-0.68, 0.68),
                    y + rng.uniform(-0.61, 0.61),
                    3.2 + i * 0.31,
                ),
                (1.7, 1.63, 1.3),
                "leaf" if i % 2 else "ground",
                "leaf",
            )
kit.group("Street commerce")
for x, y in [(3, -1), (3, 1.8), (-2.4, -3), (-3, 2)]:
    for a in (-0.68, 0.68):
        for b in (-0.66, 0.66):
            kit.piece("Oak leg", (x + a, y + b, 0.49), (0.11, 0.11, 0.98), "wood")
    kit.piece("Counter", (x, y, 0.87), (1.62, 1.5, 0.13), "wood")
    for b in (-0.72, 0.72):
        kit.piece("Canopy post", (x, y + b, 1.29), (0.10, 0.10, 2.58), "wood")
    if y != -3:
        for i in range(9):
            kit.piece(
                "Dyed canvas",
                (x, y - 0.77 + i * 0.19, 2.48),
                (1.85, 0.2, 0.07),
                "cloth" if i % 2 else "light",
            )
        for i in range(15):
            kit.piece(
                "Market loaf",
                (x - 0.52 + 0.26 * (i % 5), y - 0.52 + 0.33 * (i // 5), 1.01),
                (0.22, 0.27, 0.15),
                "gold",
                "leaf",
                yaw=i * 0.8,
            )
for i in range(2):
    coin = kit.piece(
        "Copper piece",
        (-2.42 + i * 0.09, -3.27, 0.948),
        (0.065, 0.065, 0.012),
        "gold",
        "round",
    )
    coin.rotation_euler.z = 0.25 * i
kit.group("Wheel crossing")
cart = bpy.data.objects.new("Cart", None)
s.collection.objects.link(cart)
recipe = "radawn_opening_assets.json"
sources = add_assets(
    s, recipe, Path(__file__).resolve().parent, frame_count=360, fps=12
)
(out / "asset-sources.json").write_text(json.dumps(sources, indent=2))
s.objects["Market wagon"].parent = cart
for frame, x in [(1, 12), (270, 12), (277, 7), (289, -0.7), (298, -7), (360, -12)]:
    cart.location = (x, -7.1, 0)
    cart.keyframe_insert("location", frame=frame)
bpy.context.view_layer.update()
bind_shots(s, plan)
s.render.engine = "BLENDER_EEVEE_NEXT"
s.eevee.taa_render_samples = 3
s.render.resolution_x, s.render.resolution_y = 640, 360
s.render.resolution_percentage = 100
s.view_settings.view_transform = "AgX"
s.render.image_settings.file_format = "PNG"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out / "stage.blend"), compress=True)
board = Image.new("RGB", (1280, 792), "#17141a")
draw = ImageDraw.Draw(board)
for i, (shot, start, end) in enumerate(shot_ranges(plan)):
    s.frame_set((start + end) // 2)
    s.render.filepath = str(out / (shot["id"] + ".png"))
    bpy.ops.render.render(write_still=True)
    x, y = i % 2 * 640, i // 2 * 396
    with Image.open(s.render.filepath) as im:
        board.paste(im, (x, y))
    draw.text(
        (x + 12, y + 368),
        shot["id"] + "   " + str((start - 1) / 12) + "s",
        fill="white",
    )
board.save(out / "storyboard.jpg", quality=94)
if "--boards" in sys.argv:
    sys.exit()
s.render.image_settings.file_format = "FFMPEG"
s.render.ffmpeg.format = "MPEG4"
s.render.ffmpeg.codec = "H264"
s.render.ffmpeg.constant_rate_factor = "HIGH"
for shot, start, end in shot_ranges(plan):
    s.frame_start, s.frame_end = start, end
    s.render.filepath = str(out / (shot["id"] + ".mp4"))
    s.render.use_file_extension = False
    bpy.ops.render.render(animation=True)
