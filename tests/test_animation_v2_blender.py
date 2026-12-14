"""Synthetic Blender verification. No private assets or paid calls."""
import json
import os
from pathlib import Path
import unittest
import bpy
from mathutils import Quaternion
from studio.animation_v2 import bake_gait, retarget, bake_channels
from studio.acting_v2 import performance, visemes, damped_response


def rig_fixture(name,quad=False):
    scene=bpy.context.scene
    arm=bpy.data.armatures.new(name)
    rig=bpy.data.objects.new(name,arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    pelvis=arm.edit_bones.new("pelvis")
    pelvis.head,pelvis.tail=(0,0,.89),(0,0,1.1)
    slots=(("FL",-.11,-.34),("FR",.11,-.34),("HL",-.11,.34),("HR",.11,.34)) if quad else (("L",-.11,0),("R",.11,0))
    bindings={}
    for side,x,y in slots:
        upper=arm.edit_bones.new("upper."+side)
        upper.head,upper.tail=(x,y,.89),(x,y-.08,.50)
        upper.parent=pelvis
        lower=arm.edit_bones.new("lower."+side)
        lower.head,lower.tail=upper.tail,(x,y,.10)
        lower.parent=upper
        foot=arm.edit_bones.new("foot."+side)
        foot.head,foot.tail=lower.tail,(x,y-.16,.05)
        foot.parent=lower
        bindings[side]={"end":"foot."+side,"pole":(0,-1,0)}
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return rig,bindings


class AnimationV2BlenderTests(unittest.TestCase):
    reports={}
    @classmethod
    def tearDownClass(cls):
        p=os.environ.get("ATELIER_ANIMATION_V2_METRICS")
        if p:
            Path(p).write_text(json.dumps({"blender":bpy.app.version_string,
               "reports":cls.reports,"scope":"synthetic armatures; not skinned meshes"},indent=2),encoding="utf-8")

    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene
        scene.frame_start,scene.frame_end=1,145
        scene.render.fps=24
        bpy.ops.mesh.primitive_plane_add(size=12)
        bpy.context.object.name="Synthetic ground"

    def check_gait(self,name,path,quad=False):
        rig,bindings=rig_fixture(name,quad)
        r=bake_gait(rig,bindings,path,gait=name,stop=145,stride_m=.30,
                    clearance_m=.035,root_drop_m=.10,bob_m=.008)
        self.reports[name]=r
        self.assertLessEqual(r["max_tracking_error_m"],.008)
        self.assertLessEqual(r["stance_drift_m"],.016)
        self.assertAlmostEqual(r["samples"][-1]["root"][0],path[-1][0],places=4)
        self.assertAlmostEqual(r["samples"][-1]["root"][1],path[-1][1],places=4)

    def test_walk_turn(self):
        self.check_gait("walk",[(0,0),(0,-.4),(.20,-.8)])

    def test_run(self):
        self.check_gait("run",[(0,0),(0,-.9)])

    def test_quadruped(self):
        self.check_gait("wolf_trot",[(0,0),(0,-.8)],True)

    def test_retarget(self):
        source,_=rig_fixture("Source")
        target,_=rig_fixture("Target")
        bone=source.pose.bones["upper.L"]
        bone.rotation_mode="QUATERNION"
        for frame,angle in ((1,0),(24,.25)):
            bone.rotation_quaternion=Quaternion((1,0,0),angle)
            bone.keyframe_insert("rotation_quaternion",frame=frame)
        report=retarget(source,target,{n:n for n in ("pelvis","upper.L","lower.L")},start=1,stop=24)
        bpy.context.scene.frame_set(24)
        self.assertAlmostEqual(target.pose.bones["upper.L"].rotation_quaternion.angle,.25,places=4)
        self.reports["retarget"]=report

    def test_acting_face_secondary(self):
        rig,_=rig_fixture("Actor")
        bpy.ops.mesh.primitive_cube_add(size=.1)
        mesh=bpy.context.object
        mesh.shape_key_add(name="Basis")
        shape=mesh.shape_key_add(name="AA")
        shape.data[0].co.x+=.01
        rows=performance(1,24,cues=[{"channel":"gesture","start":1,"end":24,"value":12}])
        speech=visemes(1,24,[(5,20,"AA")])
        secondary=damped_response([5]*24)
        for row,face,v in zip(rows,speech,secondary):
            row["channels"].update(face["channels"])
            row["channels"]["cloth"]=v
        report=bake_channels(rig,rows,{"gesture":("upper.L",(1,0,0),1),
                    "cloth":("lower.R",(0,0,1),1)},[("AA",mesh,"AA")])
        bpy.context.scene.frame_set(12)
        self.assertGreater(shape.value,.8)
        self.assertGreater(rig.pose.bones["upper.L"].rotation_quaternion.angle,.1)
        self.reports["acting"]=report
