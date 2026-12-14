"""Opt-in Blender adapters for animation v2. Use reviewed work-copy rigs."""
from math import cos, sin, isfinite, radians
import bpy
from mathutils import Matrix, Quaternion, Vector
from studio.motion_plan import plan, measure
from studio.contact_motion import solve
from studio.integration import ground


def _clean(rig):
    if rig.type != "ARMATURE" or rig.parent:
        raise ValueError("Use an unparented armature working copy")
    ad=rig.animation_data
    if ad and (ad.action or any(not t.mute and len(t.strips) for t in ad.nla_tracks)):
        raise ValueError("Use a clean work-copy rig; existing action/NLA would conflict")
    if any(b.constraints for b in rig.pose.bones) or rig.constraints:
        raise ValueError("Existing constraints need a calibrated adapter")
    if max(abs(v-1) for v in rig.scale)>1e-5:
        raise ValueError("Apply object scale on the working copy first")


def bake_gait(rig, bindings, path, *, gait="walk", start=1, stop=121,
              stride_m=.60, clearance_m=.065, root_drop_m=.035,
              ramp=.15, bob_m=.018, tolerance_m=.008):
    """Bake planned ankle targets via existing two-bone IK.
    bindings maps each gait limb to {'end': foot bone, 'pole': local bend vector}.
    Unparented, upright, scaled rigs must initially face path heading. Sole
    height inferred from ankle rest height above ground; inspect mesh contacts.
    """
    _clean(rig)
    scene=bpy.context.scene
    if not scene.frame_start <= start < stop <= scene.frame_end:
        raise ValueError("Frames outside scene")
    if not 0 <= root_drop_m <= .15 or not 0 < tolerance_m <= .05:
        raise ValueError("Invalid rig tracking tolerances")
    scene.frame_set(start)
    bpy.context.view_layer.update()
    origin=rig.matrix_world.copy()
    if abs(path[0][0]-origin.translation.x)>1e-4 or abs(path[0][1]-origin.translation.y)>1e-4:
        raise ValueError("Path must begin at rig origin")
    from studio.motion_plan import Curve
    yaw0=Curve(path).sample(0)[2]
    q0=origin.to_quaternion()
    forward=q0@Vector((0,-1,0))
    if forward.dot(Vector((sin(yaw0),-cos(yaw0),0)))<.96:
        raise ValueError("Align rig forward with initial path")
    def support(x,y):
        return ground(scene,Vector((x,y,origin.translation.z)),.45)
    floor0=support(origin.translation.x,origin.translation.y)
    if floor0 is None:
        raise ValueError("No support under root")
    chains, offsets={},{}
    inv_heading=Quaternion((0,0,1),-yaw0)
    for side,binding in bindings.items():
        end=rig.pose.bones[binding["end"]]
        if not end.parent or not end.parent.parent or not end.parent.parent.parent:
            raise ValueError("Expected foot, lower, upper and pelvis hierarchy")
        joints=[end.parent.parent,end.parent,end]
        chain=[b.matrix.copy() for b in joints]
        p=origin@end.head
        z=support(p.x,p.y)
        if z is None or p.z<z:
            raise ValueError("Unsupported initial foot")
        offset=inv_heading@(p-origin.translation)
        offsets[side]=(offset.x,offset.y,p.z-z)
        chains[side]=(joints,chain,Vector(binding["pole"]))
    result=plan(path,offsets,gait=gait,start=start,stop=stop,stride_m=stride_m,
                clearance_m=clearance_m,ramp=ramp,bob_m=bob_m,ground=support)
    root_height=origin.translation.z-floor0
    previous={}
    rig.rotation_mode="QUATERNION"
    for row in result["frames"]:
        f=row["frame"]
        # Keep original local orientation calibration while applying heading.
        q=Quaternion((0,0,1),row["yaw"]-yaw0)@q0
        if "root" in previous and previous["root"].dot(q)<0:
            q.negate()
        previous["root"]=q.copy()
        rig.rotation_quaternion=q
        x,y,z=row["root"]
        rig.location=(x,y,z+root_height-root_drop_m)
        rig.keyframe_insert("location",frame=f)
        rig.keyframe_insert("rotation_quaternion",frame=f)
        bpy.context.view_layer.update()
        inverse=rig.matrix_world.inverted()
        for side,(joints,chain,pole) in chains.items():
            goal=inverse@Vector(row["feet"][side]["position"])
            matrices=solve(chain,goal,pole)
            parent=joints[0].parent.matrix.copy()
            for joint,mat in zip(joints,matrices):
                local=joint.bone.convert_local_to_pose(mat,joint.bone.matrix_local,
                    parent_matrix=parent,parent_matrix_local=joint.parent.bone.matrix_local,
                    invert=True)
                quat=local.to_quaternion()
                if joint.name in previous and previous[joint.name].dot(quat)<0:
                    quat.negate()
                previous[joint.name]=quat.copy()
                joint.rotation_mode="QUATERNION"
                joint.rotation_quaternion=quat
                joint.keyframe_insert("rotation_quaternion",frame=f)
                parent=mat
    samples=[]
    maximum=0.0
    for row in result["frames"]:
        scene.frame_set(row["frame"])
        bpy.context.view_layer.update()
        actual={}
        for side,(joints,_,_) in chains.items():
            p=rig.matrix_world@joints[-1].head
            error=(p-Vector(row["feet"][side]["position"])).length
            if not isfinite(error):
                raise ValueError('Nonfinite evaluated foot tracking')
            maximum=max(maximum,error)
            actual[side]={"position":list(p),"contact":row["feet"][side]["contact"]}
        samples.append({"frame":row["frame"],"root":list(rig.matrix_world.translation),"feet":actual})
    scene.frame_set(start)
    report=measure({"frames":samples,"length_m":result["length_m"],"cycles":result["cycles"]})
    report.update({"max_tracking_error_m":maximum,"samples":samples,"gait":gait})
    if maximum>tolerance_m:
        raise ValueError("Evaluated foot tracking failed: %.5f m"%maximum)
    return report


