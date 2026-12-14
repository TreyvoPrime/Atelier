"""Local private-stage motion audit and optional rendered playback.
This command never uploads, saves over the source blend, or uses a paid API.
"""
import argparse
import json
from math import isfinite
from pathlib import Path
import shutil
import subprocess
import bpy
from mathutils import Vector
from studio.performance_review import inspect_sequence, plant_drift
from studio.integration import foot_bones, contact_report


def audit(blend, rig_name, output, start, stop, *, render=False, scale=30, stance_file=None):
    blend=Path(blend).resolve()
    output=Path(output).resolve()
    if not blend.is_file() or blend.suffix.lower()!=".blend":
        raise ValueError("Choose an existing approved working-copy blend")
    if not 1<=stop-start+1<=240 or not 10<=scale<=100:
        raise ValueError("Review 1-240 frames at 10-100 percent resolution")
    if render and not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required for the optional video")
    output.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    if not scene.frame_start<=start<=stop<=scene.frame_end:
        raise ValueError("Frames outside the saved scene timeline")
    rig=scene.objects.get(rig_name)
    if rig is None or rig.type!="ARMATURE":
        raise ValueError("Specify the actual armature object name")
    if render and not scene.camera:
        raise ValueError("Scene needs an active camera")
    feet=foot_bones(rig)
    meshes=[o for o in scene.objects if o.type=="MESH" and o.find_armature()==rig and not o.hide_render]
    if not meshes:
        raise ValueError("No visible skinned meshes bound to the selected rig")
    intervals=[]
    if stance_file:
        intervals=json.loads(Path(stance_file).read_text(encoding="utf-8"))
        if any(len(r)!=3 or r[0] not in rig.pose.bones or not start<=r[1]<=r[2]<=stop for r in intervals):
            raise ValueError("Stance intervals must be [bone,start,end] inside review")
    frames=[]
    for f in range(start,stop+1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        bounds={}
        for obj in meshes:
            ev=obj.evaluated_get(graph)
            box=[ev.matrix_world@Vector(p) for p in ev.bound_box]
            coords=[v for p in box for v in p]
            if not all(isfinite(v) for v in coords):
                raise ValueError("Nonfinite evaluated bounds")
            bounds[obj.name]=[[min(p[i] for p in box),max(p[i] for p in box)] for i in range(3)]
        samples={"frame":f,"root":list(rig.matrix_world.translation),
                 "ankles":{s:list(rig.matrix_world@b.head) for s,b in feet.items()},
                 "mesh_bounds":bounds}
        if feet and any(a<=f<=b for _,a,b in intervals):
            # A raised swing foot may legitimately show a gap; do not
            # automatically label every nonzero gap a defect.
            samples["contact_probe"]=contact_report(scene,rig,.02)
        frames.append(samples)
    report={"scope":"local skinned rig; bounds and selected stance intervals only",
            "rig":rig.name,"mesh_count":len(meshes),"frames":frames,
            "stance_drift":plant_drift(scene,rig,intervals) if intervals else [],
            "limits":["No exhaustive collision or deformation detector",
                      "Human visual review required; no artistic approval inferred"]}
    if render:
        folder=output/"frames"
        folder.mkdir()
        scene.render.resolution_percentage=scale
        scene.render.image_settings.file_format="PNG"
        scene.render.use_file_extension=True
        paths=[]
        for i,f in enumerate(range(start,stop+1),1):
            scene.frame_set(f)
            path=folder/f"{i:05d}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            paths.append(path)
        from PIL import Image
        with Image.open(paths[0]) as im:
            dimensions=im.size
        report["sequence"]=inspect_sequence(paths,dimensions)
        video=output/"motion-review.mp4"
        fps=scene.render.fps/scene.render.fps_base
        subprocess.run(["ffmpeg","-v","error","-n","-framerate",str(fps),
            "-i",str(folder/"%05d.png"),"-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(video)],
            check=True,timeout=180)
        report["video"]=video.name
    (output/"visual-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("Local review:",output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blend",required=True)
    p.add_argument("--rig",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--start",type=int,required=True)
    p.add_argument("--stop",type=int,required=True)
    p.add_argument("--scale",type=int,default=30)
    p.add_argument("--stance-file")
    p.add_argument("--render",action="store_true")
    a=p.parse_args()
    audit(a.blend,a.rig,a.output,a.start,a.stop,render=a.render,scale=a.scale,stance_file=a.stance_file)
