"""Apply shot channels relative to the bound character's neutral pose."""
from math import radians
from mathutils import Quaternion, Vector


def sample(keys, time):
    for (start, a), (end, b) in zip(keys, keys[1:]):
        if time <= end:
            t = max(0, (time - start) / (end - start))
            return a + (b - a) * t * t * (3 - 2 * t)
    return keys[-1][1]


class Performance:
    def __init__(self, scene, binding):
        rig, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
        self.joints = {}
        for channel, entries in binding["joints"].items():
            for name, axis, gain in entries:
                bone = rig.pose.bones[name]
                basis = (rig.matrix_world @ bone.bone.matrix_local).to_quaternion()
                bone.rotation_mode = "QUATERNION"
                local_axis = basis.inverted() @ Vector(axis)
                self.joints.setdefault(name, (bone, bone.rotation_quaternion.copy(), []))[2].append(
                    (channel, local_axis, gain)
                )
        self.morphs = {}
        for channel, name in binding["morphs"].items():
            keys = [obj.data.shape_keys.key_blocks.get(name) for obj in scene.objects
                    if obj.type == "MESH" and obj.data.shape_keys]
            self.morphs[channel] = [key for key in keys if key is not None]
            if not self.morphs[channel]:
                raise ValueError(f"Missing performance shape {name}")

    def apply(self, channels):
        for bone, rest, controls in self.joints.values():
            rotation = rest.copy()
            for channel, axis, gain in controls:
                rotation @= Quaternion(axis, radians(gain * channels.get(channel, 0)))
            bone.rotation_quaternion = rotation
        for channel, keys in self.morphs.items():
            for key in keys:
                key.value = channels[channel]
