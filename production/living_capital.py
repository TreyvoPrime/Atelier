"""Persistent Radawn skyline and merchant approach in metres."""

import json
from pathlib import Path

from production.radawn_exterior import NATURE, PROPS, District

PLAN = json.loads(
    (
        Path(__file__).resolve().parents[1] / "productions/roses/living-capital.json"
    ).read_text()
)


def streets():
    d = District(PLAN["seed"])
    p = d.place
    rng = d.rng
    for name, (x, y, z) in PLAN["districts"].items():
        if name == "market":
            for j in range(-2, 9):
                for i in range(-3, 4):
                    p("Floor_UnevenBrick", x + 4 * i, y + j * 4, z - 0.18, 4, 4, 0.18)
            for j in range(6):
                cy = y + j * 5.2
                cx = x - 7 + 0.9 * j**0.6
                d.home(cx, cy, 2 + j % 2)
                p("Arch_Round_RoundColumn", cx + 2.52, cy, z, 4.7, 0.75, 3.35, 90)
                p("Prop_Vine1", cx + 2.6, cy, z + 2.65, 2.8, 0.32, 2.25, 90)
                p("Banner_1", cx + 2.78, cy - 1.86, z + 1.95, 0.84, 0.2, 2.5)
                p(PROPS + "Stall_Empty", cx + 3.45, cy, z, 3.6, 1.65, 2.67, 90)
                for k in range(-1, 2):
                    p(
                        PROPS + ("FarmCrate_Apple" if k else "FarmCrate_Carrot"),
                        cx + 4.1,
                        cy + k,
                        0.96,
                        0.82,
                        0.65,
                        0.4,
                        90,
                    )
                p(
                    NATURE + "Bush_Common_Flowers",
                    cx + 3.8,
                    cy + 2,
                    -0.07,
                    1.6,
                    1.6,
                    1.38,
                )
                p("Wall_UnevenBrick_Straight", 5, cy, -0.1, 0.74, 0.74, 1.24)
                p("Pot_1", 5, cy, 1.1, 0.73, 0.73, 0.65)
                p("Prop_MetalFence_Ornament", 5, cy + 2.6, 0, 5.2, 0.16, 0.98, 90)
                p(NATURE + "Bush_Common_Flowers", 5, cy, 1.48, 1.45, 1.45, 1.18)
                if j % 2 == 0:
                    p(NATURE + "CommonTree_1", 8, cy, -0.18, 5.8, 5.8, 8.4)
            for i in range(6):
                p(NATURE + "Bush_Common", 6.8, 4 * i, -0.24, 3.1, 4.5, 1.4)
            for i in range(-5, 7):
                p("Arch_Round_RoundColumn", i * 7, 27, -0.1, 7.05, 3, 6.7)
                p("Floor_UnevenBrick", i * 7, 27, 6.45, 7, 4, 0.46)
                p("Prop_MetalFence_Ornament", i * 7, 25.25, 6.91, 7, 0.18, 0.9)
                p("Banner_1", i * 7 + 3.5, 25.3, 3.2, 1.32, 0.28, 3.94)
        else:
            p("Floor_UnevenBrick", x, y, z - 0.55, 66, 18, 0.55)
            for j in range(-5, 6):
                cx = x + j * 5.8
                if z > 0:
                    p("Wall_UnevenBrick_Straight", cx, y - 9, -0.3, 5.82, 1.15, z + 0.3)
                    amount = rng.uniform(0.75, 1.04)
                    if name != "residential" or abs(cx) > 10:
                        p(NATURE + "Rock_Medium_1", cx, y - 12, -2, 10, 10, z * amount)
                    else:
                        p("Wall_Plaster_Door_Round", cx, y - 10, 0, 5.8, 0.42, 5.9)
                        p("Door_1_Round", cx, y - 10.23, 0, 2.92, 0.23, 4.05)
                    if name == "noble":
                        p("Arch_Round_RoundColumn", cx, y - 10, 7, 5.8, 1.6, 7)
                    p(NATURE + "Bush_Common", cx, y - 9, z - 0.38, 5.8, 2, 1.56)
                if name == "citadel":
                    h = 2 + (j % 3 == 0) + 2 * (j == 0) + (j == 2 or j == -2)
                    for k in range(h):
                        d.block(cx, y, z + k * 3.55, 5.45, 3.55, True, k == h - 1)
                else:
                    base = len(d.rows)
                    d.home(cx, y + rng.uniform(-5, 3), rng.choice([1, 2, 2, 3]))
                    for idx in range(base, len(d.rows)):
                        n, (a, b, c), size, r = d.rows[idx]
                        d.rows[idx] = (n, (a, b, c + z), size, r)
                p(
                    NATURE + "CommonTree_1",
                    cx - 2,
                    y - 6,
                    z - 0.5,
                    4,
                    4,
                    rng.uniform(4, 8),
                )
    for i in range(-8, 9):
        p(
            NATURE + "Rock_Medium_1",
            i * 13,
            124,
            -6,
            34,
            35,
            rng.uniform(27, 50),
            rng.randrange(180),
        )
    return d.rows