def retarget(source,target,mapping,*,start,stop,root=None,scale=1.0):
    """Bake an already-active licensed source action using explicit rest-axis map.
    Both armatures must share a calibrated armature-space orientation. Rotation
    deltas are remapped, and optional root translation is scaled explicitly.
    """
    _clean(target)
    if source==target or source.type!="ARMATURE" or not source.animation_data or not source.animation_data.action:
        raise ValueError("Source must have an active action on another rig")
    if len(mapping)<3 or len(set(mapping.values()))!=len(mapping) or scale<=0:
        raise ValueError("Need unique calibrated mappings and positive scale")
    scene=bpy.context.scene
    if not scene.frame_start<=start<=stop<=scene.frame_end:
        raise ValueError("Frames outside scene")
    pairs=[]
    for s,t in mapping.items():
        sb,tb=source.pose.bones[s],target.pose.bones[t]
        basis=tb.bone.matrix_local.to_quaternion().inverted()@sb.bone.matrix_local.to_quaternion()
        pairs.append((sb,tb,basis))
    if root is not None and root not in mapping:
        raise ValueError("Root must be a mapped source bone")
    last={}
    previous=scene.frame_current
    try:
        for f in range(start,stop+1):
            scene.frame_set(f)
            for sb,tb,basis in pairs:
                q=basis@sb.matrix_basis.to_quaternion()@basis.inverted()
                if tb.name in last and last[tb.name].dot(q)<0:
                    q.negate()
                last[tb.name]=q.copy()
                tb.rotation_mode="QUATERNION"
                tb.rotation_quaternion=q
                tb.keyframe_insert("rotation_quaternion",frame=f)
                if sb.name==root:
                    tb.location=(basis@sb.matrix_basis.translation)*scale
                    tb.keyframe_insert("location",frame=f)
    finally:
        scene.frame_set(previous)
    return {"mapped_bones":len(pairs),"frames":stop-start+1,"scale":scale}


def bake_channels(rig, rows, bone_bindings, shape_bindings=()):
    """Apply explicit additive bone channels and absolute authored facial weights.
    Bone binding: channel -> (bone_name, local_axis, degrees multiplier).
    Shape binding: (channel, mesh_object, shape_key_name). Bake on a working copy.
    Existing base pose is sampled before inserting any new keys.
    """
    scene=bpy.context.scene
    if not rows or any(b["frame"]<=a["frame"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Expected strictly ordered performance frames")
    if not scene.frame_start<=rows[0]["frame"]<=rows[-1]["frame"]<=scene.frame_end:
        raise ValueError("Frames outside scene")
    bones={}
    for channel,(name,axis,gain) in bone_bindings.items():
        v=Vector(axis)
        if v.length<1e-8:
            raise ValueError("Invalid rotation axis")
        bone=rig.pose.bones[name]
        bones.setdefault(name, (bone,[]))[1].append((channel,v.normalized(),gain))
    shapes=[]
    for channel,obj,name in shape_bindings:
        if obj.type!="MESH" or not obj.data.shape_keys or name not in obj.data.shape_keys.key_blocks:
            raise ValueError("Missing authored facial shape: "+name)
        shapes.append((channel,obj.data.shape_keys.key_blocks[name]))
    previous=scene.frame_current
    base=[]
    last={}
    try:
        for row in rows:
            scene.frame_set(row["frame"])
            base.append({n:b.matrix_basis.to_quaternion() for n,(b,_) in bones.items()})
        for row,pose in zip(rows,base):
            f=row["frame"]
            for name,(bone,bindings) in bones.items():
                q=pose[name]
                for channel,axis,gain in bindings:
                    q=q@Quaternion(axis,radians(row["channels"].get(channel,0)*gain))
                if name in last and last[name].dot(q)<0:
                    q.negate()
                last[name]=q.copy()
                bone.rotation_mode="QUATERNION"
                bone.rotation_quaternion=q
                bone.keyframe_insert("rotation_quaternion",frame=f)
            for channel,key in shapes:
                key.value=max(key.slider_min,min(key.slider_max,row["channels"].get(channel,0)))
                key.keyframe_insert("value",frame=f)
    finally:
        scene.frame_set(previous)
    return {"bones":len(bones),"shapes":len(shapes),"frames":len(rows)}
