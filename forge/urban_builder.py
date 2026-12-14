"""Opt-in native Architecture Forge adapter for constrained ward plans.

Use a fresh working scene. This creates real Forge geometry and preserves
legacy modular and approved district paths. It does not save or render.
"""
from math import isfinite,radians,sqrt

from forge.urban_grammar import audit,spec_overrides,terrain_samples,transform


class LocalTerrain:
    """World height function projected into a building's rotated local frame."""
    terrain_id='urban-local-frame'
    def __init__(self,lot,sampler):
        self.lot=lot; self.sampler=sampler
    def sample(self,x,y):
        p=transform((self.lot['x'],self.lot['y']),self.lot['yaw_deg'],x,y)
        z=self.sampler(*p)
        if type(z) not in (int,float) or not isfinite(z):
            raise ValueError('Missing terrain support')
        return float(z)
    def normal(self,x,y):
        e=.1
        a=(self.sample(x+e,y)-self.sample(x-e,y))/(2*e)
        b=(self.sample(x,y+e)-self.sample(x,y-e))/(2*e)
        n=sqrt(a*a+b*b+1)
        return (-a/n,-b/n,1/n)


def make_spec(lot):
    from forge.styles import build_archetype_spec
    base=build_archetype_spec(lot['archetype'],wealth=lot['wealth'],age=lot['age'],
                              seed=lot['seed'],name=lot['id'],building_id=lot['id'])
    changes=spec_overrides(lot)
    changes['architecture']['windows']['layout']='rhythmic'
    changes['architecture']['roof_geometry']='profiled'
    changes['identity']={'art_direction':'cinematic_anime'}
    # Retain existing style material definitions and choose explicit PBR families.
    changes['visual']={'materials':{'wall':{'pbr_family':lot['wall_style'],
          'name':'UrbanBrick' if lot['wall_style']=='brick' else 'UrbanPlaster'},
          'roof':{'pbr_family':'ceramic','name':'RoofTiles'}}}
    profile=lot.get('environment_profile')
    if profile:
        changes['architecture']['details']['density']=profile['ornament']
        from forge.environment_detail import weather_palette
        changes['architecture']['details']['masonry_courses']=lot['wall_style']=='brick'
        weather=[]
        for key,color in profile['palette'].items():
            state=weather_palette(color,age=lot['age'],exposure=profile.get('exposure',.5),
                                  maintenance={'humble':.25,'modest':.55,'prosperous':.85}[lot['wealth']],
                                  seed=lot['seed'])
            changes['visual']['materials'].setdefault(key,{})['color']=state['color']
            weather.append(state['wear'])
        if weather: changes['visual']['weathering']=max(weather)
        changes['identity']['dependencies']=[profile['revision']]
    if lot.get('surface_memory'):
        changes['visual']['surface_memory']={**lot['surface_memory'],'building_yaw':lot['yaw_deg']}
    return base.clone(changes)


def instantiate_ward(collection,plan,*,height_sampler=None,quality='preview',max_buildings=None,quality_by_lot=None):
    import bpy
    from mathutils import Vector
    from forge.engine import ArchitectureForge
    if plan.get('layout_version')!=2 or not audit(plan)['passed']:
        raise ValueError('Ward requires a valid v2 plan')
    if max_buildings is not None and (type(max_buildings) is not int or max_buildings<1):
        raise ValueError('Invalid building budget')
    lots=plan['buildings'][:max_buildings]
    if not lots: raise ValueError('No qualified parcels')
    specs=[]
    for lot in lots:
        prefix='Forge | '+lot['id']
        if any(c.name==prefix or c.name.startswith(prefix+' | ') for c in bpy.data.collections):
            raise ValueError('Existing building collection: '+prefix)
        if bpy.data.objects.get('WardAnchor_'+lot['id']):
            raise ValueError('Existing building anchor: '+lot['id'])
        sampler=height_sampler or (lambda x,y,z=lot['z']:z)
        support=terrain_samples(lot,sampler)
        if support['relief_m']>plan['max_relief_m']:
            raise ValueError('Terrain no longer qualifies: '+lot['id'])
        tier=(quality_by_lot or {}).get(lot['id'],quality)
        if tier not in ('blockout','preview','production','cinematic'): raise ValueError('Invalid quality tier')
        specs.append((lot,make_spec(lot),LocalTerrain(lot,sampler),tier))
    old_objects=set(bpy.data.objects); old_collections=set(bpy.data.collections)
    built=[]
    try:
        for lot,spec,terrain,tier in specs:
            # Existing Forge validates geometry in building-local coordinates.
            result=ArchitectureForge(scene=bpy.context.scene).generate(
                spec,terrain=terrain,origin=(0.,0.),quality=tier,note='urban_v2')
            if not result['validation']['passed']:
                raise ValueError('Native Forge validation failed for '+lot['id']+': '+str(result['validation'])[:1200])
            col=bpy.data.collections[result['collection']]
            bpy.context.view_layer.update()
            graph=bpy.context.evaluated_depsgraph_get()
            # Enforce reservation on actual evaluated local geometry, not merely
            # planned wall dimensions. AABB corner check is conservative.
            for obj in col.all_objects:
                if obj.type!='MESH' or obj.hide_render: continue
                ev=obj.evaluated_get(graph)
                for corner in ev.bound_box:
                    p=ev.matrix_world@Vector(corner)
                    if abs(p.x)>lot['width_m']/2+lot['projection_m']+.001 or abs(p.y)>lot['depth_m']/2+lot['projection_m']+.001:
                        raise ValueError('Generated geometry exceeds reserved envelope: '+lot['id']+' / '+obj.name)
            anchor=bpy.data.objects.new('WardAnchor_'+lot['id'],None)
            col.objects.link(anchor)
            for obj in list(col.all_objects):
                if obj!=anchor and obj.parent is None:
                    obj.parent=anchor
                    obj.matrix_parent_inverse.identity()
            anchor.location=(lot['x'],lot['y'],0.)
            anchor.rotation_euler.z=radians(lot['yaw_deg'])
            anchor['atelier_urban_lot_id']=lot['id']
            anchor['atelier_roof_family']=lot['roof_type']
            anchor['atelier_building_spec_digest']=spec.digest()
            collection.children.link(col)
            if col.name in bpy.context.scene.collection.children:
                bpy.context.scene.collection.children.unlink(col)
            built.append({'id':lot['id'],'anchor':anchor,'validation':result['validation'],
                          'roof_type':lot['roof_type'],'quality':tier,'collection':col.name})
        bpy.context.view_layer.update()
        return built
    except Exception:
        # Only remove objects/collections created during this synchronous build.
        for obj in list(bpy.data.objects):
            if obj not in old_objects: bpy.data.objects.remove(obj,do_unlink=True)
        for col in list(bpy.data.collections):
            if col not in old_collections: bpy.data.collections.remove(col)
        raise
