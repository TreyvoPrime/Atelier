"""Opt-in geometric camera planning and measured image diagnostics."""
from math import sin, cos, radians, sqrt, isfinite
from hashlib import sha256
import json


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def unit(v):
    n=sqrt(dot(v,v))
    if n<1e-9:
        raise ValueError('Degenerate camera basis')
    return tuple(x/n for x in v)


def vec(v):
    if len(v)!=3 or not all(isfinite(x) for x in v):
        raise ValueError('Expected finite XYZ coordinates')
    return tuple(v)


def project(point,camera):
    pos,target=vec(camera['position']),vec(camera['target'])
    forward=unit(sub(target,pos))
    right=unit(cross(forward,(0,0,1)))
    up=cross(right,forward)
    delta=sub(vec(point),pos)
    depth=dot(delta,forward)
    if depth<=.01:
        return None
    focal,aspect=camera['lens_mm'],camera['aspect']
    if not (isfinite(focal) and isfinite(aspect) and focal>0 and aspect>0):
        raise ValueError('Invalid lens or aspect')
    return (.5+dot(delta,right)*focal/(36*depth),.5-dot(delta,up)*focal*aspect/(36*depth),depth)


def intersects(a,b,box):
    lo,hi=map(vec,box)
    if any(x>y for x,y in zip(lo,hi)):
        raise ValueError('Invalid obstacle bounds')
    t0,t1=0.,1.
    for x,y,l,h in zip(a,b,lo,hi):
        d=y-x
        if abs(d)<1e-9:
            if not l<=x<=h:return False
        else:
            p,q=sorted(((l-x)/d,(h-x)/d))
            t0,t1=max(t0,p),min(t1,q)
            if t0>t1:return False
    return True


def candidates(subject, *, aspect=16/9, obstacles=(), scale='medium', axis=None, composition='center'):
    """World-space subject AABB and conservative obstacle boxes, not mesh visibility."""
    lo,hi=map(vec,subject)
    if any(a>=b for a,b in zip(lo,hi)) or scale not in ('wide','medium','close'):
        raise ValueError('Invalid subject box or shot scale')
    if not isfinite(aspect) or aspect<=0:
        raise ValueError('Invalid aspect')
    if composition not in ('center','left-third','right-third'):
        raise ValueError('Invalid composition')
    desired={'center':.5,'left-third':1/3,'right-third':2/3}[composition]
    center=tuple((a+b)/2 for a,b in zip(lo,hi))
    h=hi[2]-lo[2]
    fraction={'wide':.36,'medium':.65,'close':.84}[scale]
    corners=[(x,y,z) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
    axis=tuple(map(vec,axis)) if axis is not None else None
    if axis is not None and (len(axis)!=2 or axis[0][:2]==axis[1][:2]):
        raise ValueError('Invalid screen-direction axis')
    out=[]
    for angle in (-50,-25,0,25,50):
        for lens in (28,40,65):
            r=radians(angle)
            distance=h*lens*aspect/(36*fraction)
            pos=(center[0]+distance*sin(r),center[1]-distance*cos(r),center[2]+.12*h)
            right=unit(cross(unit(sub(center,pos)),(0,0,1)))
            offset=(.5-desired)*36*distance/lens
            target=tuple(c+offset*v for c,v in zip(center,right))
            cam={'position':pos,'target':target,'lens_mm':lens,'aspect':aspect,'focus_m':sqrt(dot(sub(center,pos),sub(center,pos)))}
            points=[project(p,cam) for p in corners]
            if any(p is None for p in points):continue
            xs,ys=[p[0] for p in points],[p[1] for p in points]
            clipped=min(xs)<0 or max(xs)>1 or min(ys)<0 or max(ys)>1
            occluded=sum(any(intersects(pos,p,o) for o in obstacles) for p in corners)/len(corners)
            side=0 if axis is None else cross(sub(axis[1],axis[0]),sub(pos,axis[0]))[2]
            height=max(ys)-min(ys)
            features={'height':height,'headroom':min(ys),'occlusion':occluded,'axis_side':side,'clipped':clipped,'screen_center_x':(min(xs)+max(xs))/2}
            score=abs(height-fraction)+abs(min(ys)-(.5-fraction/2))+.15*abs(angle)/50+abs(features['screen_center_x']-desired)
            out.append({'id':f'a{angle:+d}-l{lens}','camera':cam,'metrics':features,'score':score,'eligible':not clipped and occluded==0 and (axis is None or side>=0)})
    return sorted(out,key=lambda c:(not c['eligible'],c['score'],c['id']))


def image_metrics(path, mask=None):
    """Display-referred RGB metrics, optional authored subject mask. Not aesthetic AI."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        rgb=np.asarray(im.convert('RGB').resize((320,180)),dtype=float)/255
    y=rgb @ np.array([.2126,.7152,.0722])
    edge=(np.abs(np.diff(y,axis=0)).mean()+np.abs(np.diff(y,axis=1)).mean())/2
    p05,p95=np.percentile(y,[5,95])
    result={'mean_luma':float(y.mean()),'contrast_90':float(p95-p05),'shadow_clip':float((y<.02).mean()),'highlight_clip':float((y>.98).mean()),'edge_density':float(edge),'mean_rgb':rgb.mean(axis=(0,1)).tolist()}
    if mask:
        with Image.open(mask) as im:
            m=np.asarray(im.convert('L').resize((320,180),Image.Resampling.NEAREST))>127
        if not m.any() or m.all():raise ValueError('Mask must include both subject and background')
        result['subject_coverage']=float(m.mean())
        result['subject_luma_separation']=float(abs(y[m].mean()-y[~m].mean()))
    result['review_flags']=[k for k,check in [('shadow_clip',result['shadow_clip']>.05),('highlight_clip',result['highlight_clip']>.05),('low_contrast',result['contrast_90']<.2)] if check]
    return result


def compare_style(baseline,candidate,limits):
    """Compare declared measurements using authored tolerances."""
    findings={}
    for key,tolerance in limits.items():
        if not isfinite(tolerance) or tolerance<0:raise ValueError('Invalid style tolerance')
        a,b=baseline[key],candidate[key]
        delta=max(abs(x-y) for x,y in zip(a,b)) if isinstance(a,list) and len(a)==len(b) else abs(a-b)
        findings[key]={'delta':delta,'outside':delta>tolerance}
    return findings
