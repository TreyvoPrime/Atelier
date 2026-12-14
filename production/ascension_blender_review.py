"""Local working-copy Blender camera and rig review; never saves or uploads a stage."""
import argparse
import json
from pathlib import Path
import bpy
from studio.ascension_blender import review_cameras, qualify_character


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--blend',required=True);p.add_argument('--out',required=True)
    p.add_argument('--frame',type=int,required=True);p.add_argument('--subject',action='append',required=True)
    p.add_argument('--obstacle',action='append',default=[]);p.add_argument('--count',type=int,default=2)
    p.add_argument('--width',type=int,default=384);p.add_argument('--scale',choices=('wide','medium','close'),default='medium')
    p.add_argument('--rig');p.add_argument('--bindings')
    a=p.parse_args()
    path=Path(a.blend).resolve(strict=True)
    if path.suffix.lower()!='.blend' or not path.is_file():p.error('Choose a local working-copy blend')
    if bool(a.rig)!=bool(a.bindings):p.error('Rig review requires both --rig and --bindings')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    result=review_cameras(scene,a.subject,a.obstacle,a.out,frame=a.frame,count=a.count,width=a.width,scale=a.scale)
    if a.rig:
        b=json.loads(Path(a.bindings).read_text(encoding='utf-8'))
        q=qualify_character(scene.objects[a.rig],b['limbs'],required_shapes=b.get('required_shapes',[]))
        (Path(a.out)/'character-qualification.json').write_text(json.dumps(q,indent=2),encoding='utf-8')
    print(json.dumps({'rendered':result['rendered'],'output':a.out,'saved_source':False}))


if __name__=='__main__':main()
