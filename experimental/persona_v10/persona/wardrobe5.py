"""Wardrobe 5 RC: discrete cloth dynamics and attribute-preserving support LOD."""
from dataclasses import replace
from pathlib import Path
import argparse, io, json, hashlib, math
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw
from . import wardrobe4 as w4, wardrobe2 as w2, identity, motion, performance as p, release_v10 as rc, harmony
from .core import mesh, rgba
from .wardrobe_preview import render

FABRIC={'silk':(.94,.22,.10),'linen':(.95,.35,.15),'wool':(.96,.50,.22),'leather':(.99,.75,.30)}

def compact(m,pitch):
    v=m.vertices; _,inv=np.unique(np.floor((v-v.min(0))/pitch+.5).astype(int),axis=0,return_inverse=True);count=np.bincount(inv)
    def avg(a):return np.stack([np.bincount(inv,weights=a[:,i])/count for i in range(a.shape[1])],1)
    nv=avg(v);f=inv[m.faces];f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])];_,ix=np.unique(np.sort(f,axis=1),axis=0,return_index=True);f=f[np.sort(ix)];f=f[np.linalg.norm(np.cross(nv[f[:,1]]-nv[f[:,0]],nv[f[:,2]]-nv[f[:,0]]),axis=1)>2e-12]
    if len(f)<4:return m.copy(),np.arange(len(v))
    out=mesh(nv,f,'#ffffff');out.visual.vertex_colors=np.rint(avg(m.visual.vertex_colors)).astype(np.uint8);return out,inv

def lod(parts,c,b,w,t,target=12000):
    for pitch in (.008,.012,.016,.020,.024,.028,.032,.036,.040,.045):
        q={};maps={};error=0.
        for k,m in parts.items():
            if k in c.uv or k.startswith(('glint','pupil')) or len(m.faces)<40:q[k]=m.copy();maps[k]=np.arange(len(m.vertices))
            else:q[k],maps[k]=compact(m,pitch*(.52 if k=='face' else .38 if k.startswith(('eye_white','upper_lid','lower_lid','lip','iris')) else 1.))
            error=max(error,float(np.linalg.norm(q[k].vertices[maps[k]]-m.vertices,axis=1).max()))
        count=sum(len(m.faces) for m in q.values())
        if count<=target:break
    weights={};targets={}
    for k,m in q.items():
        inv=maps[k];n=len(m.vertices);counts=np.bincount(inv);j,ww=w[k];dense=np.zeros((n,len(b)))
        for col in range(4):np.add.at(dense,(inv,j[:,col]),ww[:,col])
        jj=np.argsort(-dense,axis=1,kind='stable')[:,:4];vv=np.take_along_axis(dense,jj,axis=1);vv/=vv.sum(1,keepdims=True);weights[k]=(jj.astype(np.uint16),vv.astype(np.float32))
        if k in t:targets[k]={name:np.stack([np.bincount(inv,weights=a[:,i])/counts for i in range(3)],1) for name,a in t[k].items()}
    return q,weights,targets,{'triangles':count,'target':target,'target_met':count<=target,'max_vertex_displacement_m':error,'pitch_m':pitch}

