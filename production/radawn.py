"""The bridge ward, street-facing ground floor and opposite merchants' row."""


def tavern():
    rows = []

    def put(n, x, y, z, w, d, h, r=0):
        rows.append((n, (x, y, z), (w, d, h), r))

    for x in range(-6, 7, 2):
        for y in range(-6, 5, 2):
            put("Floor_WoodDark", x, y, -0.14, 2, 2, 0.14)
            put("Floor_WoodLight", x, y, 3.8, 2, 2, 0.14)
        put("Wall_UnevenBrick_Straight", x, -6.95, 0, 2, 0.3, 3.8)
        put("Wall_UnevenBrick_Straight", x, 4.9, 0, 2, 0.35, 0.87)
        put("Wall_Plaster_WoodGrid", x, 4.9, 3, 2, 0.28, 0.8)
        put("Corner_Exterior_Wood", x + 1, 4.8, 0, 0.24, 0.26, 3.8)
        put("Floor_WoodDark", x + 1, -1, 3.48, 0.26, 12, 0.32)
        for dx in (-0.5, 0, 0.5):
            put("Corner_Exterior_Wood", x + dx, 4.9, 0.87, 0.055, 0.07, 2.13)
        put("Floor_WoodDark", x, 4.9, 2.34, 2, 0.08, 0.065)
        put("Floor_WoodDark", x, 4.86, 0.84, 2, 0.54, 0.1)
    for y in range(-6, 5, 2):
        for x in (-6.9, 6.9):
            put("Wall_Plaster_WoodGrid", x, y, 0, 2, 0.25, 3.8, 90)
    for x in (-5, -3, 3, 5):
        put("Corner_Exterior_Wood", x, 2, 0, 0.29, 0.29, 3.8)
        put("Lantern_Wall", x, 1.78, 2.1, 0.3, 0.32, 0.56)
        put(
            "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel",
            x,
            3,
            0.0,
            0.71,
            0.71,
            0.98,
        )
    for x in (-5, -3):
        put("Shelf_Arch", x, 4.39, 0, 1.85, 0.58, 2.92)
        put("Table_Large", x, 2.7, 0, 2, 1, 1)
        for height in (0.48, 1.43, 2.36):
            for j in range(6):
                put(
                    "Bottle_1" if j % 3 else "Pot_1",
                    x - 0.64 + j * 0.25,
                    4.24,
                    height,
                    0.15,
                    0.15,
                    0.25 + j * 0.028,
                )
        for j in range(4):
            put(
                "Bottle_1",
                x - 0.65 + j * 0.34,
                2.82,
                1,
                0.12,
                0.12,
                0.28 + 0.05 * (j % 2),
            )
    for x, y in [(0, 0), (4, 0), (-4, -1), (1.65, 3.1)]:
        put("Table_Large", x, y, 0, 1.52, 1.05, 0.76, 90)
        for side in [-1, 1]:
            put("Chair_1", x + side * 0.81, y, 0, 0.46, 0.49, 0.96, -90 * side)
            put("Mug", x + side * 0.31, y + 0.43, 0.76, 0.14, 0.12, 0.14, 30 * side)
        put("Candle_1", x, y + 0.59, 0.76, 0.078, 0.078, 0.19)
    for x in range(-24, 25, 6):
        for y in (16, 28):
            h = 6 + (x // 6 % 3) * 1.2
            for k in range(2):
                for dx in (-2, 0, 2):
                    n = (
                        "Wall_Plaster_Window_Wide_Round"
                        if k
                        else "Wall_UnevenBrick_Window_Wide_Flat"
                    )
                    put(n, x + dx, y, h * k / 2, 2, 0.3, h / 2)
                    put(
                        "Window_Wide_Round1" if k else "Window_Wide_Flat1",
                        x + dx,
                        y - 0.16,
                        h * k / 2 + 0.86,
                        1.25,
                        0.17,
                        1.48,
                    )
                    put(
                        "Corner_Exterior_Wood",
                        x + dx + 1,
                        y - 0.15,
                        h * k / 2,
                        0.16,
                        0.21,
                        h / 2,
                    )
                put("Floor_WoodDark", x, y - 0.18, h * k / 2, 6, 0.42, 0.22)
            put("Roof_RoundTiles_6x6", x, y + 2.9, h, 6.1, 6.6, 3.2)
            put("Prop_Chimney", x + 1.9, y + 2.6, h + 1, 0.72, 0.66, 2.85)
    for x in (-9, -3, 2, 7, 12):
        put(
            "Stylized Nature MegaKit[Standard]/FBX/CommonTree_1",
            x,
            10,
            -0.16,
            4.7,
            4.2,
            5.8,
        )
    for i in range(-3, 4):
        put("Floor_UnevenBrick", i * 8, 10, -0.32, 8, 12, 0.32)
    return rows
