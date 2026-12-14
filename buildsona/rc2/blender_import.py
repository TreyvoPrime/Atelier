"""Atelier Blender 4.5 adapter. Run on a production workstation; untested in chat.
blender -b --factory-startup --python-exit-code 1 --python blender_import.py -- --asset assets/radawn_district.glb --output buildsona_district.blend
"""
import argparse,sys
from pathlib import Path
import bpy
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--output',required=True);p.add_argument('--append',action='store_true');a=p.parse_args(argv)
source=Path(a.asset).resolve();target=Path(a.output).resolve()
if not source.is_file() or source.suffix.lower()!='.glb':raise ValueError('Expected a local .glb asset')
if not a.append:bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.0
before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(source));created=set(bpy.data.objects)-before
if not any(o.type=='MESH' for o in created):raise RuntimeError('No mesh objects imported')
col=bpy.data.collections.new('Buildsona_'+source.stem);scene.collection.children.link(col)
for o in created:
 for parent in list(o.users_collection):parent.objects.unlink(o)
 col.objects.link(o)
col.asset_mark();col.asset_data.description='Buildsona V7 RC2 | meters | '+source.name
scene.render.engine='BLENDER_EEVEE';target.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(target));print('BUILDSONA_IMPORTED',len(created),target)
