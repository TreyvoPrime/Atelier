"""The Crown Road, its commercial ward, and the forest beyond the gate."""

from math import cos, pi, sin
from random import Random

NATURE = "Stylized Nature MegaKit[Standard]/FBX/"
PROPS = "Fantasy Props MegaKit[Standard]/Exports/FBX/"


class District:
    def __init__(self, seed):
        self.rows = []
        self.rng = Random(seed)

    def place(self, n, x, y, z, w, d, h, r=0):
        self.rows.append((n, (x, y, z), (w, d, h), r))

    def block(self, x, y, z, width, height, stone=False, tower=False):
        p = self.place
        for j in range(4):
            a = j * pi / 2
            px, py = x + sin(a) * width / 2, y - cos(a) * width / 2
            wall = (
                "Wall_UnevenBrick_Window_Wide_Round"
                if stone
                else "Wall_Plaster_Window_Wide_Flat"
            )
            p(wall, px, py, z, width, 0.36, height, 90 * j)
            p(
                "Corner_Exterior_Wood" if not stone else "Column_Round",
                px + cos(a) * width / 2,
                py + sin(a) * width / 2,
                z,
                0.28,
                0.28,
                height,
                90 * j,
            )
            if j < 2:
                p(
                    "Window_Wide_Round1" if stone else "Window_Wide_Flat1",
                    px + 0.16 * sin(a),
                    py - 0.16 * cos(a),
                    z + height * 0.27,
                    width * 0.66,
                    0.28,
                    height * 0.54,
                    90 * j,
                )
        p("Wall_Plaster_WoodGrid", x, y - width / 2 + 0.32, z, width, 0.18, height)
        p("Floor_WoodDark", x, y, z + height - 0.17, width + 0.32, width + 0.32, 0.25)
        if tower:
            p(
                "Roof_Tower_RoundTiles",
                x,
                y,
                z + height,
                width + 1,
                width + 1,
                width * 1.65,
            )

    def home(self, x, y, storeys):
        p = self.place
        for level in range(storeys):
            self.block(x, y, 3.1 * level, 4.5, 3.1, stone=level == 0)
        h = 3.1 * storeys
        direction = self.rng.choice([0, 90])
        p("Roof_RoundTiles_4x4", x, y, h, 5.12, 5.2, 3.1, direction)
        for sign in (-1, 1):
            p(
                "Roof_Front_Brick4",
                x + (2.25 * sign if not direction else 0),
                y + (2.25 * sign if direction else 0),
                h,
                4.55,
                0.28,
                2.69,
                90 - direction,
            )

        p("Prop_Chimney2", x + 1.38, y + 0.73, h + 0.5, 0.52, 0.54, 3.5)
        if not direction:
            p("Roof_Dormer_RoundTile", x - 0.4, y - 1.7, h + 0.26, 1.6, 1.6, 1.5)

    def crown(self):
        p = self.place
        for i in range(-6, 7):
            for j in range(-2, 7):
                p("Floor_UnevenBrick", i * 8, j * 8, -0.46, 8.01, 8.01, 0.46)
        for side in (-1, 1):
            for row in range(6):
                for col in range(4):
                    self.home(
                        side * (8.3 + col * 5.45),
                        row * 6.5 - 5 + self.rng.uniform(-0.45, 0.45),
                        self.rng.choice([2, 2, 3]),
                    )
                p(NATURE + "CommonTree_1", side * 4.5, 6.5 * row - 4, 0, 3.9, 3.9, 5.8)
            for i in range(3):
                x = side * (5.5 + 6 * i)
                for j in range(3):
                    self.block(x, 36, j * 4, 5.9, 4, True)
                for level in range(4 + i % 2):
                    self.block(x, 40, level * 5, 4.85, 5, True, level == 3 + i % 2)
                p("Banner_1", x, 32.65, 6, 1.55, 0.46, 5.1)
                p("Roof_RoundTiles_6x6", x, 36, 12, 6.4, 6.6, 4.3)
            for row in range(8):
                p("Arch_Gothic_RoundColumn", side * (2 + row * 4), 31, 0, 4.03, 2, 6.9)
            for j in range(5):
                self.block(side * 3.3, 40, 5 * j, 5, 5, True, j == 4)
        for j in range(5):
            self.block(0, 47, j * 6, 7, 6, True, j == 4)
        for i in range(50):
            size = self.rng.uniform(6, 17)
            p(
                NATURE + "Rock_Medium_1",
                self.rng.uniform(-72, 72),
                self.rng.uniform(60, 86),
                -5,
                size * 2,
                size,
                self.rng.uniform(18, 36),
                self.rng.randrange(180),
            )
        return self.rows

    def market(self):
        p = self.place
        for x in range(-12, 13, 4):
            for y in range(-8, 17, 4):
                p("Floor_UnevenBrick", x, y, -0.2, 4, 4, 0.2)
        for i in range(-2, 3):
            self.home(i * 5.4, 10, 2 + i % 2)
        for side in [-1, 1]:
            for y in (-2, 4):
                self.home(side * 9, y, 2)
            x = side * 2.65
            p(PROPS + "Stall_Empty", x, 2, 0, 3.4, 1.65, 2.68)
            for j in (-1, 0, 1):
                p(
                    PROPS
                    + ("FarmCrate_Apple" if (j + side) % 3 else "FarmCrate_Carrot"),
                    x + j * 0.84,
                    1.41,
                    0.94,
                    0.74,
                    0.59,
                    0.34,
                )
            p(PROPS + "Barrel", side * 4.8, 1.13, 0, 0.75, 0.73, 0.94)
            p(NATURE + "CommonTree_1", side * 5.25, 5, 0, 4, 4, 6.2)
            p("Banner_1", side * 4.32, 2.26, 0.1, 0.95, 0.4, 3.2)
        p("Prop_Wagon", 0.44, 5.3, 0, 2.3, 1.39, 1.7, 28)
        return self.rows

    def grove(self):
        p = self.place
        for i in range(-3, 4):
            for j in range(-1, 6):
                p(
                    NATURE + "Rock_Medium_1",
                    i * 4,
                    j * 4,
                    -1.3,
                    7,
                    7,
                    1.23,
                    self.rng.randrange(360),
                )
        for j in range(52):
            x, y = self.rng.uniform(-11, 11), self.rng.uniform(0.5, 22)
            if y < 4 and abs(x) < 2:
                continue
            size = self.rng.uniform(3, 6)
            p(
                NATURE + self.rng.choice(["CommonTree_1", "Pine_1", "Pine_3"]),
                x,
                y,
                -0.45,
                size,
                size,
                size * 2.1,
                self.rng.randrange(360),
            )
            p(NATURE + "Bush_Common", x + 0.7, y, -0.35, 2, 1.7, 1.35)
        for j in range(340):
            x, y = self.rng.uniform(-6, 6), self.rng.uniform(-1, 9)
            if abs(x) < 0.24 and abs(y) < 0.35:
                continue
            size = self.rng.uniform(0.45, 1.2)
            p(
                NATURE
                + self.rng.choice(
                    [
                        "Grass_Common_Short",
                        "Grass_Common_Tall",
                        "Grass_Common_Tall",
                        "Flower_3_Group",
                    ]
                ),
                x,
                y,
                -0.24,
                size,
                size,
                size * 0.58,
                self.rng.randrange(360),
            )
        p(NATURE + "Rock_Medium_1", 0, 0, -0.34, 0.82, 0.7, 0.4, 32)
        return self.rows
