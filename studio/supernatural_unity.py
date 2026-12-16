"""Unity RC7 foundation: verified Fursona bundles, anchored feather fields,
continuous manifestation controls and conservative artistic evidence gates.
Numerical module; no Blender dependency. Coordinates: creature-local metres.
"""
import hashlib, json, math
from pathlib import Path
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ease(x):
    x=np.clip(x,0.,1.); return x*x*(3-2*x)


def load_bundle(root):
    root=Path(root); meta=json.loads((root/'asset.json').read_text())
    if meta.get('schema')!='atelier.asset/0.1' or meta.get('units')!='m' or meta.get('coordinate_system')!='+Y forward,+Z up':
        raise ValueError('Unsupported Fursona contract')
    for name,digest in meta['files'].items():
        p=root/name
        if not p.resolve().is_relative_to(root.resolve()) or not p.is_file() or sha(p)!=digest: raise ValueError('Asset hash mismatch: '+name)
    with (root/'creature.ply').open() as h:
        if next(h).strip()!='ply' or next(h).strip()!='format ascii 1.0': raise ValueError('Expected ASCII PLY')
        nv=nf=0
        for line in h:
            if line.startswith('element vertex '): nv=int(line.split()[-1])
            if line.startswith('element face '): nf=int(line.split()[-1])
            if line.strip()=='end_header': break
        if not 0<nv<=200000 or not 0<nf<=400000: raise ValueError('Mesh size')
        a=np.loadtxt([next(h) for _ in range(nv)]); b=np.loadtxt([next(h) for _ in range(nf)],dtype=int)
    if a.shape!=(nv,6) or b.shape!=(nf,4) or not np.isfinite(a).all() or np.any((a[:,3:]<0)|(a[:,3:]>255)) or np.any(b[:,0]!=3): raise ValueError('Mesh data')
    v,f,c=a[:,:3],b[:,1:],a[:,3:].astype(np.uint8)
    if f.min()<0 or f.max()>=nv or len(v)!=meta['geometry']['vertices'] or len(f)!=meta['geometry']['triangles']: raise ValueError('Mesh counts')
    bones=json.loads((root/'rig_v8.json').read_text())['bones']; names=set()
    for bone in bones:
        h,t=np.asarray(bone['head']),np.asarray(bone['tail'])
        if bone['name'] in names or (bone['parent'] is not None and bone['parent'] not in names) or h.shape!=(3,) or t.shape!=(3,) or not np.isfinite([h,t]).all() or np.linalg.norm(t-h)<1e-8: raise ValueError('Bone hierarchy')
        names.add(bone['name'])
    with np.load(root/'skin.npz',allow_pickle=False) as z: w=z['weights'].copy()
    if w.shape!=(nv,len(bones)) or not np.isfinite(w).all() or np.any(w<0) or not np.allclose(w.sum(1),1,atol=1e-7): raise ValueError('Skin weights')
    parts=json.loads((root/'manifest.json').read_text())['parts']; off=0; fi=0
    for part in parts:
        n,k=part['vertices'],part['triangles']; face=f[fi:fi+k]
        if n<=0 or k<=0 or face.min()<off or face.max()>=off+n: raise ValueError('Semantic part range')
        off+=n; fi+=k
    if off!=nv or fi!=nf: raise ValueError('Part inventory')
    return dict(meta=meta,v=v,f=f,c=c,bones=bones,w=w,parts=parts)


