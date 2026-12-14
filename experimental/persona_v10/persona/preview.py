"""CPU orthographic z-buffer diagnostic renderer, not Blender/cel-shading validation."""
import math
import numpy as np
from PIL import Image,ImageDraw

def render(parts,angle,size=440,close=False,wire=False,lighting=None,frame=None):
    theta=math.radians(angle); c,s=math.cos(theta),math.sin(theta)
    lighting=lighting or {}; bg=lighting.get('background',[35,42,55]); tint=np.array(lighting.get('tint',[1,1,1])); pix=np.full((size,size,3),bg,dtype=np.uint8);depth=np.full((size,size),np.inf)
    scale=size/(frame[0] if frame else (.65 if close else 1.22)); cz=frame[1] if frame else (1.67 if close else 1.43)
    for name,m in parts.items():
        v=m.vertices; vv=np.column_stack((c*v[:,0]+s*v[:,1],-s*v[:,0]+c*v[:,1],v[:,2])); px=np.column_stack((size/2+vv[:,0]*scale,size/2-(vv[:,2]-cz)*scale));
        col=np.asarray(m.visual.vertex_colors[0,:3],dtype=float)*tint
        norms=m.face_normals; light=np.array(lighting.get('direction',[-.3,-.8,.5]),dtype=float); light/=np.linalg.norm(light)
        shades=np.where(norms@light>.30,1.0,np.where(norms@light>-.10,.83,.66)); smooth=name in ('face','neck','tunic') or name.startswith(('bodice','sleeve','palm','finger','thumb','skirt','overskirt','boot','ear','hair','bang','lip','upper_lid','lower_lid','brow','lapel','collar','fastener')); vertex_light=m.vertex_normals@light if smooth else None
        # Thin facial patches are deliberately flat-colored diagnostic surfaces.
        if name.startswith(('eye_white','iris','pupil','glint')): shades[:]=1
        for ix,face in enumerate(m.faces):
            a,b,d=px[face]; lo=np.maximum(np.floor(np.min([a,b,d],axis=0)).astype(int),0); hi=np.minimum(np.ceil(np.max([a,b,d],axis=0)).astype(int),size-1)
            if np.any(lo>hi):continue
            den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
            if abs(den)<1e-9:continue
            X,Y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5)
            u=((b[1]-d[1])*(X-d[0])+(d[0]-b[0])*(Y-d[1]))/den; w=((d[1]-a[1])*(X-d[0])+(a[0]-d[0])*(Y-d[1]))/den; q=1-u-w
            z=u*vv[face[0],1]+w*vv[face[1],1]+q*vv[face[2],1]; sl=np.s_[lo[1]:hi[1]+1,lo[0]:hi[0]+1]; D=depth[sl];mask=(u>=0)&(w>=0)&(q>=0)&(z<D)
            D[mask]=z[mask];p=pix[sl];
            if smooth:
                vl=u*vertex_light[face[0]]+w*vertex_light[face[1]]+q*vertex_light[face[2]]; sh=.61+.39*np.clip((vl+.15)/.85,0,1); p[mask]=np.clip(sh[mask,None]*col,0,255)
            else: p[mask]=np.clip(col*shades[ix],0,255)
            if wire: p[mask & (np.minimum(np.minimum(u,w),q)<.08)]=[200,205,215]
    return Image.fromarray(pix)

def sheet(parts,path):
    tiles=[(0,False,False,'FRONT'),(45,False,False,'3/4'),(90,False,False,'PROFILE'),(180,False,False,'BACK'),(0,True,False,'FACE'),(0,True,True,'FACE TOPOLOGY')]; size=360
    img=Image.new('RGB',(size*3,(size+28)*2),'#161c28');draw=ImageDraw.Draw(img)
    for i,(a,close,w,label) in enumerate(tiles):
        x=(i%3)*size;y=(i//3)*(size+28);img.paste(render(parts,a,size,close,w),(x,y));draw.text((x+12,y+size+8),label,fill='white')
    img.save(path)
