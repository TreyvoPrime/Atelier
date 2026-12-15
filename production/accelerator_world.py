"""Compile or reopen a reusable Genesis IV world snapshot, not a delivery stage."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import time
from studio.accelerator_intelligence import digest,file_hash,world_key,verify_world


def compile_world(spec, cache, dependencies=()):
    import bpy
    from production.environment_v4_review import planning,native
    root=Path(__file__).resolve().parents[1]
    sources={str(p.relative_to(root)):file_hash(p) for name in ('forge','terrain','studio','engine','production','director','cinematography','materials','lighting','geometry','rigging','storyforge')
             for p in sorted((root/name).rglob('*')) if p.is_file() and p.suffix in ('.py','.json')}
    deps={str(Path(p).resolve()):file_hash(p) for p in dependencies}
    key=world_key(spec,digest(sources),bpy.app.version_string,deps)
    cache=Path(cache).resolve(); cache.mkdir(parents=True,exist_ok=True); dest=cache/key
    start=time.monotonic()
    if dest.exists(): return {**verify_world(dest,key),'cache_hit':True,'seconds':time.monotonic()-start,'folder':str(dest)}
    plan,report=planning(spec)
    if not report['audit']['passed'] or not 1<=plan['building_count']<=96 or len(plan['landmarks'])>4:
        raise ValueError('World failed audit or exceeds native budget')
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        work=Path(tmp)/'world'; work.mkdir()
        (work/'plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
        evidence=native(plan,work,'fixed',False,0.)
        if bpy.data.libraries: raise ValueError('Linked libraries not supported in reusable snapshots')
        bpy.ops.file.pack_all()
        for img in bpy.data.images:
            if img.source in ('MOVIE','SEQUENCE','TILED') or (img.source=='FILE' and not img.packed_file):
                raise ValueError('Unpacked or unsupported image: '+img.name)
        bpy.ops.wm.save_as_mainfile(filepath=str(work/'city.blend'),compress=True)
        backup=work/'city.blend1'
        if backup.exists(): backup.unlink()
        record={'key':key,'stage_sha256':file_hash(work/'city.blend'),'plan_sha256':file_hash(work/'plan.json'),
                'native_buildings':evidence['native_buildings'],'build_seconds':time.monotonic()-start,
                'state':'unapproved_world_snapshot','dependencies':deps,'scope':'Fixed canonical world; change cameras on a working copy, not the cache.'}
        (work/'world.json').write_text(json.dumps(record,indent=2),encoding='utf8')
        if dest.exists(): raise FileExistsError(dest)
        work.rename(dest)
    return {**verify_world(dest,key),'cache_hit':False,'seconds':time.monotonic()-start,'folder':str(dest)}


def checkout(cache,key,output):
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key): raise ValueError('Invalid world key')
    folder=Path(cache).resolve()/key; verify_world(folder,key)
    output=Path(output)
    if output.resolve().is_relative_to(Path(cache).resolve()): raise ValueError('Checkout outside immutable cache')
    if output.suffix.lower()!='.blend': raise ValueError('Expected a .blend working file')
    with (folder/'city.blend').open('rb') as source, output.open('xb') as dest: shutil.copyfileobj(source,dest)
    return {'working_stage':str(output),'key':key,'state':'unapproved_working_copy'}


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('compile'); a.add_argument('spec',type=Path); a.add_argument('cache',type=Path); a.add_argument('--dependency',action='append',default=[])
    a=s.add_parser('checkout'); a.add_argument('cache',type=Path); a.add_argument('key'); a.add_argument('output',type=Path)
    a=p.parse_args()
    result=compile_world(json.loads(a.spec.read_text(encoding='utf8')),a.cache,a.dependency) if a.command=='compile' else checkout(a.cache,a.key,a.output)
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
