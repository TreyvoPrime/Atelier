"""Native parametric fantasy costumes: open panels, UV embroidery, inherited rig.
Flat patterns are approximate seam-length layouts, not physically solved sewing patterns.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import argparse, io, json, math
import numpy as np
from PIL import Image, ImageDraw
from . import wardrobe3 as w3, wardrobe2 as w2, identity, v4, motion, performance as p, release_v10 as rc, harmony
from .core import mesh, rgba
from .wardrobe_preview import render

@dataclass(frozen=True)
class Costume:
    style: str='ember'
    primary: str='#963d38'
    secondary: str='#dfad74'
    lining: str='#432e3e'
    trim: str='#e7c37b'
    material: str='silk'
    neckline: str='v'
    sleeve: str='tailored'
    motif: str='phoenix'
    hem: float=.36
    flare: float=.34
    asymmetry: float=.09
    folds: float=.014
    cape: bool=True
    detail: str='hero'
    def validate(self):
        w3.Pattern('ember',self.primary,self.secondary,self.lining,self.trim,self.material,self.neckline,self.sleeve,2).validate()
        if self.style not in ('ember','storm','blackthorn','imperial','court','traveler'):raise ValueError('style')
        if self.motif not in ('phoenix','storm','thorn','royal','leaf','plain'):raise ValueError('motif')
        if self.detail not in ('hero','support'):raise ValueError('detail')
        for k,lo,hi in [('hem',.12,.70),('flare',.28,.42),('asymmetry',0,.16),('folds',0,.022)]:
            a=getattr(self,k)
            if type(a) not in (int,float) or not math.isfinite(a) or not lo<=a<=hi:raise ValueError(k)
        if type(self.cape) is not bool:raise ValueError('cape')
        return self

def fabric_texture(spec,base,role,size=384):
    a=np.array(rgba(base)[:3],float); yy,xx=np.mgrid[:size,:size]
    weave=1+.022*np.sin(xx*2.4)*np.cos(yy*2.4)+.025*np.cos(xx*math.pi/size*8)
    im=Image.fromarray(np.clip(a[None,None,:]*weave[:,:,None],0,255).astype(np.uint8));dr=ImageDraw.Draw(im);gold=spec.trim;accent=spec.secondary if base!=spec.secondary else spec.primary
    def line(points,color=gold,width=3):dr.line([(int(x*size),int(y*size)) for x,y in points],fill=color,width=width,joint='curve')
    def diamond(x,y,w,h,color=gold):line([(x-w,y),(x,y-h),(x+w,y),(x,y+h),(x-w,y)],color,2)
    if role in ('panel','cape','apron','bodice','skirt','belt','inset'):
        for x in (.025,.055,.945,.975):line([(x,.025),(x,.975)],gold,2)
        for y in (.025,.060,.94,.975):line([(.025,y),(.975,y)],gold,3 if y in (.025,.975) else 2)
    if role in ('panel','cape','apron','bodice','skirt'):
        for j in range(7):
            x=.12+j*.126;y=.86;diamond(x,y,.036,.042,accent)
            if spec.motif in ('leaf','thorn','royal'):
                line([(x,.92),(x,.81),(x-.03,.78)],gold,2);line([(x,.84),(x+.04,.80),(x,.82)],gold,2)
            elif spec.motif=='storm':line([(x-.04,.91),(x+.015,.86),(x-.015,.86),(x+.04,.81)],gold,3)
            elif spec.motif=='phoenix':line([(x-.037,.91),(x,.88),(x+.037,.91),(x,.80),(x-.037,.91)],gold,2)
        if role in ('panel','cape','apron','bodice') and spec.motif!='plain':
            x=.5;y=.40 if role=='cape' else .56
            if spec.motif=='phoenix':
                for sign in (-1,1):
                    for i in range(4):
                        t=np.linspace(0,1,36);line(list(zip(x+sign*(.03+.32*t),y-.05-.23*t+(i*.055)*t+.09*t*t)),gold,3)
                line([(x,y-.16),(x-.025,y-.06),(x,y+.19),(x+.025,y-.06),(x,y-.16)],accent,4)
            elif spec.motif=='storm':
                for j in range(3):
                    t=np.linspace(0,2*np.pi,70);line(list(zip(x+(.10+j*.055)*np.cos(t),y+(.10+j*.045)*np.sin(t))),accent,2)
                line([(x+.07,y-.18),(x-.09,y+.015),(x+.02,y+.015),(x-.07,y+.20)],gold,5)
            elif spec.motif in ('thorn','leaf'):
                t=np.linspace(-1,1,65);line(list(zip(x+.04*np.sin(t*6),y+.22*t)),gold,3)
                for j in range(5):
                    z=y-.17+j*.08;sg=(-1)**j;line([(x,z),(x+sg*.15,z-.06),(x+sg*.085,z+.02),(x,z)],accent,3)
            else:
                diamond(x,y,.22,.22);diamond(x,y,.15,.15,accent)
                for t in np.linspace(0,2*np.pi,8,endpoint=False):diamond(x+.13*np.cos(t),y+.13*np.sin(t),.025,.04)
    return np.asarray(im)

class Composer:
    def __init__(self,d,spec):self.d=d;self.spec=spec.validate();self.uv={};self.textures={};self.patterns={};self.parts={}
    def add(self,name,m):m.apply_scale(self.d.stature);self.parts[name]=m
    def grid(self,name,grid,base,role):
        nz,na,_=grid.shape;f=[]
        for j in range(nz-1):
            for i in range(na-1):
                k=j*na+i;f.extend(((k,k+1,k+na+1),(k,k+na+1,k+na)))
        m=mesh(grid.reshape(-1,3),f,'#ffffff');u,v=np.meshgrid(np.linspace(0,1,na),np.linspace(1,0,nz));self.uv[name]=np.stack((u,v),-1).reshape(-1,2)
        self.textures[name]=fabric_texture(self.spec,base,role);self.add(name,m)
        S=self.d.stature;widths=np.linalg.norm(np.diff(grid,axis=1),axis=2).sum(1)*S
        left=np.linalg.norm(np.diff(grid[:,0,:],axis=0),axis=1)*S;right=np.linalg.norm(np.diff(grid[:,-1,:],axis=0),axis=1)*S;heights=np.r_[0,np.cumsum((left+right)*.5)]
        self.patterns[name]={'outline_m':np.concatenate((np.stack((-widths/2,heights),-1),np.stack((widths/2,heights),-1)[::-1])).round(5).tolist(),'grainline_m':[[0,0],[0,round(float(heights[-1]),5)]],'seams_m':{'left':round(float(left.sum()),5),'right':round(float(right.sum()),5),'hem':round(float(widths[0]),5),'top':round(float(widths[-1]),5)},'grid':[nz,na],'seam_allowance_m':.01,'role':role}
    def panel(self,name,surf,lo,hi,bottom,top,base,role,nz=15,na=23,offset=0):
        if self.spec.detail=='support':nz=max(7,round(nz*.66));na=max(12,round(na*.66))
        a=np.linspace(lo,hi,na);low=bottom(a) if callable(bottom) else np.full_like(a,bottom);high=top(a) if callable(top) else np.full_like(a,top)
        z=low+np.linspace(0,1,nz)[:,None]*(high-low);aa=np.broadcast_to(a,z.shape);self.grid(name,surf.xyz(z,aa,offset),base,role)
    def build(self,base):
        s=self.spec;d=self.d;family='herbalist' if s.style=='court' else 'split_coat' if s.style in ('ember','storm') else 'formal_uniform' if s.style=='imperial' else 'traveler'
        self.parts=w2.wardrobe(base,d,w2.Pattern(family,s.primary,s.secondary,s.lining,s.trim,s.material,1))
        for k in list(self.parts):
            if k.startswith(('bodice','skirt','overskirt','apron','hem_trim','identity_skirt','identity_vine','sleeve_','cuff_')) or k in ('belt','buckle','buckle_inset','cape'):del self.parts[k]
        upper=np.asarray(v4.body_rows(d));upper[:,1:3]+=.018;torso=w3.Surface(upper,clearance=.003)
        for side,lo,hi in [('L',-math.pi,0),('R',0,math.pi)]:
            self.panel('bodice_under_'+side,torso,lo,hi,.91,1.445,s.secondary if s.style=='court' else s.lining,'under',10,19)
            self.panel('bodice_'+side,torso,lo,hi,.94,lambda a:w3.neckline(a,s.neckline),s.primary,'bodice',12,21,.012)
        self.panel('bodice_inset',torso,-.26,.26,1.06,lambda a:w3.neckline(a,s.neckline)-.015,s.lining,'inset',9,8,.018)
        belt=w3.Surface(upper,clearance=.031);self.panel('belt',belt,-math.pi,math.pi,1.005,1.064,s.lining,'belt',4,33)
        for side in ('L','R'):
            for k,m in w3.sleeves(d,w3.Pattern(sleeve=s.sleeve,primary=s.primary,secondary=s.secondary),side).items():self.add(k,m)
        hem=s.hem;rows=[(hem,s.flare,s.flare*.68,.015),(.79,.238*d.hip_width,.158,.015),(.95,.193*d.hip_width,.135,.014),(1.045,.158*d.waist_width,.122,.012)]
        if hem<.55:rows.insert(1,(.58,(s.flare+.238*d.hip_width)*.5,.195,.015))
        outer=w3.Surface(rows,s.folds)
        if s.style=='court':
            self.panel('skirt',outer,-math.pi,math.pi,hem,1.04,s.secondary,'skirt',17,41);outer=w3.Surface(rows,s.folds,.026)
        opening={'ember':.55,'storm':.76,'blackthorn':.43,'imperial':.34,'court':.55,'traveler':.62}[s.style]
        for side,lo,hi,sg in [('L',-math.pi,-opening,-1),('R',opening,math.pi,1)]:
            def low(a):
                q=(a-lo)/(hi-lo); wave=np.sin(np.pi*q)**2
                shape={'ember':.095*(1-wave), 'storm':.06*np.cos(np.pi*q)**2,'blackthorn':.10*q,'imperial':.015*np.cos(2*np.pi*q)**2,'court':0,'traveler':.025*q}[s.style]
                return hem+.035+shape+s.asymmetry*(.5+.5*sg)*wave
            self.panel('identity_skirt_panel_'+side,outer,lo,hi,low,1.04,s.primary if side=='L' or s.style in ('court','imperial') else s.lining,'panel',16,25)
        if s.style!='court':
            # A tailored front tab links bodice and split panels; covers the underlayer seam.
            self.panel('identity_skirt_tab',outer,-.30,.30,lambda a: max(hem+.08,.75)+.05*(np.abs(a)/.30),1.04,s.primary,'inset',10,13,.003)
        # Decorative shaped shoulder overlays, anchored to the torso, not protective equipment.
        if s.style in ('ember','storm','imperial'):
            for side,sign in [('L',-1),('R',1)]:
                if s.style=='ember' and side=='R':continue
                a=np.linspace(sign*.45,sign*1.9,15); z=np.linspace(0,1,8)[:,None]
                bottom=1.29+.055*np.cos(a)**2; top=1.42-.02*np.abs(np.sin(a)); zz=bottom+z*(top-bottom);aa=np.broadcast_to(a,zz.shape)
                if sign<0:aa=aa[:,::-1];zz=zz[:,::-1]
                self.grid('bodice_shoulder_'+side,torso.xyz(zz,aa,.028),s.lining if s.style=='storm' else s.primary,'inset')
        if s.cape:
            u=np.linspace(1,0,15 if s.detail=='hero' else 10)[:,None];a=np.linspace(-1,1,25 if s.detail=='hero' else 17)[None,:]
            width={'ember':.20,'storm':.15,'blackthorn':.12,'imperial':.24,'court':.20,'traveler':.20}[s.style]; length={'ember':.52,'storm':.70,'blackthorn':.36,'imperial':.40,'court':.48,'traveler':.45}[s.style]; x=a*(.10+width*u)+(.10*u if s.style=='blackthorn' else 0);y=.088+.10*u+.037*(1-a*a)+.012*u*np.cos(a*3*np.pi);z=1.39-length*u+.045*a*a+s.asymmetry*u*a;self.grid('cape',np.stack(np.broadcast_arrays(x,y,z),-1),s.lining if s.style=='imperial' else s.primary,'cape')
        return self.parts
    def export(self,raw):
        g=motion.GLB(raw);doc=g.g
        for node in doc['nodes']:
            name=node.get('name')
            if 'mesh' not in node or name not in self.uv:continue
            buf=io.BytesIO();Image.fromarray(self.textures[name]).save(buf,format='PNG',optimize=True);data=buf.getvalue();g.bin.extend(b'\0'*((-len(g.bin))%4));off=len(g.bin);g.bin.extend(data)
            vi=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(data)})
            images=doc.setdefault('images',[]);ii=len(images);images.append({'name':name+'_embroidered','bufferView':vi,'mimeType':'image/png'})
            textures=doc.setdefault('textures',[]);ti=len(textures);textures.append({'source':ii})
            mats=doc['materials'];mi=len(mats);mats.append({'name':'Wardrobe4_'+name,'doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':ti},'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':{'silk':.49,'linen':.88,'wool':.94,'leather':.68}[self.spec.material]}})
            for prim in doc['meshes'][node['mesh']]['primitives']:
                assert doc['accessors'][prim['attributes']['POSITION']]['count']==len(self.uv[name]);prim['attributes']['TEXCOORD_0']=g.accessor(self.uv[name],'VEC2',5126,34962);prim['material']=mi
        for node in doc['nodes']:
            if node.get('name','').startswith('sleeve_skin_'):
                for prim in doc['meshes'][node['mesh']]['primitives']:prim['material']=0
        return g.finish()

def build(character,spec,out):
    d,i=identity.load(json.loads(Path(character).read_text()));base,d,_,_=identity.generate(d,i);c=Composer(d,spec);parts=c.build(base);b,w,t=rc.bind(parts,d)
    report=w2.check(parts,d,b,w,t,w2.Pattern(material=spec.material));report['costume']=asdict(spec);report['textured_panels']=len(c.uv);report['identity_preserved']=all(k in parts and np.array_equal(m.vertices,parts[k].vertices) for k,m in base.items() if k.startswith(('face','iris','pupil','hair','bang','body_core','neck')))
    raw=c.export(rc.append_performance(p.export(parts,d,b,w,t,spec.material),rc.DEMO,1.8));report['clips']=len(motion.GLB(raw).g['animations']);report['sha256']=rc.digest(raw)
    out=Path(out);out.mkdir(parents=True,exist_ok=True);(out/'character.glb').write_bytes(raw);(out/'report.json').write_text(json.dumps(report,indent=2));(out/'pattern.json').write_text(json.dumps({'units':'m','note':'approximate flattened outlines, not physically solved or verified sewing patterns','panels':c.patterns},indent=2));td=out/'textures';td.mkdir(exist_ok=True)
    for name,tex in c.textures.items():Image.fromarray(tex).save(td/(name+'.png'))
    lighting={**harmony.PROFILE['preview'],'shadow_floor':.67,'direction':[-.48,-.72,.55],'fabric_gloss':{'silk':1.8,'linen':.6,'wool':.4,'leather':.9}[spec.material]};tex={k:(c.uv[k],v) for k,v in c.textures.items()};im=Image.new('RGB',(900,342),'#222932');draw=ImageDraw.Draw(im)
    for idx,(ang,name) in enumerate([(0,'FRONT'),(40,'THREE-QUARTER'),(180,'BACK')]):
        im.paste(render(parts,ang,300,frame=(2.02*d.stature,.89*d.stature),lighting=lighting,textures=tex),(300*idx,0));draw.text((300*idx+12,308),name,fill='white')
    draw.text((12,325),f'{spec.style.upper()} / {report["triangles"]:,} triangles / {len(c.uv)} UV fabric panels',fill='#c9d0d8');im.save(out/'inspection.jpg',quality=94)
    render(parts,25,480,frame=(1.26*d.stature,1.02*d.stature),lighting=lighting,textures=tex).save(out/'costume_detail.jpg',quality=95);return report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--character',required=True);ap.add_argument('--pattern',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();print(json.dumps(build(a.character,Costume(**json.loads(Path(a.pattern).read_text())),a.out),indent=2))
if __name__=='__main__':main()
