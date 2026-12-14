"""Architecture Forge — Studio procedural and modular 3D building platform."""
from forge.spec import BuildingSpec, DependencyGraph, ForgeHistory

__all__ = ["ArchitectureForge", "BuildingSpec", "DependencyGraph", "ForgeHistory"]


def __getattr__(name):
    if name == "ArchitectureForge":
        from forge.engine import ArchitectureForge
        return ArchitectureForge
    raise AttributeError(name)
