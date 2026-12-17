"""Prepare an inactive Render Bridge V5 source candidate from an actual packed stage.
Run from the development branch; no active channel is modified.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from cinematography.arts_blender import hashfile
from cinematography.arts_unity import require

BUILDER = '''import argparse, json, sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import bpy
from cinematography.arts_blender import bake, hashfile
p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]); a.out.mkdir(parents=True,exist_ok=False)
spec=json.loads((root/'spec.json').read_text(encoding='utf8'))
stage=root/'stage.blend'
if hashfile(stage)!=spec['stage_sha256']: raise ValueError('stage hash mismatch')
bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False)
if bpy.data.libraries or any(i.source=='FILE' and not i.packed_file for i in bpy.data.images):
    raise ValueError('stage is not self-contained')
report=bake(bpy.context.scene,spec['plan'],spec['arts'],spec['bindings'])
report['source_sha256']=spec['stage_sha256']; report['visual_status']='not_rendered'
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'scene.blend'))
(a.out/'qualification.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf8')
'''

def prepare(repo,stage,spec,out):
    require(stage.suffix=='.blend' and stage.is_file(),'existing packed stage required')
    require(not out.exists() and out.suffix=='.zip','fresh source zip required')
    config=json.loads(spec.read_text(encoding='utf8'))
    require(hashfile(stage)==config['stage_sha256'],'stage hash mismatch')
    modules=['cinematography/arts_unity.py','cinematography/arts_blender.py','studio/direction.py']
    require(all((repo/m).is_file() for m in modules),'run from complete Atelier checkout')
    try:
        with ZipFile(out,'x',ZIP_DEFLATED) as z:
            for m in modules: z.write(repo/m,m)
            z.write(stage,'stage.blend'); z.write(spec,'spec.json'); z.writestr('build_scene.py',BUILDER)
        require(out.stat().st_size<=104857600,'source exceeds Render Bridge 100 MiB limit')
        with ZipFile(out) as z: require(z.testzip() is None,'zip integrity failure')
    except Exception:
        if out.exists(): out.unlink()
        raise
    receipt={'status':'candidate_not_activated','builder':'atelier-python-v1','bundle':{'bytes':out.stat().st_size,'sha256':hashfile(out)},'native_build':'not_executed'}
    return receipt

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path.cwd())
    for k in ('stage','spec','out'): p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args(); print(json.dumps(prepare(a.repo,a.stage,a.spec,a.out),indent=2))