class Cloth:
    def __init__(self,v,grid,material):
        self.x=np.array(v,float);self.prev=self.x.copy();self.rest=self.x.copy();self.inv=np.ones(len(v));ids=np.arange(len(v)).reshape(grid);self.pin=ids[-1];self.inv[self.pin]=0;stiff,bend,self.drag=FABRIC[material];nz,na=grid;self.groups=[];self.adj=set()
        for di,dj,k in [(0,1,stiff),(1,0,stiff),(1,1,stiff*.7),(1,-1,stiff*.7),(2,0,bend),(0,2,bend)]:
            a=ids[:nz-di,max(0,-dj):na-max(0,dj)].ravel();b=ids[di:,max(0,dj):na-max(0,-dj)].ravel();self.groups.append((a,b,np.linalg.norm(v[b]-v[a],axis=1),k));self.adj.update(tuple(sorted(x)) for x in zip(a,b))
        seam=cKDTree(v).query_pairs(1e-7,output_type='ndarray')
        if len(seam):a,b=seam.T;self.groups.append((a,b,np.zeros(len(a)),1.));self.adj.update(tuple(x) for x in seam)
    def advance(self,dt,acc,anchors):
        old=self.x.copy();self.x+=(self.x-self.prev)*(1-self.drag*dt*8)+acc*dt**2*self.inv[:,None];self.prev=old;self.x[self.pin]=anchors[self.pin]
    def solve(self,anchors):
        for a,b,l,k in self.groups:
            d=self.x[b]-self.x[a];r=np.linalg.norm(d,axis=1);corr=d*(k*(r-l)/np.maximum(r,1e-9)/np.maximum(self.inv[a]+self.inv[b],1))[:,None];add=np.zeros_like(self.x);n=np.zeros(len(self.x));np.add.at(add,a,corr*self.inv[a,None]);np.add.at(add,b,-corr*self.inv[b,None]);np.add.at(n,a,self.inv[a]);np.add.at(n,b,self.inv[b]);self.x+=add/np.maximum(n[:,None],1)
        self.x[self.pin]=anchors[self.pin]
    def strain(self):return max(float(np.max(abs(np.linalg.norm(self.x[b]-self.x[a],axis=1)/np.maximum(l,1e-9)-1))) for a,b,l,k in self.groups[:2])

def contact(a,b=None,r=.004):
    same=b is None;b=a if same else b
    if same:pairs=np.array([x for x in cKDTree(a.x).query_pairs(r,output_type='ndarray') if tuple(x) not in a.adj],int).reshape(-1,2)
    else:pairs=np.array([(i,j) for i,js in enumerate(cKDTree(a.x).query_ball_tree(cKDTree(b.x),r)) for j in js],int).reshape(-1,2)
    if not len(pairs):return
    i,j=pairs.T;d=b.x[j]-a.x[i];dist=np.linalg.norm(d,axis=1);direction=d/np.maximum(dist[:,None],1e-9);direction[dist<1e-9]=[0,1,0];corr=direction*((r-dist)/np.maximum(a.inv[i]+b.inv[j],1))[:,None];da=np.zeros_like(a.x);db=np.zeros_like(b.x);np.add.at(da,i,-corr*a.inv[i,None]);np.add.at(db,j,corr*b.inv[j,None]);ca=np.bincount(i,minlength=len(a.x));cb=np.bincount(j,minlength=len(b.x));a.x+=da/np.maximum(ca[:,None],1);b.x+=db/np.maximum(cb[:,None],1)

