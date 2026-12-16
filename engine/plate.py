"""Paint a deterministic, camera-space atmosphere behind straight-alpha renders."""
from math import cos, pi, sin
import random

try:
    from PIL import Image, ImageDraw, ImageColor, ImageFilter
except ImportError:
    Image = None
    ImageDraw = None
    ImageColor = None
    ImageFilter = None


def composite(path, preset, name, contacts=()):
    with Image.open(path) as src:
        figure = src.convert("RGBA")
    w, h = figure.size
    plate = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(plate)
    top, horizon, silhouette = map(ImageColor.getrgb, preset["sky"])
    def blend(a, b, t):
        return tuple(round(x * (1 - t) + y * t) for x, y in zip(a, b))
    for y in range(h):
        t = min(1, y / (.82 * h))
        draw.line((0, y, w, y), fill=blend(top, horizon, t))
    if name == "indoor":
        for x in (-.14, .23, .74):
            draw.polygon([(int(w*x), 0), (int(w*(x+.04)), 0),
                          (int(w*(x+.35)), h), (int(w*(x+.31)), h)], fill=silhouette)
    else:
        if name == "sunset":
            cx, cy, radius = .76*w, .40*h, .07*h
            draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(255, 224, 185))
        rng = random.Random(preset["plate_seed"])
        for _ in range(preset["cloud_strokes"]):
            x, y = rng.uniform(-.2, 1)*w, rng.uniform(.12, .61)*h
            length = rng.uniform(.025, .19)*w
            depth = rng.uniform(.001, .009)*h
            color = blend(blend(top, horizon, y/(.82*h)), horizon, rng.uniform(.16,.5))
            draw.polygon([(x,y), (x+.41*length,y-depth), (x+length,y-depth*.6),
                          (x+.74*length,y+depth*.3), (x+.14*length,y+depth)], fill=color)
        for depth in range(3):
            phase = rng.uniform(0, 2*pi)
            ridge = [(x, h*(.64+.12*depth+.05*sin(7*x/w+phase)+.023*cos(16*x/w+phase)
                              +.01*sin(41*x/w))) for x in range(w)]
            draw.polygon(ridge + [(w,h), (0,h)], fill=blend(horizon, silhouette, .3+.29*depth))
        if preset.get("utility_lines"):
            # Distant rural distribution pole; cables sag between their supports.
            px, py = .88*w, .69*h
            ink = blend(horizon, silhouette, .85)
            for offset in (-.017, .017):
                arm_y = py + offset*h
                draw.line((px-.028*w, arm_y, px+.028*w, arm_y), fill=ink, width=max(1, round(h*.003)))
                curve = [(x, arm_y + h*(.09*(1-((x-px)/w+1)**2) - .11*((x-px)/w)**2))
                         for x in range(w)]
                draw.line(curve, fill=ink, width=max(1, round(h*.0015)))
            draw.polygon([(px-.002*w,py-.03*h),(px+.002*w,py-.03*h),
                          (px+.004*w,h),(px-.004*w,h)], fill=ink)
    if contacts:
        ground = blend(silhouette, horizon, .20)
        draw.polygon([(0,h*.865), (w*.58,h*.885), (w,h*.86), (w,h), (0,h)], fill=ground)
        for x, y, altitude in contacts:
            opacity = max(0, .42 - altitude * 2.7)
            radius = h * (.046 + min(.02, altitude * .10))
            draw.ellipse((x*w-radius, y*h-h*.012, x*w+radius, y*h+h*.012),
                         fill=blend(ground, (43,30,49), opacity))
    plate = plate.filter(ImageFilter.GaussianBlur(max(0.6, h * .002)))
    plate.paste(figure, mask=figure.getchannel("A"))
    plate.save(path)
