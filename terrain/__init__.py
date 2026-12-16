"""Terrain Forge — Studio procedural terrain, hydrology, ecosystem, and world-generation platform."""
from terrain.spec import TerrainCoordinates, TerrainHistory, TerrainSpec
try:
    from terrain.engine import TerrainForge
except ImportError:  # Pure-Python environments without Blender (bpy)
    TerrainForge = None
