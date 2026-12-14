"""Native Forge assembly for the experimental exterior civic ensemble."""
from math import radians
from forge.monumental_composition import compose,column,supported_arch,bearing_margin,mesh_audit


def build_ensemble(lot,collection,*,quality='production'):
    import bpy
    from mathutils import Vector
    from forge.engine import ArchitectureForge
    from forge.styles import build_archetype_spec
    from forge.urban_grammar import transform
    design=compose(lot)
    names=['Forge | '+m['id'] for m in design['masses']]
    if any(bpy.data.collections.get(n) for n in names) or bpy.data.objects.get('Ensemble_'+lot['id']):
        raise ValueError('Existing landmark; use a new working scene')
    old_objects=set(bpy.data.objects); old_collections=set(bpy.data.collections)
    try:
        anchor=bpy.data.objects.new('Ensemble_'+lot['id'],None)
        collection.objects.link(anchor)
        validation=[]; stone=None
        for m in design['masses']:
            base=build_archetype_spec('government',wealth='royal',building_id=m['id'],name=m['id'])
            s=base.clone({'identity':{'art_direction':'cinematic_anime'},
                'dimensions':{'width':m['width'],'length':m['depth'],'floor_count':len(m['floors']),
                    'floor_heights':m['floors'],'roof_height':m['roof_height'],'orientation_deg':0.},
                'architecture':{'footprint':'rectangular','roof_type':m['roof'],'roof_geometry':'profiled',
                    'roof_overhang':.18,'columns':False,'tower':None,'balconies':[],
                    'foundation_type':'stone_base','stairs':{'enabled':False,'exterior':False},
                    'doors':[{'wall':0,'offset':0,'width':1.6,'height':2.6,'porch':False,'steps':True}],
                    'windows':{'width':1.15,'height':1.85,'spacing':2.4,'layout':'rhythmic'},
                    'details':{'chimney':False,'beams':False,'braces':False,'cornices':True}}})
            engine=ArchitectureForge(scene=bpy.context.scene)
            result=engine.generate(s,terrain={'base_z':design['plinth'][2]},origin=(0,0),quality=quality)
            if not result['validation']['passed']: raise ValueError('Native mass validation failed: '+m['id'])
            validation.append({'id':m['id'],'validation':result['validation']})
            col=bpy.data.collections[result['collection']]
            parent=bpy.data.objects.new('Mass_'+m['id'],None); col.objects.link(parent)
            for obj in list(col.all_objects):
                if obj!=parent and obj.parent is None:
                    obj.parent=parent; obj.matrix_parent_inverse.identity()
            parent.parent=anchor; parent.location=(*m['center'],0.)
            collection.children.link(col)
            if col.name in bpy.context.scene.collection.children: bpy.context.scene.collection.children.unlink(col)
            if stone is None: stone=engine.materials['foundation']
        def mesh(name,verts,faces,position):
            report=mesh_audit(verts,faces)
            if not report['closed'] or not report['oriented'] or report['volume']<=0:
                raise ValueError('Invalid architectural component: '+name)
            data=bpy.data.meshes.new(name); data.from_pydata(verts,[],faces); data.update()
            obj=bpy.data.objects.new(name,data); collection.objects.link(obj)
            data.materials.append(stone); obj.parent=anchor; obj.location=position
            obj['atelier_forge_role']='landmark_component'
            return obj
        w,d,h=design['plinth']
        verts=[(x,y,z) for z in (0,h) for x,y in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]
        mesh(lot['id']+'/plinth',verts,[[3,2,1,0],[4,5,6,7]]+[[i,(i+1)%4,(i+1)%4+4,i+4] for i in range(4)],(0,0,0))
        for g in design['galleries']:
            x,y=g['center']; span=g['span']; thick=g['thickness']; spring=g['spring']
            for side in (-1,1):
                v,f=column(spring,g['column_radius'])
                mesh(g['id']+'/column'+str(side),v,f,(x+side*(span/2+thick/2),y,h))
            if bearing_margin(g)<=0: raise ValueError('Arch foot exceeds capital')
            v,f=supported_arch(span,g['rise'],thick,g['depth'])
            mesh(g['id']+'/arch',v,f,(x,y,h+spring))
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        for obj in anchor.children_recursive:
            if obj.type!='MESH': continue
            ev=obj.evaluated_get(graph)
            for corner in ev.bound_box:
                p=ev.matrix_world@Vector(corner)
                if abs(p.x)>w/2+lot['projection_m'] or abs(p.y)>d/2+lot['projection_m']:
                    raise ValueError('Landmark envelope exceeded: '+obj.name)
        anchor.location=(lot['x'],lot['y'],0.); anchor.rotation_euler.z=radians(lot['yaw_deg'])
        bpy.context.view_layer.update()
        return {'id':lot['id'],'anchor':anchor,'validation':{'passed':True,'masses':validation,'scope':design['scope']}}
    except Exception:
        for obj in list(bpy.data.objects):
            if obj not in old_objects: bpy.data.objects.remove(obj,do_unlink=True)
        for col in list(bpy.data.collections):
            if col not in old_collections: bpy.data.collections.remove(col)
        raise