def envelopes(posed):
    result=[]
    for k in ('trouser_L','trouser_R','body_core'):
        if k not in posed:continue
        v=posed[k].vertices;z=np.linspace(v[:,2].min(),v[:,2].max(),9);cs=[];rs=[]
        for zz in z:
            q=v[np.argsort(abs(v[:,2]-zz))[:max(8,len(v)//12)]];c=q.mean(0);c[2]=zz;cs.append(c);rs.append(np.max(np.linalg.norm(q[:,:2]-c[:2],axis=1)))
        result.extend((cs[i],cs[i+1],max(rs[i],rs[i+1])) for i in range(len(z)-1))
    return result

def collide(c,env):
    for a,b,r in env:
        axis=b-a;u=np.clip((c.x-a)@axis/max(axis@axis,1e-12),0,1);center=a+u[:,None]*axis;d=c.x-center;dist=np.linalg.norm(d,axis=1);hit=(dist<r+.005)&(c.inv>0);norm=d[hit]/np.maximum(dist[hit,None],1e-9);norm[dist[hit]<1e-9]=[1,0,0];c.x[hit]=center[hit]+norm*(r+.005)
    c.x[:,2]=np.maximum(c.x[:,2],.025)

def simulate(parts,c,b,w,t,seconds=1.,fps=24):
    names=[k for k in c.patterns if p.cloth_target_names(k)];cloth={k:Cloth(parts[k].vertices,tuple(c.patterns[k]['grid']),c.spec.material) for k in names};frames={k:[x.x.copy()] for k,x in cloth.items()};poses=[{}];strain=0.;dt=1/(fps*4)
    for f in range(1,round(seconds*fps)+1):
        time=f/fps;ang=motion.pose(time*2/seconds);posed=p.deform(parts,b,w,t,angles=ang);env=envelopes(posed);poses.append(ang)
        for sub in range(4):
            wind=np.array([3*math.sin(time*math.pi/seconds),1.5+math.sin(time*4),-9.81])
            for k,x in cloth.items():x.advance(dt,wind,posed[k].vertices)
            for _ in range(10):
                for k,x in cloth.items():x.solve(posed[k].vertices);collide(x,env);contact(x)
                for i,k in enumerate(names):
                    for j in names[i+1:]:contact(cloth[k],cloth[j])
                for k,x in cloth.items():x.x[x.pin]=posed[k].vertices[x.pin]
            for k,x in cloth.items():
                anchor=posed[k].vertices;delta=x.x-anchor;distance=np.linalg.norm(delta,axis=1);cap=.075 if k=='cape' else .060;delta*=np.minimum(1,cap/np.maximum(distance,1e-9))[:,None];x.x=anchor+delta
                # Guard the simulation against excessive constraint strain; keep a bounded residual.
                if x.strain()>.20:
                    for factor in (.75,.5,.25,.125,0.):
                        x.x=anchor+delta*factor
                        if x.strain()<=.20:break
                x.x[x.pin]=anchor[x.pin];x.prev=x.x+(x.prev-x.x)*.65
        for k,x in cloth.items():frames[k].append(x.x.copy());strain=max(strain,x.strain())
    return {k:np.asarray(v,np.float32) for k,v in frames.items()},poses,strain

def decorate(c):
    """Fine repeat stitches and motif-specific border ornament; no added triangles."""
    for name,tex in list(c.textures.items()):
        role=c.patterns[name]['role']
        if role not in ('panel','cape','bodice','skirt','apron'):continue
        im=Image.fromarray(tex);dr=ImageDraw.Draw(im);h,w=tex.shape[:2];color=tuple(rgba(c.spec.trim)[:3]);accent=tuple(rgba(c.spec.secondary)[:3]);
        def point(x,y):return (int(x*w),int(y*h))
        for y in (.075,.925):
            for x in np.linspace(.09,.91,25):
                dr.line([point(x-.006,y),point(x,y-.008),point(x+.006,y)],fill=color,width=1)
        for j,x in enumerate(np.linspace(.11,.89,9)):
            y=.12
            if c.spec.motif in ('leaf','thorn','royal'):
                dr.line([point(x,y+.026),point(x,y-.016),point(x+.017,y-.032)],fill=color,width=1)
                dr.arc([point(x-.02,y-.02),point(x+.002,y+.012)],180,360,fill=accent,width=1)
            elif c.spec.motif=='storm':dr.line([point(x+.009,y-.023),point(x-.009,y),point(x+.003,y),point(x-.009,y+.023)],fill=color,width=2)
            elif c.spec.motif=='phoenix':
                for side in (-1,1):dr.line([point(x,y+.021),point(x+side*.014,y),point(x+side*.022,y-.022)],fill=color,width=1)
        c.textures[name]=np.asarray(im)

def embed_image(g,arr,name):
    buf=io.BytesIO();Image.fromarray(arr).save(buf,format='PNG',optimize=True);data=buf.getvalue();g.bin.extend(b'\0'*((-len(g.bin))%4));off=len(g.bin);g.bin.extend(data);doc=g.g;vi=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(data)});ii=len(doc['images']);doc['images'].append({'bufferView':vi,'mimeType':'image/png','name':name});ti=len(doc['textures']);doc['textures'].append({'source':ii});return ti

def emissive(raw,c):
    g=motion.GLB(raw);doc=g.g
    for node in doc['nodes']:
        k=node.get('name','')
        if 'mesh' not in node or k not in c.textures:continue
        color=np.array(rgba(c.spec.trim)[:3]);mask=np.clip(1-np.linalg.norm(c.textures[k].astype(float)-color,axis=2)/35,0,1);mi=doc['meshes'][node['mesh']]['primitives'][0]['material'];mat=doc['materials'][mi]
        # Subtle embroidery relief is encoded as tangent-space normals, not geometry.
        gy,gx=np.gradient(mask*.45);normal=np.stack((-gx,-gy,np.ones_like(mask)),axis=-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True);mat['normalTexture']={'index':embed_image(g,np.uint8(np.clip((normal*.5+.5)*255,0,255)),k+'_stitch_normal'),'scale':.65}
        if c.spec.motif in ('phoenix','storm') and c.patterns[k]['role'] in ('panel','cape','bodice'):
            mat.update(emissiveTexture={'index':embed_image(g,np.uint8(mask[:,:,None]*color),k+'_emission')},emissiveFactor=[.25]*3);mat.setdefault('extras',{})['persona_magic_pulse']={'period_s':1.5,'strength_min':.12,'strength_max':.85}
    return g.finish()

def build(character,pattern,out,support=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);d,i=identity.load(json.loads(Path(character).read_text()));base,d,_,_=identity.generate(d,i);s=replace(pattern,detail='support' if support else 'hero');c=w4.Composer(d,s);parts=c.build(base);decorate(c);b,w,t=rc.bind(parts,d);original=sum(len(m.faces) for m in parts.values());lr=None
    if support:parts,w,t,lr=lod(parts,c,b,w,t)
    raw=emissive(c.export(rc.append_performance(p.export(parts,d,b,w,t,s.material),rc.DEMO,1.8)),c);(out/'character.glb').write_bytes(raw)
    frames,poses,strain=simulate(parts,c,b,w,t);np.savez_compressed(out/'cloth_cache.npz',**frames);(out/'motion.json').write_text(json.dumps({'fps':24,'coordinates':'Z-up metres, front -Y','poses':poses,'cloth_names':list(frames),'magic_pulse':{'period_s':1.5,'strength_min':.12,'strength_max':.85}},indent=2));(out/'pattern.json').write_text(json.dumps(c.patterns,indent=2))
    report=w2.check(parts,d,b,w,t,w2.Pattern(material=s.material));report.update(original_triangles=original,lod=lr,pbd_frames=len(poses),pbd_max_edge_relative_error=strain,cloth_panels=len(frames),all_cache_finite=all(np.isfinite(v).all() for v in frames.values()),clips=len(motion.GLB(raw).g['animations']),production_ready=False,sha256=hashlib.sha256(raw).hexdigest(),gates={'native_blender':'unrun','atelier_scene':'unrun','artistic_approval':'pending','continuous_collision':'not implemented','support_budget':None if lr is None else lr['target_met']})
    from .audit import inside,samples
    rows=[];im=Image.new('RGB',(900,330),'#222932');draw=ImageDraw.Draw(im);tex={k:(c.uv[k],v) for k,v in c.textures.items()};light={**harmony.PROFILE['preview'],'shadow_floor':.67,'direction':[-.48,-.72,.55],'fabric_gloss':1.5}
    for ix,idx in enumerate((0,len(poses)//2,len(poses)-1)):
        posed=p.deform(parts,b,w,t,angles=poses[idx]);hits={}
        for k,v in frames.items():
            posed[k].vertices=v[idx]
            for leg in ('trouser_L','trouser_R'):
                if leg in posed:hits[k+'/'+leg]=int(inside(samples(posed[k],200),posed[leg]).sum())
        rows.append({'frame':idx,'hits':hits});im.paste(render(posed,35,300,frame=(2.02*d.stature,.89*d.stature),lighting=light,textures=tex),(ix*300,0));draw.text((ix*300+10,308),f'{idx/24:.2f}s / {s.style}',fill='white')
    report['pbd_sampled_collisions']=rows;(out/'report.json').write_text(json.dumps(report,indent=2));im.save(out/'motion_study.jpg',quality=94);return report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--character',required=True);ap.add_argument('--pattern',required=True);ap.add_argument('--out',required=True);ap.add_argument('--support',action='store_true');a=ap.parse_args();print(json.dumps(build(a.character,w4.Costume(**json.loads(Path(a.pattern).read_text())),a.out,a.support),indent=2))
if __name__=='__main__':main()
