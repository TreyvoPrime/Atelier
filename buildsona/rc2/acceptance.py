"""Geometry/clearance checks. Not a physics simulation or actual rig test."""
import hashlib,itertools,json,math,random,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import v7
from pathlib import Path
R=Path(__file__).resolve().parent

def inspect(items,doors,rooms):
 lo=np.array([q.bounds[0] for q,k in items]);hi=np.array([q.bounds[1] for q,k in items]);errors=[]
 def hits(low,high):return np.any(np.all((lo<high)&(hi>low),axis=1))
 for a in doors:
  yaw=a['yaw'];u=np.array([math.cos(yaw),math.sin(yaw),0]);v=np.array([-math.sin(yaw),math.cos(yaw),0]);c=np.array(a['hinge'])+.54*u
  if any(hits(p+[-.25,-.25,.10],p+[.25,.25,1.8]) for p in [c+f*v for f in np.linspace(-.65,.65,27)]):errors.append('blocked '+a['id'])
 for r in rooms:
  if not r['stairs']:continue
  cx,cy=r['center']
  for i in range(17):
   p=np.array([cx+1.95,cy-2.35+(i+.5)*4.8/17,(i+1)*3/17]);
   if hits(p+[-.25,-.25,.25],p+[.25,.25,1.85]):errors.append('stair headroom '+r['name']);break
 tiles=[q for q,k in items if '_tile_' in k]
 if not tiles or not all(q.is_watertight for q in tiles):errors.append('open roof tile')
 if not np.isfinite(lo).all() or not np.isfinite(hi).all():errors.append('nonfinite geometry')
 return dict(errors=errors,doors=len(doors),stairs=sum(r['stairs'] for r in rooms),tiles=len(tiles),triangles=sum(len(q.faces) for q,k in items))

def variant(args):
 idx,w,dep,style,roof,color=args
 try:
  b=v7.b;b.reset(idx%4);b.room('variant',0,0,w,dep,[style],roof,color,[['door']+['window']*(w//3-1)]);items=list(b.parts);r=inspect(items,b.doors,b.rooms);return dict(case=idx,recipe=[w,dep,style,roof,color],**r)
 except Exception as e:return dict(case=idx,recipe=[w,dep,style,roof,color],errors=[repr(e)])

if __name__=='__main__':
 t=time.monotonic();cases=list(itertools.product([3,6,9],[3,6,9],['stone','timber','imperial'],['gable','curved','hip'],['roof','blue','green']));random.Random(701).shuffle(cases);cases=[(i,*a) for i,a in enumerate(cases[:100])]
 named={}
 for n in v7.RECIPES:
  items,doors,rooms=v7.model(n);named[n]=inspect(items,doors,rooms)
 print('named',named,flush=True)
 with ProcessPoolExecutor(max_workers=4) as ex:results=list(ex.map(variant,cases,chunksize=2))
 passed=sum(not r['errors'] for r in results);report=dict(version='7.0.0-rc2',named_assets=named,variant_cases=results,passed=passed,total=len(results),seconds=round(time.monotonic()-t,2),scope='100 distinct one-story geometry recipes; tile integrity and 0.5m wide x 1.8m tall proxy clearance at open doors. Named assets additionally test sampled stair headroom. No rig animation, swept hinges, general collision or Blender runtime.')
 (R/'acceptance.json').write_text(json.dumps(report,indent=2)+'\n');print('variants',passed,'/',len(results),'seconds',report['seconds'],flush=True);print('failures',[(r['case'],r['errors']) for r in results if r['errors']],flush=True)
 if passed<98 or any(v['errors'] for v in named.values()):raise SystemExit(1)
