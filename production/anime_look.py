"""Matched still A/B on a pinned working stage; does not save or approve source media."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from studio.anime_look import validate_recipe,shader


def hash_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def apply(scene,recipe):
    import bpy
    if scene.render.engine!='BLENDER_EEVEE_NEXT': raise ValueError('Anime look requires Eevee Next')
    bindings=[]
    for row in recipe['bindings']:
        obj=scene.objects.get(row['object']); i=row['slot']
        if obj is None or obj.type!='MESH' or i>=len(obj.material_slots): raise ValueError('Missing mesh or slot')
        slot=obj.material_slots[i]; mat=slot.material
        if mat is None or mat.name!=row['material'] or not mat.use_nodes: raise ValueError('Source material mismatch')
        if 'face' in row and obj.data.uv_layers.get(row['face']['uv']) is None: raise ValueError('Face UV missing')
        bindings.append((slot,mat,row))
    for slot,mat,row in bindings:
        copy=mat.copy(); shader(copy,row['role'],row.get('face')); slot.link='OBJECT'; slot.material=copy
    if recipe.get('outline'):
        cfg=recipe['outline']; layer=bpy.context.view_layer
        if scene.render.use_freestyle: raise ValueError('Existing Freestyle setup: review manually, no replacement')
        objects=[scene.objects.get(n) for n in cfg['objects']]
        if any(o is None or o.type!='MESH' for o in objects): raise ValueError('Invalid outline mesh')
        col=bpy.data.collections.new('Atelier Anime Outline Subjects'); scene.collection.children.link(col)
        for o in objects: col.objects.link(o)
        scene.render.use_freestyle=True; scene.render.line_thickness_mode='ABSOLUTE'; scene.render.line_thickness=1.; layer.use_freestyle=True
        sets=layer.freestyle_settings.linesets
        for ls in list(sets): sets.remove(ls)
        ls=sets.new('Visible hero contours'); ls.select_by_collection=True; ls.collection=col; ls.select_by_visibility=True; ls.visibility='VISIBLE'; ls.select_by_edge_types=True
        for name in ('silhouette','border','crease','ridge_valley','suggestive_contour','material_boundary','edge_mark','contour','external_contour'):
            setattr(ls,'select_'+name,name in ('silhouette','external_contour'))
        ls.linestyle.color=(.045,.035,.055); ls.linestyle.thickness=cfg['pixels']; ls.linestyle.alpha=.90
    return len(bindings)


def compare(stage,recipe,output,frames,extension=None):
    import bpy
    from PIL import Image,ImageDraw
    stage=Path(stage).resolve(strict=True); output=Path(output).resolve(); validate_recipe(recipe)
    if hash_file(stage)!=recipe['stage_sha256']: raise ValueError('Stage revision changed')
    if not 1<=len(frames)<=12 or len(set(frames))!=len(frames): raise ValueError('Choose 1..12 distinct review frames')
    output.mkdir(parents=True,exist_ok=False); report=[]
    for variant in ('baseline','anime'):
        bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False); scene=bpy.context.scene
        if scene.render.engine!='BLENDER_EEVEE_NEXT' or scene.render.use_multiview or scene.render.use_border or scene.render.image_settings.color_depth!='8': raise ValueError('Expected Eevee 8-bit full-frame single-view stage')
        if any(not scene.frame_start<=f<=scene.frame_end for f in frames): raise ValueError('Frame outside stage')
        if variant=='anime':
            apply(scene,recipe)
            if extension is not None: extension.prepare(scene)
        scene.render.image_settings.file_format='PNG'; scene.render.use_file_extension=True
        for f in frames:
            scene.frame_set(f)
            if scene.camera is None: raise ValueError('No active camera')
            extra=extension.frame(scene,f) if variant=='anime' and extension is not None else {}
            path=output/f'{variant}-{f:06}.png'; scene.render.filepath=str(path); t=time.monotonic(); bpy.ops.render.render(write_still=True)
            elapsed=time.monotonic()-t
            with Image.open(path) as im: size=im.size; im.verify()
            report.append({'variant':variant,'frame':f,'camera':scene.camera.name,'size':size,'seconds':elapsed,'sha256':hash_file(path),'extension':extra})
    for f in frames:
        a,b=[r for r in report if r['frame']==f]
        if a['size']!=b['size'] or a['camera']!=b['camera']: raise ValueError('A/B raster or camera mismatch')
        with Image.open(output/f'baseline-{f:06}.png') as left, Image.open(output/f'anime-{f:06}.png') as right:
            w,h=left.size; board=Image.new('RGB',(w*2,h+30),(24,24,28)); board.paste(left.convert('RGB'),(0,30)); board.paste(right.convert('RGB'),(w,30)); d=ImageDraw.Draw(board); d.text((10,8),'BASELINE',fill='white'); d.text((w+10,8),'ANIME CANDIDATE',fill='white'); board.save(output/f'compare-{f:06}.png')
    result={'state':'unapproved_look_review','source_sha256':recipe['stage_sha256'],'renders':report,'limitations':['Static authored face light yaw; separate recipes for different lighting/head orientations','Manual visual review at delivery raster required','Outline performance and alpha edges require testing'],'delivery_approved':False}
    if extension is not None: result['extension']=extension.report
    (output/'review.json').write_text(json.dumps(result,indent=2),encoding='utf8'); return result


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('stage',type=Path); p.add_argument('recipe',type=Path); p.add_argument('output',type=Path); p.add_argument('frames',type=int,nargs='+'); a=p.parse_args()
    print(json.dumps(compare(a.stage,json.loads(a.recipe.read_text(encoding='utf8')),a.output,a.frames),indent=2))

if __name__=='__main__': main()
