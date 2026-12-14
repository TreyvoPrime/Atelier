"""Sampled static geometric diagnostics, not exhaustive collision detection."""
import numpy as np
from scipy.spatial import cKDTree
HAIR=('hair_','bang_')
def hair_parts(parts):return {k:m for k,m in parts.items() if k.startswith(HAIR)}

def depth_hits(points, triangles, angle=0, mode='nearest'):
    th=np.deg2rad(angle); c,s=np.cos(th),np.sin(th)
    def project(v):return np.stack([c*v[...,0]+s*v[...,1],-s*v[...,0]+c*v[...,1],v[...,2]],axis=-1)
    p=project(np.asarray(points)); tri=project(np.asarray(triangles)); x=tri[:,:,0]; z=tri[:,:,2]; y=tri[:,:,1]
    a,b,e=x.T; f,g,h=z.T; den=(g-h)*(a-e)+(e-b)*(f-h); valid=np.abs(den)>1e-10
    den=np.where(valid,den,1.); results=[]
    for chunk in np.array_split(p,max(1,(len(p)+63)//64)):
        X=chunk[:,0,None];Z=chunk[:,2,None]
        u=((g-h)*(X-e)+(e-b)*(Z-h))/den;v=((h-f)*(X-e)+(a-e)*(Z-h))/den;w=1-u-v
        ok=valid & (u>=-1e-9)&(v>=-1e-9)&(w>=-1e-9)
        depth=u*y[:,0]+v*y[:,1]+w*y[:,2]
        if mode=='nearest':results.extend(np.min(np.where(ok,depth,np.inf),axis=1))
        else:results.extend(np.count_nonzero(ok & (depth<chunk[:,1,None]-1e-6),axis=1)%2==1)
    return np.array(results)

def inside(points,mesh):
    p=np.asarray(points); lo,hi=mesh.bounds; candidate=np.all((p>lo+1e-6)&(p<hi-1e-6),axis=1)
    out=np.zeros(len(p),bool)
    if candidate.any():
        q=p[candidate].copy();q[:,0]+=1.7e-7;q[:,2]+=3.1e-7
        out[candidate]=depth_hits(q,mesh.triangles,17,'parity')
    return out

def samples(m,limit=200):
    p=np.concatenate([m.vertices,m.triangles_center]);return p[np.linspace(0,len(p)-1,min(len(p),limit),dtype=int)]

def eye_audit(parts):
    hairs=hair_parts(parts); ht=np.concatenate([m.triangles for m in hairs.values()]); results=[]
    for side in ('L','R'):
        p=np.concatenate([parts['pupil_'+side].triangles_center,parts['iris_'+side].triangles_center])
        baseline=np.concatenate([parts[k].triangles for k in ('face','upper_lid_'+side,'lower_lid_'+side)])
        for angle in (-35,0,35):
            th=np.deg2rad(angle); depth=-np.sin(th)*p[:,0]+np.cos(th)*p[:,1]
            visible=depth_hits(p,baseline,angle)>=depth-.0007
            covered=(depth_hits(p,ht,angle)<depth-.0007)&visible
            results.append({'eye':side,'angle':angle,'visible_samples':int(visible.sum()),'hair_blocked_samples':int(covered.sum()),'blocked_fraction':round(float(covered.sum()/max(1,visible.sum())),4)})
    return results

def audit(parts,d):
    hairs=hair_parts(parts); issues=[]; metrics={}
    def issue(code,component,severity,**data):issues.append(dict(code=code,component=component,severity=severity,**data))
    for k,m in parts.items():
        if not np.isfinite(m.vertices).all():issue('nonfinite',k,'error')
        deg=int((m.area_faces<1e-12).sum())
        if deg:issue('degenerate',k,'error',triangles=deg)
        if k.startswith(HAIR) and k!='hair_base' and (not m.is_watertight or not m.is_winding_consistent):issue('invalid_closed_lock',k,'error')
    eye=eye_audit(parts)
    for row in eye:
        if row['visible_samples']>=10 and row['blocked_fraction']>.05:issue('eye_occlusion','eye_'+row['eye'],'error' if row['angle']==0 else 'warning',**row)
    head=parts['face']; garments={k:m for k,m in parts.items() if k in ('tunic','collar')}; head_counts={}; garment_counts={}; head_tree=cKDTree(head.vertices)
    for k,m in hairs.items():
        p=samples(m,180); ip=inside(p,head); near=head_tree.query(p)[0]; deep=ip&(near>.012)
        head_counts[k]=int(deep.sum())
        if deep.sum()>max(4,.07*len(p)):issue('head_penetration',k,'warning',samples=int(deep.sum()),tested=len(p))
        if k!='hair_base' and m.bounds[1,2]>head.bounds[1,2]+.095:issue('crown_spike',k,'warning',height=round(float(m.bounds[1,2]-head.bounds[1,2]),4))
        if k=='hair_base':continue
        for g,gm in garments.items():
            count=int(inside(p,gm).sum()); garment_counts[k+'/'+g]=count
            if count>3:issue('hair_garment_penetration',k,'warning',garment=g,samples=count,tested=len(p))
    overlaps=[]; items=[(k,m) for k,m in hairs.items() if k!='hair_base']; sample_cache={k:samples(m,100) for k,m in items}
    for i,(ka,a) in enumerate(items):
        for kb,b in items[i+1:]:
            if np.any(np.minimum(a.bounds[1],b.bounds[1])<=np.maximum(a.bounds[0],b.bounds[0])):continue
            def outside_root(k,m):
                p=sample_cache[k]; return p[p[:,2]<m.bounds[1,2]-.24*(m.bounds[1,2]-m.bounds[0,2])]
            pa=outside_root(ka,a);pb=outside_root(kb,b)
            ra=inside(pa,b).sum()/max(1,len(pa));rb=inside(pb,a).sum()/max(1,len(pb))
            if max(ra,rb)>.28:
                overlaps.append({'a':ka,'b':kb,'fraction_a':round(float(ra),3),'fraction_b':round(float(rb),3)})
                if max(ra,rb)>.55:issue('excess_lock_overlap',ka,'warning',other=kb,fraction=round(float(max(ra,rb)),3))
    total=sum(len(m.faces) for m in parts.values()); metrics.update(triangles=total,components=len(parts),eye_visibility=eye,head_penetration_samples=head_counts,garment_penetration_samples=garment_counts,overlap_candidates=overlaps)
    if total>18000:issue('bust_budget','character','warning',triangles=total,target=18000)
    return {'status':'review_required' if issues else 'sampled_checks_clear','errors':sum(i['severity']=='error' for i in issues),'warnings':sum(i['severity']=='warning' for i in issues),'issues':issues,'metrics':metrics,'limitations':['sampled static tests, not exhaustive collision detection','intentional layering and root overlap are possible','no animation or Blender environment validation','artistic approval requires human inspection']}
