import json,time,sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root)); sys.path.insert(0,str(root/'tests'))
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/motion-sculpting-v1-benchmark')
out.mkdir(parents=True,exist_ok=False)
from test_motion_sculpting import fixture
from director.motion_sculpting import sculpt,Genome,norm
from PIL import Image,ImageDraw,ImageFont
r,q,x=fixture(); profiles={'Kordian':Genome(.8,3,1),'Rosery':Genome(.45,4,.75),'Flamora':Genome(1.5,6,1.2)}
report={}; results={}
for name,g in profiles.items():
    times=[]
    for _ in range(20):
        start=time.perf_counter(); a,m=sculpt(r,q,x,30,g); times.append(time.perf_counter()-start)
    results[name]=m; report[name]={k:v for k,v in m.items() if k not in ('original','positions')}; report[name]['median_ms']=round(1000*float(np.median(times)),3)
    report[name]['peak_joint_displacement_m']=float(norm(m['positions']-m['original']['positions']).max())
(out/'benchmark-results.json').write_text(json.dumps({'fixture':'synthetic six-joint rig, not production character','frames':len(q),'fps':30,'profiles':report},indent=2))
# Side-by-side simple diagnostic, no claim of character render.
frames=[]; font=ImageFont.load_default(size=16); small=ImageFont.load_default(size=12)
for i in range(len(q)):
    im=Image.new('RGB',(900,360),'#111827'); d=ImageDraw.Draw(im); d.text((24,15),'MOTION SCULPTING V1 / SYNTHETIC RIG DIAGNOSTIC',font=font,fill='#e5e7eb'); d.text((24,39),'Same source motion • identical projection • not production artwork',font=small,fill='#9ca3af')
    for k,(label,pts) in enumerate([('SOURCE',results['Flamora']['original']['positions']),('KORDIAN PROFILE',results['Kordian']['positions']),('FLAMORA PROFILE',results['Flamora']['positions'])]):
        cx=150+300*k; d.text((cx-105,75),label,font=font,fill='#d1d5db'); d.line((cx-125,306,cx+125,306),fill='#4b5563',width=2)
        pix=[(cx+125*p[0],306-125*p[2]) for p in pts[i]]
        for j,parent in enumerate(r.parents[1:],1): d.line((*pix[parent],*pix[j]),fill='#60a5fa' if k==0 else '#fbbf24',width=6)
        for px,py in pix: d.ellipse((px-5,py-5,px+5,py+5),fill='#f3f4f6')
    d.text((24,333),f'Frame {i+1:03d}/{len(q)}  |  30 fps  |  foot position locked',font=small,fill='#9ca3af'); frames.append(im)
frames[0].save(out/'motion-comparison.gif',save_all=True,append_images=frames[1:],duration=33,loop=0)
print(json.dumps(report,indent=2))
