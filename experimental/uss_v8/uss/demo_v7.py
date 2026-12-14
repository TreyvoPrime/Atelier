"""Reproduce V7 using explicitly synthetic GLBs in the audited native layout format."""
import argparse, copy, json, math, time
from pathlib import Path
import numpy as np, trimesh as tr
from .core import Ledger, Bus, file_hash
from .directive import Director
from .adaptation import Adaptation
from .convergence import (HANDOFF,BUILD_PIN,legacy_buildsona,intake,area_review,glb,compare_handoffs,register_intake)

def demo(root):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=False);(root/'inputs').mkdir();(root/'models').mkdir();p,s='review-only','lakstin-format-study'
    meshes={'house':('Buildsona',tr.creation.box(extents=[3,2,4])),'tree':('Vegasona',tr.creation.cone(radius=.5,height=2)),'terrain_lakstin':('Terrasona',tr.creation.box(extents=[20,.2,20]))}
    manifests={};config={'production':p,'scene':s,'inputs':{}}
    for n,(owner,mesh) in meshes.items():
        f=n+'.glb';path=root/'inputs'/f;sc=tr.Scene();sc.add_geometry(mesh,node_name=n+'-mesh',geom_name=n+'-mesh');sc.export(path)
        if owner=='Buildsona':
            mf=root/'inputs/house.json';mf.write_text(json.dumps({'name':n,'revision':'synthetic-rc2-format','units':'meters','file_up':'Y','authoring_up':'Z','lods':[{'file':f,'sha256':file_hash(path)}]}));m=legacy_buildsona(mf.parent,mf.name,file_hash(mf));m['provenance']='synthetic RC2-format test; no native generation';entry={'format':'buildsona-rc2','root':str(mf.parent),'manifest':mf.name,'manifest_sha256':file_hash(mf)}
        else:
            # Deliberately fake source identifiers only for synthetic adapter tests.
            m={'schema':HANDOFF,'owner':owner,'entity':n,'commit':'0'*40,'native_revision':'synthetic-v7','files':{f:file_hash(path)},'geometry':f,'coordinates':'Y-up GLB metres','provenance':'synthetic fixture; no actual upstream commit','metadata':{'synthetic':True}};mf=root/(n+'.handoff.json');mf.write_text(json.dumps(m,indent=2));entry={'format':'handoff','root':str(path.parent),'manifest':str(mf)}
        manifests[f]=m;config['inputs'][f]=entry
    up=tr.transformations.rotation_matrix(-math.pi/2,[1,0,0]);inv=np.linalg.inv(up);sc=tr.Scene();placements=[]
    for ident,n,cat,pos,yaw,scale in [('B1','house','building',[1.,2.,.5],32.,1.),('T1','tree','tree',[-2.,3.,.4],15.,.8),('T2','tree','tree',[4.,-1.,.2],-35.,1.3)]:
        src=glb(root/'inputs'/(n+'.glb'));mat=tr.transformations.rotation_matrix(math.radians(yaw),[0,0,1]);mat[:3,:3]*=scale;mat[:3,3]=pos
        sc.graph.update(frame_to=ident,matrix=up@mat@inv)
        for node in src.graph.nodes_geometry:
            nm,g=src.graph.get(node);sc.add_geometry(src.geometry[g],node_name=ident+'::'+node,geom_name=ident+'::'+g,parent_node_name=ident,transform=nm)
        placements.append({'id':ident,'asset':n,'category':cat,'position_m':pos,'yaw_deg':yaw,'scale':scale})
    # Graded terrain is a generated scene node rather than an input-library instance in Areasona's real layout schema.
    sc.add_geometry(meshes['terrain_lakstin'][1],node_name='terrain_ground',geom_name='terrain_ground');scene=root/'models/lakstin_village_v3.glb';sc.export(scene)
    layout=root/'layout.json';layout.write_text(json.dumps({'schema':'areasona-spatial-v3','units':'m','internal_up':'Z','export_up':'Y','input_sha256':{f:m['files'][f] for f,m in manifests.items()},'placements':placements},indent=2))
    config['areasona']={'root':str(root),'layout_sha256':file_hash(layout),'scene_sha256':file_hash(scene)};(root/'config.json').write_text(json.dumps(config,indent=2))
    l=Ledger(root/'ledger.sqlite');start=time.monotonic();receipts={f:intake(l,root/'inputs',m,p,s)['id'] for f,m in manifests.items()};r=area_review(l,root,p,s,layout_sha=file_hash(layout),scene_sha=file_hash(scene),input_receipts=receipts);elapsed=time.monotonic()-start
    d=Director(Bus(l));register_intake(d,'architecture.retrieve',root/'inputs',manifests['house.glb']);plan=d.compile({'schema':'uss.directive/5','id':'buildsona-handoff','production':p,'scene':s,'objectives':['Import reviewed architecture artifact'],'jobs':{'architecture':{'capability':'architecture.retrieve','deps':[],'args':{}}},'budget':{'max_calls':1,'max_instances':10}});run=Adaptation(d).start(plan['id'],plan['id'])
    new=copy.deepcopy(manifests['house.glb']);new['native_revision']='synthetic-research-revision';changes=compare_handoffs(list(manifests.values()),[new,manifests['tree.glb'],manifests['terrain_lakstin.glb']]);invalid=None
    # A manifest with a different transform must fail against identical assembled GLB.
    modified=json.loads(layout.read_text());modified['placements'][0]['yaw_deg']+=5;layout.write_text(json.dumps(modified));
    try:area_review(l,root,p,s,layout_sha=file_hash(layout),scene_sha=file_hash(scene),input_receipts=receipts)
    except ValueError as exc:invalid=str(exc)
    finally:layout.write_text(json.dumps({'schema':'areasona-spatial-v3','units':'m','internal_up':'Z','export_up':'Y','input_sha256':{f:m['files'][f] for f,m in manifests.items()},'placements':placements},indent=2))
    assert invalid and run['status']=='review_complete';report={'classification':'synthetic GLB and native-format contract demonstration; no upstream generator executed','inputs_verified':len(receipts),'placements_verified':len(r['metadata']['instances']),'geometry_node_checks':r['metadata']['geometry_node_checks'],'native_format_scene_receipt':r,'buildsona_directive_run':run,'merge_review':changes,'changed_transform_rejected':invalid,'intake_duration_s':elapsed,'production_approved':False,'trace':l.trace()};(root/'report.json').write_text(json.dumps(report,indent=2));l.db.close();return report
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();r=demo(a.out);print(json.dumps({k:r[k] for k in ('classification','inputs_verified','placements_verified','geometry_node_checks','changed_transform_rejected','intake_duration_s')},indent=2))
