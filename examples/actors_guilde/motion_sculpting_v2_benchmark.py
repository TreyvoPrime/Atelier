"""CPU benchmark and synthetic diagnostic (not an ERD asset)."""
import json, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
root=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(root),str(root/'tests')]
from test_motion_sculpting_v2 import fixture
from director.motion_sculpting_v2 import length
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=False)
report={'scope':'synthetic closed cylindrical mesh; CPU, no rendering','scaling':[],'profiles':{}}
for rows,cols in [(50,100),(100,200),(200,250),(250,400)]:
    t=time.perf_counter(); f,v=fixture(rows,cols); setup=time.perf_counter()-t; z=np.zeros_like(v); state=z; prev=z; times=[]
    for _ in range(5):
        t=time.perf_counter(); p,state,prev,r=f.step(v,[[0,0,.4]],[[1.2,0,0]],[[0,1.8,0]],state,prev,1/30); times.append(time.perf_counter()-t)
    retained=sum(a.nbytes for a in vars(f).values() if isinstance(a,np.ndarray))
    report['scaling'].append({'vertices':len(v),'triangles':len(f.faces),'setup_ms':round(setup*1000,2),'step_median_ms':round(float(np.median(times))*1000,2),'retained_field_mib':round(retained/2**20,2),**r})
f,v=fixture(18,28); frames=300; fps=30; variants={'Kordian':.85,'Rosery':.45,'Flamora':1.6}; tracks={}
for name,intensity in variants.items():
    state=np.zeros_like(v); prev=state.copy(); track=[]; metrics=[]
    for i in range(frames):
        t=i/fps; envelope=np.sin(np.pi*min(t/3,1))**2 if t<3 else (np.sin(np.pi*(t-4)/3)**2 if 4<t<7 else 0)
        p,state,prev,r=f.step(v,[[0,0,.4]],[[1.5*envelope*np.sin(t*3),0,0]],[[0,2.2*envelope*np.cos(t*3),0]],state,prev,1/fps,intensity)
        track.append(p); metrics.append(r)
    tracks[name]=np.array(track); report['profiles'][name]={'intensity':intensity,'max_displacement_m':max(r['peak_m'] for r in metrics),'maximum_volume_change':max(r['volume_change'] for r in metrics),'max_edge_change':max(r['edge_change'] for r in metrics),'protected_drift_m':float(length(tracks[name][:,f.lock]-v[f.lock]).max()),'final_displacement_m':metrics[-1]['peak_m'],'backtracked_frames':sum(r['scale']<1 for r in metrics)}
np.savez_compressed(out/'synthetic-review.npz',vertices=v,triangles=f.faces,locked=f.lock,fps=fps,**tracks)
font=ImageFont.load_default(size=19); small=ImageFont.load_default(size=14); images=[]
for i in range(0,frames,3):
    im=Image.new('RGB',(960,440),'#101827'); d=ImageDraw.Draw(im); d.text((24,14),'MOTION SCULPTING V2  /  ADAPTIVE DEFORMATION FIELDS',font=font,fill='#edf2f7'); d.text((24,43),'Synthetic mesh diagnostic • same geometry and drivers • not character artwork',font=small,fill='#b4c3d8')
    for j,(name,pts) in enumerate([('SOURCE',v),*((k,tracks[k][i]) for k in variants)]):
        cx=120+240*j; d.text((cx-72,85),name.upper(),font=font,fill='#edf2f7'); xy=np.column_stack([cx+200*pts[:,0]+65*pts[:,1],365-240*pts[:,2]+22*pts[:,1]])
        for a,b in f.edges:
            d.line([tuple(xy[a]),tuple(xy[b])],fill='#7186a8' if name=='SOURCE' else '#48c7b0',width=1)
        for a in np.flatnonzero(f.lock)[::4]:
            x,y=xy[a]; d.ellipse((x-2,y-2,x+2,y+2),fill='#ffd685')
    d.text((24,405),f'Time {i/fps:04.1f}s  |  Gold: protected vertices  |  Teal: flexible geometry',font=small,fill='#b4c3d8'); images.append(im)
images[0].save(out/'motion-comparison.gif',save_all=True,append_images=images[1:],duration=100,loop=0)
(out/'benchmark-results.json').write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
