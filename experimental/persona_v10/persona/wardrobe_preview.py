"""CPU orthographic z-buffer diagnostic renderer, not Blender/cel-shading validation."""
import math
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_dilation

def render(parts,angle,size=440,close=False,wire=False,lighting=None,frame=None,textures=None):
    theta=math.radians(angle); c,s=math.cos(theta),math.sin(theta)
    lighting=lighting or {}; textures=textures or {}; bg=lighting.get('background',[35,42,55]); tint=np.array(lighting.get('tint',[1,1,1])); pix=np.full((size,size,3),bg,dtype=np.uint8);depth=np.full((size,size),np.inf)
    scale=size/(frame[0] if frame else (.65 if close else 1.22)); cz=frame[1] if frame else (1.67 if close else 1.43)
    for name,m in parts.items():
        v=m.vertices; vv=np.column_stack((c*v[:,0]+s*v[:,1],-s*v[:,0]+c*v[:,1],v[:,2])); px=np.column_stack((size/2+vv[:,0]*scale,size/2-(vv[:,2]-cz)*scale));
        col=np.asarray(m.visual.vertex_colors[:,:3],dtype=float)*tint
        norms=m.face_normals; light=np.array(lighting.get('direction',[-.3,-.8,.5]),dtype=float); light/=np.linalg.norm(light)
        shades=np.where(norms@light>.30,1.0,np.where(norms@light>-.10,.83,.66)); smooth=name in ('face','neck','tunic') or name.startswith(('bodice','sleeve','palm','finger','thumb','skirt','overskirt','boot','ear','hair','bang','lip','upper_lid','lower_lid','brow','lapel','collar','fastener')); vertex_light=m.vertex_normals@light if smooth else None
        # Preserve painted eye colors; shade the other surfaces with stylized bands.
        eye=name.startswith(('eye_white','iris','pupil','glint'))
        vertex_light=m.vertex_normals@light
        view=np.array([s,-c,0.]); half=light+view;half/=max(np.linalg.norm(half),1e-8)
        vertex_rim=1-np.clip(m.vertex_normals@view,0,1);vertex_spec=np.clip(m.vertex_normals@half,0,1)
        for ix,face in enumerate(m.faces):
            a,b,d=px[face]; lo=np.maximum(np.floor(np.min([a,b,d],axis=0)).astype(int),0); hi=np.minimum(np.ceil(np.max([a,b,d],axis=0)).astype(int),size-1)
            if np.any(lo>hi):continue
            den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
            if abs(den)<1e-9:continue
            X,Y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5)
            u=((b[1]-d[1])*(X-d[0])+(d[0]-b[0])*(Y-d[1]))/den; w=((d[1]-a[1])*(X-d[0])+(a[0]-d[0])*(Y-d[1]))/den; q=1-u-w
            z=u*vv[face[0],1]+w*vv[face[1],1]+q*vv[face[2],1]; sl=np.s_[lo[1]:hi[1]+1,lo[0]:hi[0]+1]; D=depth[sl];mask=(u>=0)&(w>=0)&(q>=0)&(z<D)
            D[mask]=z[mask];p=pix[sl];
            if not mask.any():continue
            weights=np.stack((u[mask],w[mask],q[mask]),axis=-1);base=weights@col[face]
            if name in textures:
                uv,tex=textures[name]; coords=weights@uv[face]; xx=np.clip(np.rint(coords[:,0]*(tex.shape[1]-1)).astype(int),0,tex.shape[1]-1); yy=np.clip(np.rint(coords[:,1]*(tex.shape[0]-1)).astype(int),0,tex.shape[0]-1); base=base*tex[yy,xx,:3]/255.
            if eye: color=base
            else:
                n=weights@vertex_light[face]; mid=np.clip((n+.20)/.14,0,1);lit=np.clip((n-.25)/.18,0,1);floor=lighting.get("shadow_floor",.66);shade=floor+(1-floor)*(.44*mid+.56*lit)
                tint2=np.array(lighting.get("shadow_skin",[1.02,.85,.94])) if name.startswith(('face','neck','ear','palm','finger','thumb','lip','sleeve_skin_')) else np.array(lighting.get("shadow_other",[.88,.88,1.04]));color=base*shade[:,None]*(tint2+(1-tint2)*lit[:,None])
                hair=name.startswith(('hair_','bang_'));skin=name.startswith(('face','neck','ear','palm','finger','thumb','lip','sleeve_skin_'))
                metal=any(x in name for x in ('buckle','brooch','trim','edge','earring','flower_center'))
                spec=(weights@vertex_spec[face])**(18 if metal else 8 if hair else 13)
                rim=(weights@vertex_rim[face])**4 * np.clip((n+.3)/1.3,0,1)
                color+=spec[:,None]*np.array([30,24,16] if metal else [15,11,20] if hair else [4,3,3] if skin else [7,6,8])* (lighting.get('fabric_gloss',1.) if not (metal or hair or skin) else 1.)
                color+=rim[:,None]*np.array([8,10,15] if not skin else [6,4,5])
            p[mask]=np.clip(color,0,255)
            if wire: p[mask & (np.minimum(np.minimum(u,w),q)<.08)]=[200,205,215]
    if not wire:
        fg=np.isfinite(depth);edge=binary_dilation(fg,iterations=max(1,round(size/480)))&~fg;pix[edge]=lighting.get("outline",[23,19,32])
    return Image.fromarray(pix)

def sheet(parts,path):
    tiles=[(0,False,False,'FRONT'),(45,False,False,'3/4'),(90,False,False,'PROFILE'),(180,False,False,'BACK'),(0,True,False,'FACE'),(0,True,True,'FACE TOPOLOGY')]; size=360
    img=Image.new('RGB',(size*3,(size+28)*2),'#161c28');draw=ImageDraw.Draw(img)
    for i,(a,close,w,label) in enumerate(tiles):
        x=(i%3)*size;y=(i//3)*(size+28);img.paste(render(parts,a,size,close,w),(x,y));draw.text((x+12,y+size+8),label,fill='white')
    img.save(path)
