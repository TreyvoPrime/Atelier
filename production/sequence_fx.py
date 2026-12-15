"""Bake inexpensive decorative sequence FX into a new trusted stage copy."""
import argparse
import json
from math import cos, sin, pi
from pathlib import Path
from studio.sequence_fx import compile_cues
from studio.accelerator_v3 import file_hash, digest


def geometry(kind, width):
    if kind == 'canopy':
        from studio.reserve_rc import canopy_geometry
        return canopy_geometry(width)
    if kind == 'glimmers':
        return [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)], [
            (0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]
    # Annular strip or partial decorative arc. No simulated fluid or particles.
    count = 48; vertices = []; faces = []
    for i in range(count+1):
        u=i/count
        angle=2*pi*u if kind!='ribbon' else 1.5*pi*u
        for r in (1-width,1):
            x,y=r*cos(angle),r*sin(angle)
            vertices.append((x,0,y) if kind=='halo' else (x,y,.16*sin(pi*u) if kind=='ribbon' else 0))
    for i in range(count):
        j=2*i; faces.append((j,j+1,j+3,j+2))
    return vertices,faces


def bake(stage, expected, recipe, out, approval=None):
    compiled=compile_cues(recipe)
    stage=Path(stage).resolve(strict=True); out=Path(out).resolve()
    if file_hash(stage)!=expected: raise ValueError('Source hash mismatch')
    if out.exists(): raise FileExistsError(out)
    identity=digest({'source':expected,'recipe':recipe,'compiled':compiled})
    if approval is None:
        return {'approval_digest':identity,'objects':len(compiled['objects']),
                'keyframe_samples':compiled['keys_budget_used'],'world_labels':compiled['worlds'],
                'paid_api_calls':0,'status':'plan_only'}
    if approval!=identity: raise ValueError('Review exact cue plan before baking')
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    if scene.frame_start!=1 or scene.frame_end!=compiled['end'] or scene.render.fps!=compiled['fps'] or scene.render.fps_base!=1:
        raise ValueError('Source timeline does not match cue recipe')
    if scene.render.engine!='BLENDER_EEVEE_NEXT' or bpy.data.libraries:
        raise ValueError('Use local EEVEE stage without linked libraries')
    from production.accelerator_v3 import external_files
    external_files(bpy, ())
    if bpy.data.collections.get('Atelier Sequence FX'):
        raise ValueError('FX already baked; use original stage')
    if 'director_plan' in scene:
        from studio.direction import shot_ranges
        actual=[(s['id'],a,b) for s,a,b in shot_ranges(json.loads(scene['director_plan']))]
        expected_ranges=[(s['id'],s['start'],s['end']) for s in recipe['shots']]
        if actual!=expected_ranges: raise ValueError('Shot boundaries differ from director plan')
    col=bpy.data.collections.new('Atelier Sequence FX'); scene.collection.children.link(col)
    meshes={}
    for cue in compiled['objects']:
        kind=cue['kind']; key=(kind,cue['width_ratio'])
        if key not in meshes:
            mesh=bpy.data.meshes.new('SequenceFX '+kind)
            verts,faces=geometry(*key); mesh.from_pydata(verts,[],faces); mesh.update()
            meshes[key]=mesh
        mesh=meshes[key]
        obj=bpy.data.objects.new('FX '+cue['id'],mesh); col.objects.link(obj)
        obj['atelier_effect_family']=kind; obj['atelier_skip_cam_check']=True
        # Individual emission material allows a gentle envelope, not a strobe.
        mat=bpy.data.materials.new('FX '+cue['id']); mat.use_nodes=True
        mat['atelier_skip_stylize']=True
        nodes=mat.node_tree.nodes; nodes.clear()
        output=nodes.new('ShaderNodeOutputMaterial'); em=nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value=(*cue['color'],1)
        mat.node_tree.links.new(em.outputs[0],output.inputs['Surface'])
        if not mesh.materials: mesh.materials.append(mat)
        obj.material_slots[0].link='OBJECT'; obj.material_slots[0].material=mat
        for f,hidden in [(cue['start']-1,True),(cue['start'],False),(cue['end'],False),(cue['end']+1,True)]:
            obj.hide_render=hidden; obj.keyframe_insert(data_path='hide_render',frame=f)
            obj.hide_viewport=hidden; obj.keyframe_insert(data_path='hide_viewport',frame=f)
        for row in cue['frames']:
            f=row['frame']; obj.location=row['position']; obj.scale=row['scale']
            obj.keyframe_insert(data_path='location',frame=f)
            obj.keyframe_insert(data_path='scale',frame=f)
            u=(f-cue['start'])/(cue['end']-cue['start'])
            em.inputs['Strength'].default_value=cue['strength']*sin(pi*u)**2
            em.inputs['Strength'].keyframe_insert(data_path='default_value',frame=f)
    scene.frame_set(1); bpy.context.view_layer.update()
    if file_hash(stage)!=expected: raise ValueError('Source changed')
    out.mkdir(parents=True,exist_ok=False); candidate=out/'candidate.blend'
    try:
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(candidate),copy=True,relative_remap=True,compress=True):
            raise RuntimeError('Save failed')
        if file_hash(stage)!=expected: raise ValueError('Source changed')
        result={'status':'candidate_review_required','source_sha256':expected,'candidate_sha256':file_hash(candidate),
                'approval_digest':identity,'objects':len(compiled['objects']),'world_labels':compiled['worlds'],
                'paid_api_calls':0,'delivery_approved':False}
        (out/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        return result
    except Exception:
        candidate.unlink(missing_ok=True)
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path); p.add_argument('--expected',required=True)
    p.add_argument('--recipe',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--approve')
    a=p.parse_args()
    print(json.dumps(bake(a.stage,a.expected.lower(),json.loads(a.recipe.read_text(encoding='utf8')),a.out,a.approve),indent=2))


if __name__=='__main__': main()
