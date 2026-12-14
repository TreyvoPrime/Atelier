"""Independent post-export checks for the bundled village (not physics/nav certification)."""
from pathlib import Path
import json,math
import numpy as np,trimesh as tr
from shapely.ops import unary_union
from v3 import R,I,O,Field,Foundation,Pathway,INV,pose,shape,line,load,sha

def verify():
 d=json.loads((R/'layout.json').read_text());s=tr.load(O/'lakstin_village_v3.glb',force='scene',process=False);f=Field(s.geometry['terrain_ground']);assets={};lots=[];tests={};errors=[];report=[]
 for n,h in d['input_sha256'].items():assert sha(I/n)==h,n
 tests['input_hashes_match']=len(d['input_sha256'])
 for p in d['placements']:
  n=p['asset'];id=p['id'];ang=math.radians(p['yaw_deg']);sc=p['scale'];m=pose(*p['position_m'],ang,sc)
  if n not in assets:assets[n]=load(n)
  a=assets[n];actual=INV@s.graph.get(id)[0];assert np.allclose(actual,m@INV,atol=1e-4),id
  for srcnode in a.graph.nodes_geometry:
   srcmat,g=a.graph.get(srcnode);dstmat,dstg=s.graph.get(id+'::'+srcnode)
   assert np.allclose(INV@dstmat,m@INV@srcmat,atol=1e-4),id+'::'+srcnode
   if p['category']=='building':assert np.allclose(s.geometry[dstg].vertices,a.geometry[g].vertices,atol=1e-6) and np.array_equal(s.geometry[dstg].faces,a.geometry[g].faces),(id,srcnode)
  if p['category']=='building':
   corners=tr.transform_points(tr.bounds.corners(a.bounds),INV);lots.append(shape(corners.min(0),corners.max(0),*p['position_m'][:2],ang))
   assert id+'::door_00' in s.graph.nodes
 tests['instance_transforms_checked']=len(d['placements']);tests['building_geometry_and_door_hierarchy_preserved']=len(lots)
 for p in d['buildings']:
  b=Foundation(id=p['id'],center=p['center'],size=p['size'],yaw_deg=p['yaw_deg'],floor_z=p['floor_z_m'],slab_bottom_z=p['floor_z_m']-.24,embed_m=.015,feather_m=.55);a=b.audit(f);assert a['support_proxy'] and a['floor_conflict_triangles']==0,(p['id'],a);report.append(a)
 tests['foundation_supports_pass']=len(report);tests['floor_conflict_triangles']=sum(a['floor_conflict_triangles'] for a in report);tests['min_clearance_m']=min(a['clearance_m'] for a in report);tests['building_footprint_overlaps']=sum(a.intersects(b) for i,a in enumerate(lots) for b in lots[i+1:]);assert not tests['building_footprint_overlaps']
 routes=[Pathway(id=p['id'],points=p['points'],width=p['width_m'],feather_m=0) for p in d['roads']];excluded=unary_union([p.buffer(.35) for p in lots]+[line(p).buffer(p.width/2+.25) for p in routes]);count=0
 for p in d['placements']:
  if p['category'] not in ('tree','undergrowth','crop','prop','rock'):continue
  a=assets[p['asset']];v=tr.transform_points(tr.bounds.corners(a.bounds),INV)*p['scale'];poly=shape(v.min(0),v.max(0),*p['position_m'][:2],math.radians(p['yaw_deg']));assert not poly.intersects(excluded),p['id'];count+=1
 tests['vegetation_and_props_clear_of_reserved_footprints']=count
 tests['primary_road_max_sampled_grade_deg']=max(p['max_sampled_grade_deg'] for p in d['roads'] if not p['id'].startswith('walk_'));tests['entrance_path_max_sampled_grade_deg']=max(p['max_sampled_grade_deg'] for p in d['roads'] if p['id'].startswith('walk_'))
 tests['glb_sha256']=sha(O/'lakstin_village_v3.glb');tests['status']='PASS';(R/'post_export_tests.json').write_text(json.dumps(tests,indent=2));print(json.dumps(tests,indent=2))
if __name__=='__main__':verify()
