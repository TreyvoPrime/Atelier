"""Atelier Terrain Preset Library: 15 reusable, customizable landscape presets for all productions."""
from copy import deepcopy

from terrain.spec import TerrainSpec, deep_merge


TERRAIN_PRESETS = {
    "medieval_capital_streets": {
        "identity": {"name": "Medieval Capital Streets"},
        "geometry": {"width": 120.0, "length": 120.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "city_grade", "type": "sloped_street", "enabled": True, "amplitude": 2.4, "angle_deg": 90.0},
            {"id": "promenade", "type": "raised_sidewalk", "enabled": True, "amplitude": 0.35, "mask": {"type": "directional", "angle_deg": 90.0, "start": 10.0, "end": 18.0}},
        ],
        "surfaces": {"primary_ground": "grass", "rock_surface": "rocky_terrain", "dirt_surface": "packed_dirt", "moss_strength": 0.45},
        "surface_regions": [
            {"id": "capital_avenue", "surface": "cobblestone", "shape": "corridor", "width": 12.0, "feather": 1.2, "points": [[-50.0, 0.0], [0.0, 0.0], [50.0, 0.0]]},
        ],
        "roads": [
            {"id": "main_street", "type": "medieval_cobblestone", "width": 7.5, "curb_height": 0.14, "sidewalk_width": 2.0, "points": [[-52.0, 0.0], [0.0, 0.0], [52.0, 0.0]]},
            {"id": "cross_lane", "type": "stone_sidewalk", "width": 4.2, "curb_height": 0.10, "points": [[0.0, -45.0], [0.0, 45.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.45},
        "vegetation": {"enabled": True, "density": 0.35, "road_clearance_m": 2.2},
        "scatter": {"enabled": True, "density": 0.75, "profiles": ["pebbles", "grass_tufts", "fallen_leaves"]},
        "weather": {"preset": "clear"},
    },
    "royal_palace_courtyard": {
        "identity": {"name": "Royal Palace Courtyard"},
        "geometry": {"width": 100.0, "length": 100.0, "resolution": 112, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "court_terrace", "type": "plateau", "enabled": True, "amplitude": 1.2, "frequency": 0.015},
        ],
        "surfaces": {"primary_ground": "grass", "dirt_surface": "gravel", "moss_strength": 0.25},
        "surface_regions": [
            {"id": "marble_court", "surface": "marble_flooring", "shape": "rect", "center_x": 0.0, "center_y": 0.0, "width": 42.0, "length": 36.0, "feather": 0.8},
        ],
        "roads": [
            {"id": "processional", "type": "palace_road", "width": 8.0, "curb_height": 0.12, "sidewalk_width": 1.8, "points": [[0.0, -46.0], [0.0, 40.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.40},
        "vegetation": {"enabled": True, "density": 0.30, "road_clearance_m": 3.0},
        "scatter": {"enabled": True, "density": 0.55, "profiles": ["petals", "pebbles"]},
        "weather": {"preset": "clear"},
    },
    "weathered_lower_district": {
        "identity": {"name": "Weathered Lower District"},
        "geometry": {"width": 110.0, "length": 110.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "uneven_lanes", "type": "rolling_hills", "enabled": True, "amplitude": 2.2, "frequency": 0.035, "octaves": 4},
            {"id": "drainage_dip", "type": "depression", "enabled": True, "amplitude": 0.55, "radius": 18.0},
        ],
        "surfaces": {"primary_ground": "packed_dirt", "rock_surface": "rocky_terrain", "dirt_surface": "mud", "moss_strength": 0.95, "height_blend_contrast": 0.52},
        "surface_regions": [
            {"id": "worn_cobble", "surface": "cobblestone", "shape": "rect", "center_x": 0.0, "center_y": 0.0, "width": 34.0, "length": 34.0, "feather": 2.5},
        ],
        "roads": [
            {"id": "lower_alley", "type": "village_pathway", "width": 4.2, "rut_depth": 0.05, "points": [[-45.0, -12.0], [-10.0, 2.0], [18.0, -4.0], [46.0, 10.0]]},
        ],
        "biomes": {"presets": ["grassland", "temperate_forest"], "moisture_bias": 0.68},
        "vegetation": {"enabled": True, "density": 0.45, "road_clearance_m": 1.6},
        "scatter": {"enabled": True, "density": 1.15, "profiles": ["pebbles", "weeds", "moss_patches", "debris", "puddles"]},
        "weather": {"preset": "overcast", "wet": 0.25, "puddle": 0.22},
    },
    "rural_village": {
        "identity": {"name": "Rural Village"},
        "geometry": {"width": 140.0, "length": 140.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "village_knolls", "type": "rolling_hills", "enabled": True, "amplitude": 4.2, "frequency": 0.022, "octaves": 4},
        ],
        "surfaces": {"primary_ground": "grass", "dirt_surface": "packed_dirt", "moss_strength": 0.65},
        "roads": [
            {"id": "village_lane", "type": "rural_dirt", "width": 4.6, "rut_depth": 0.06, "points": [[-58.0, -24.0], [-15.0, -4.0], [20.0, 8.0], [58.0, 22.0]]},
            {"id": "cottage_path", "type": "village_pathway", "width": 2.4, "points": [[-15.0, -4.0], [-8.0, 26.0]]},
        ],
        "biomes": {"presets": ["grassland", "temperate_forest"], "moisture_bias": 0.56},
        "vegetation": {"enabled": True, "density": 0.72, "road_clearance_m": 2.2},
        "scatter": {"enabled": True, "density": 0.95, "profiles": ["grass_tufts", "wildflowers", "pebbles", "twigs"]},
        "weather": {"preset": "clear"},
    },
    "countryside_dirt_road": {
        "identity": {"name": "Countryside Dirt Road"},
        "geometry": {"width": 150.0, "length": 150.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "countryside_rolls", "type": "rolling_hills", "enabled": True, "amplitude": 6.8, "frequency": 0.020, "octaves": 4},
        ],
        "surfaces": {"primary_ground": "grass", "dirt_surface": "packed_dirt", "rock_surface": "rocky_terrain"},
        "roads": [
            {"id": "country_track", "type": "rural_dirt", "width": 4.0, "rut_depth": 0.075, "points": [[-66.0, -34.0], [-20.0, -8.0], [18.0, 14.0], [64.0, 30.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.52},
        "vegetation": {"enabled": True, "density": 0.68, "road_clearance_m": 2.4},
        "scatter": {"enabled": True, "density": 1.0, "profiles": ["grass_tufts", "pebbles", "wildflowers", "gravel"]},
        "weather": {"preset": "clear"},
    },
    "mountain_landscape": {
        "identity": {"name": "Mountain Landscape"},
        "geometry": {"width": 240.0, "length": 240.0, "resolution": 160, "tile_grid": [3, 3]},
        "landforms": [
            {"id": "alpine_spine", "type": "mountain_range", "enabled": True, "amplitude": 46.0, "frequency": 0.014, "octaves": 5, "ridge_angle_deg": 28.0},
            {"id": "pass_valley", "type": "valley", "enabled": True, "amplitude": 12.0, "valley_width": 28.0, "angle_deg": 22.0, "blend_mode": "add"},
        ],
        "erosion": {"enabled": True, "hydraulic_iterations": 600, "thermal_iterations": 8, "strength": 0.85},
        "surfaces": {"primary_ground": "grass", "rock_surface": "rocky_terrain", "dirt_surface": "gravel"},
        "roads": [
            {"id": "mountain_pass", "type": "mountain_trail", "width": 3.0, "points": [[-95.0, -40.0], [-24.0, -10.0], [32.0, 12.0], [95.0, 38.0]]},
        ],
        "geology": {"rocks_density": 0.65, "cliff_threshold_deg": 28.0},
        "biomes": {"presets": ["grassland", "alpine", "tundra"], "moisture_bias": 0.45},
        "vegetation": {"enabled": True, "density": 0.50, "road_clearance_m": 2.4},
        "scatter": {"enabled": True, "density": 0.90, "profiles": ["pebbles", "gravel", "small_stones"]},
        "weather": {"preset": "clear"},
    },
    "enchanted_forest": {
        "identity": {"name": "Enchanted Forest"},
        "geometry": {"width": 130.0, "length": 130.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "woodland_swales", "type": "rolling_hills", "enabled": True, "amplitude": 5.5, "frequency": 0.026, "octaves": 4},
        ],
        "surfaces": {"primary_ground": "forest_floor", "dirt_surface": "loose_soil", "moss_strength": 1.0},
        "roads": [
            {"id": "forest_footpath", "type": "forest_path", "width": 2.4, "points": [[-52.0, -28.0], [-14.0, -2.0], [18.0, 10.0], [50.0, 26.0]]},
        ],
        "biomes": {"presets": ["temperate_forest"], "moisture_bias": 0.72},
        "vegetation": {"enabled": True, "density": 0.92, "clustering": 0.75, "road_clearance_m": 1.8},
        "scatter": {"enabled": True, "density": 1.25, "profiles": ["fallen_leaves", "moss_patches", "twigs", "ferns", "petals"]},
        "weather": {"preset": "misty_dawn"},
    },
    "grassy_meadow": {
        "identity": {"name": "Grassy Meadow"},
        "geometry": {"width": 140.0, "length": 140.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "meadow_rolls", "type": "rolling_hills", "enabled": True, "amplitude": 5.0, "frequency": 0.018, "octaves": 3},
        ],
        "surfaces": {"primary_ground": "grass", "dirt_surface": "packed_dirt", "moss_strength": 0.4},
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.58},
        "vegetation": {"enabled": True, "density": 0.85, "clustering": 0.65},
        "scatter": {"enabled": True, "density": 1.10, "profiles": ["grass_tufts", "wildflowers", "petals", "pebbles"]},
        "weather": {"preset": "clear"},
    },
    "rainy_marketplace": {
        "identity": {"name": "Rainy Marketplace"},
        "geometry": {"width": 110.0, "length": 110.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "market_basin", "type": "depression", "enabled": True, "amplitude": 0.45, "radius": 24.0},
        ],
        "surfaces": {"primary_ground": "cobblestone", "dirt_surface": "mud", "moss_strength": 0.75},
        "surface_regions": [
            {"id": "plaza_stone", "surface": "cobblestone", "shape": "circle", "center_x": 0.0, "center_y": 0.0, "radius": 34.0, "feather": 2.0},
        ],
        "roads": [
            {"id": "market_thoroughfare", "type": "medieval_cobblestone", "width": 7.0, "curb_height": 0.12, "points": [[-48.0, 0.0], [0.0, 0.0], [48.0, 0.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.85},
        "vegetation": {"enabled": False},
        "scatter": {"enabled": True, "density": 0.90, "profiles": ["puddles", "pebbles", "fallen_leaves", "debris"]},
        "weather": {"preset": "rain", "wet": 0.90, "puddle": 0.82, "rain_ripples": 0.92},
    },
    "snow_covered_village": {
        "identity": {"name": "Snow-Covered Village"},
        "geometry": {"width": 140.0, "length": 140.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "winter_hills", "type": "rolling_hills", "enabled": True, "amplitude": 6.5, "frequency": 0.022, "octaves": 4},
        ],
        "surfaces": {"primary_ground": "snow", "rock_surface": "rocky_terrain", "dirt_surface": "packed_dirt"},
        "roads": [
            {"id": "snow_track", "type": "rural_dirt", "width": 3.8, "rut_depth": 0.06, "points": [[-56.0, -20.0], [0.0, 0.0], [56.0, 18.0]]},
        ],
        "geology": {"snow_line": -2.0},
        "biomes": {"presets": ["tundra", "grassland"], "moisture_bias": 0.50, "temperature_bias": 0.15},
        "vegetation": {"enabled": True, "density": 0.45, "road_clearance_m": 2.2},
        "scatter": {"enabled": True, "density": 0.65, "profiles": ["small_stones", "twigs"]},
        "weather": {"preset": "snow", "snow": 0.92, "frost": 0.65},
    },
    "ancient_ruins": {
        "identity": {"name": "Ancient Ruins"},
        "geometry": {"width": 130.0, "length": 130.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "ruin_terraces", "type": "terraces", "enabled": True, "amplitude": 7.5, "levels": 5},
        ],
        "surfaces": {"primary_ground": "grass", "rock_surface": "rocky_terrain", "dirt_surface": "loose_soil", "moss_strength": 1.0},
        "surface_regions": [
            {"id": "broken_sanctum", "surface": "flagstone", "shape": "circle", "center_x": 0.0, "center_y": 0.0, "radius": 22.0, "feather": 3.0},
        ],
        "roads": [
            {"id": "broken_causeway", "type": "gravel_trail", "width": 4.0, "points": [[-50.0, -30.0], [-10.0, -6.0], [0.0, 0.0]]},
        ],
        "biomes": {"presets": ["temperate_forest", "grassland"], "moisture_bias": 0.66},
        "vegetation": {"enabled": True, "density": 0.78, "road_clearance_m": 1.6},
        "scatter": {"enabled": True, "density": 1.30, "profiles": ["moss_patches", "weeds", "pebbles", "small_stones", "surface_cracks"]},
        "weather": {"preset": "overcast"},
    },
    "riverbank": {
        "identity": {"name": "Riverbank"},
        "geometry": {"width": 150.0, "length": 150.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "river_valley_base", "type": "river_valley", "enabled": True, "amplitude": 8.0, "valley_width": 26.0, "angle_deg": 18.0},
            {"id": "bank_bench", "type": "riverbank", "enabled": True, "amplitude": 2.8, "blend_mode": "add"},
        ],
        "hydrology": {
            "rivers": [{"id": "main_river", "width": 9.5, "depth": 2.4, "fantasy_override": True, "points": [[-68.0, -18.0], [-18.0, -4.0], [22.0, 6.0], [68.0, 18.0]]}],
        },
        "surfaces": {"primary_ground": "grass", "dirt_surface": "mud", "moss_strength": 0.85},
        "biomes": {"presets": ["grassland", "temperate_forest"], "moisture_bias": 0.80},
        "vegetation": {"enabled": True, "density": 0.78},
        "scatter": {"enabled": True, "density": 1.15, "profiles": ["pebbles", "small_stones", "grass_tufts", "moss_patches"]},
        "weather": {"preset": "clear"},
    },
    "coastal_settlement": {
        "identity": {"name": "Coastal Settlement"},
        "geometry": {"width": 160.0, "length": 160.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "harbor_coast", "type": "coastal_settlement", "enabled": True, "amplitude": 9.0},
        ],
        "hydrology": {"coastline": {"sea_level": 0.0}},
        "surfaces": {"primary_ground": "grass", "dirt_surface": "sand", "rock_surface": "rocky_terrain"},
        "surface_regions": [
            {"id": "quay_plaza", "surface": "flagstone", "shape": "rect", "center_x": 18.0, "center_y": 0.0, "width": 32.0, "length": 50.0, "feather": 2.0},
        ],
        "roads": [
            {"id": "harbor_road", "type": "medieval_cobblestone", "width": 5.5, "points": [[8.0, -45.0], [18.0, 0.0], [14.0, 45.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.65},
        "vegetation": {"enabled": True, "density": 0.45, "road_clearance_m": 2.2},
        "scatter": {"enabled": True, "density": 0.95, "profiles": ["pebbles", "gravel", "grass_tufts"]},
        "weather": {"preset": "clear"},
    },
    "agricultural_countryside": {
        "identity": {"name": "Agricultural Countryside"},
        "geometry": {"width": 160.0, "length": 160.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "farmland_swells", "type": "agricultural_land", "enabled": True, "amplitude": 3.8, "frequency": 0.018},
        ],
        "surfaces": {"primary_ground": "grass", "dirt_surface": "loose_soil"},
        "surface_regions": [
            {"id": "north_field", "surface": "agricultural_field", "shape": "rect", "center_x": -22.0, "center_y": 24.0, "width": 46.0, "length": 34.0, "feather": 2.0},
            {"id": "south_field", "surface": "agricultural_field", "shape": "rect", "center_x": 24.0, "center_y": -22.0, "width": 44.0, "length": 32.0, "feather": 2.0},
        ],
        "roads": [
            {"id": "farm_lane", "type": "rural_dirt", "width": 3.8, "rut_depth": 0.06, "points": [[-66.0, 0.0], [0.0, 2.0], [66.0, -4.0]]},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.58},
        "vegetation": {"enabled": True, "density": 0.52, "road_clearance_m": 2.2},
        "scatter": {"enabled": True, "density": 0.90, "profiles": ["grass_tufts", "pebbles", "wildflowers"]},
        "weather": {"preset": "clear"},
    },
    "interior_stone_flooring": {
        "identity": {"name": "Interior Stone Flooring", "environment": "interior"},
        "geometry": {"width": 48.0, "length": 48.0, "resolution": 64, "tile_grid": [1, 1]},
        "landforms": [
            {"id": "hall_floor", "type": "custom", "enabled": True, "amplitude": 0.05, "frequency": 0.06, "octaves": 2},
        ],
        "surfaces": {"primary_ground": "flagstone", "rock_surface": "marble_flooring", "dirt_surface": "packed_dirt", "moss_strength": 0.25},
        "surface_regions": [
            {"id": "hall_dais", "surface": "marble_flooring", "shape": "rect", "center_x": 0.0, "center_y": 10.0, "width": 20.0, "length": 12.0, "feather": 0.4},
        ],
        "biomes": {"presets": ["grassland"], "moisture_bias": 0.30},
        "vegetation": {"enabled": False},
        "scatter": {"enabled": True, "density": 0.45, "profiles": ["debris", "surface_cracks", "fallen_leaves"]},
        "weather": {"preset": "clear"},
    },
}

TERRAIN_PRESET_NAMES = tuple(TERRAIN_PRESETS.keys())


def list_terrain_presets():
    """Return all available preset keys along with their human-readable names and defaults."""
    return [
        {
            "id": key,
            "name": cfg.get("identity", {}).get("name", key),
            "environment": cfg.get("identity", {}).get("environment", "exterior"),
            "primary_ground": cfg.get("surfaces", {}).get("primary_ground", "grass"),
            "road_count": len(cfg.get("roads", ())),
        }
        for key, cfg in TERRAIN_PRESETS.items()
    ]


def get_terrain_preset(name, overrides=None):
    """Return an editable TerrainSpec dict merged cleanly from a named terrain preset."""
    key = (name or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key not in TERRAIN_PRESETS:
        raise KeyError(f"Unknown terrain preset '{name}'. Available: {list(TERRAIN_PRESET_NAMES)}")
    base = deepcopy(TERRAIN_PRESETS[key])
    base.setdefault("identity", {})["preset"] = key
    return deep_merge(base, overrides or {})


def get_terrain_preset_spec(name, overrides=None):
    """Instantiate a validated, production-agnostic TerrainSpec from a named preset."""
    return TerrainSpec(get_terrain_preset(name, overrides=overrides))