def feather_refine(bundle,amount=1.):
    """Root-anchored extension and bend of existing feathers, not remeshing.
    Preserve vertex IDs, bone weights and source geometry. Semantic roles only.
    """
    if not np.isfinite(amount) or not 0<=amount<=1: raise ValueError('amount')
    src=bundle['v']; v=src.copy(); c=bundle['c'].copy(); off=0; mask=np.zeros(len(v))
    gains={'primary':.10,'secondary':.06,'covert':.035,'tail':.18,'crest':.14,'breast':.02}
    for p in bundle['parts']:
        n=p['vertices']; sl=slice(off,off+n); off+=n; role=p['role']
        if role not in gains or p['anchor'] is None: continue
        a=np.asarray(p['anchor']); q=src[sl]-a; dist=np.linalg.norm(q,axis=1); u=dist/max(dist.max(),1e-10); g=ease((u-.12)/.88)
        v[sl]+=q*(amount*g*gains[role])[:,None]
        v[sl,2]+=amount*(.055 if role=='tail' else .025)*np.sin(np.pi*u)*g
        # Subtle warm tip accent; original body and eye palette untouched.
        accent=amount*.18*g; c[sl]=np.rint(c[sl]*(1-accent[:,None])+np.array([248,122,37])*accent[:,None]).astype(np.uint8)
        mask[sl]=g
    if bundle['meta']['recipe']['species']=='phoenix':
        # Continuous head/neck field applied to *all* parts, including eyes and crest.
        # It is zero at the torso/neck transition and out on the wing roots.
        x,y,z=src.T; head=ease((z-1.26)/.36)*ease((y-.16)/.34)*ease((.42-np.abs(x))/.24)
        v[:,0]-=amount*.10*x*head
        v[:,1]+=amount*.055*head
        beak=head*ease((y-.56)/.19)*ease((1.62-z)/.22)
        v[:,1]+=amount*.035*beak;v[:,2]-=amount*.025*beak
        # Richer crimson in lower plumage and gold on leading shoulders.
        off=0
        for part in bundle['parts']:
            n=part['vertices'];sl=slice(off,off+n);off+=n
            role=part['role'];q=src[sl];u=mask[sl]
            if role in ('primary','secondary','tail'):
                blend=amount*.32*u; target=np.array([139,28,34]) if role!='tail' else np.array([202,63,25])
                c[sl]=np.rint(c[sl]*(1-blend[:,None])+target*blend[:,None]).astype(np.uint8)
            elif role in ('covert','breast','crest'):
                blend=amount*.18*u;c[sl]=np.rint(c[sl]*(1-blend[:,None])+np.array([252,182,53])*blend[:,None]).astype(np.uint8)
            elif role=='body':
                chest=ease((q[:,1]-.10)/.24)*ease((q[:,2]-.75)/.30)*ease((1.42-q[:,2])/.28)*ease((.40-abs(q[:,0]))/.25)
                blend=amount*.38*chest;c[sl]=np.rint(c[sl]*(1-blend[:,None])+np.array([165,42,30])*blend[:,None]).astype(np.uint8)
        mask=np.maximum(mask,head)
    return v,c,mask


def geometry_report(bundle,v):
    f=bundle['f']; old=bundle['v']; v=np.asarray(v,float)
    if v.shape!=old.shape or not np.isfinite(v).all(): raise ValueError('Mesh coordinates')
    edge=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    e0=np.linalg.norm(old[edge[:,0]]-old[edge[:,1]],axis=1); e1=np.linalg.norm(v[edge[:,0]]-v[edge[:,1]],axis=1)
    ratio=e1/np.maximum(e0,1e-12)
    def normal(p):return np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
    a,b=normal(old),normal(v); areas=np.linalg.norm(b,axis=1)
    return dict(vertices=len(v),triangles=len(f),peak_displacement_m=float(np.linalg.norm(v-old,axis=1).max()),edge_ratio_min=float(ratio.min()),edge_ratio_max=float(ratio.max()),degenerate=int(np.sum(areas<1e-12)),normal_reversals=int(np.sum(np.einsum('ij,ij->i',a,b)<=0)))


def manifestation(t,peak=1.):
    """Continuous, bounded energy, feather extension and secondary trails.
    Natural state is visible throughout; state transitions don't hide the animal.
    """
    if not np.isfinite([t,peak]).all() or not 0<=peak<=1:raise ValueError('timeline')
    charge=float(ease((t-1.)/2.8)); ascend=float(ease((t-3.8)/1.8)); settle=float(ease((t-6.6)/1.4)); energy=peak*(.4*charge+.6*ascend)*(1-.3*settle)
    return dict(energy=energy,ascension=ascend*(1-.2*settle),trail=energy**1.6,emission=1.35*energy,wing_spread=ascend)


def evidence_gate(baseline,candidate,creator_approved=False):
    """Fail closed: missing evidence, unmatched settings or unapproved review cannot pass."""
    required=('asset_revision','camera','lighting','resolution','frames','sha256')
    missing=[key for key in required if not baseline.get(key) or not candidate.get(key)]
    mismatch=[key for key in ('camera','lighting','resolution','frames') if key not in missing and baseline[key]!=candidate[key]]
    return dict(status='approved' if not missing and not mismatch and creator_approved is True else 'pending',missing=missing,mismatch=mismatch,creator_approved=creator_approved is True)


def palette_metrics(rgb,mask):
    """Diagnostics in display RGB, not a perceptual quality score."""
    rgb=np.asarray(rgb,float);mask=np.asarray(mask,bool)
    if rgb.ndim!=3 or rgb.shape[-1]!=3 or mask.shape!=rgb.shape[:2] or not mask.any() or not np.isfinite(rgb).all() or np.any((rgb<0)|(rgb>1)):raise ValueError('image and subject mask')
    a=rgb[mask]; hi=a.max(1);lo=a.min(1);sat=(hi-lo)/np.maximum(hi,1e-8)
    return dict(subject_pixels=len(a),near_white_fraction=float(np.mean(lo>.94)),mean_saturation=float(sat.mean()),mean_rgb=a.mean(0).tolist())
