"""Optional Blender-native cloth adapter. Run from a pristine imported base GLB,
not the baked GLB. Do not mix baked morphs and native cloth on the same panels.
No certification without a native bake and render review.
"""
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils.kdtree import KDTree
from mathutils import Vector

FABRICS={'silk':(.15,12,6,.12),'linen':(.24,24,12,.35),'wool':(.35,32,18,.65),'leather':(.55,65,40,2.5)}

def attach(objects, cache_dir, material='silk'):
    root=Path(cache_dir);pattern=json.loads((root/'pattern.json').read_text());meta=json.loads((root/'motion.json').read_text());names=meta['cloth_names'];objects=list(objects);meshes={o.name:o for o in objects if o.type=='MESH'}
    # Names must be unique and preserved by import; fail rather than bind to a guessed object.
    missing=set(names)-meshes.keys()
    if missing:raise RuntimeError(f'Missing cloth objects: {sorted(missing)}')
    mass,tension,shear,bend=FABRICS[material];bpy.context.view_layer.update();added=[]
    with np.load(root/'cloth_cache.npz',allow_pickle=False) as cache:
        for k in names:
            obj=meshes[k];rest=cache[k][0];nz,na=pattern[k]['grid'];pin=rest.reshape(nz,na,3)[-1];tree=KDTree(len(pin))
            for i,v in enumerate(pin):tree.insert(Vector(v),i)
            tree.balance();pinned=[v.index for v in obj.data.vertices if tree.find(obj.matrix_world@v.co)[2]<.002]
            if len(pinned)<na:raise RuntimeError(f'Pin map does not match imported coordinates: {k}')
            if obj.data.shape_keys and any(abs(kb.value)>1e-6 for kb in obj.data.shape_keys.key_blocks[1:]):raise RuntimeError(f'Active morphs on {k}; use base GLB and a body-only action')
            if obj.data.shape_keys and obj.data.shape_keys.animation_data:obj.data.shape_keys.animation_data_clear()
            group=obj.vertex_groups.new(name='Persona_ClothPins');group.add(pinned,1.,'REPLACE');mod=obj.modifiers.new('PersonaNativeCloth','CLOTH');s=mod.settings;s.quality=12;s.mass=mass;s.tension_stiffness=tension;s.compression_stiffness=tension;s.shear_stiffness=shear;s.bending_stiffness=bend;s.vertex_group_mass=group.name;mod.collision_settings.use_collision=True;mod.collision_settings.distance_min=.005;mod.collision_settings.use_self_collision=True;mod.collision_settings.self_distance_min=.004;mod.collision_settings.collision_quality=4;added.append(k)
    colliders=[]
    for k,o in meshes.items():
        if k in names:continue
        if k.startswith(('trouser_','boot_','body_core','bodice_under_','sleeve_')):
            o.modifiers.new('PersonaBodyCollision','COLLISION');colliders.append(k)
    return {'panels':added,'colliders':colliders,'native_bake_required':True,'inter_layer_collision_qualified':False}
