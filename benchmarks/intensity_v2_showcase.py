"""Six offline schematic animatics. NOT final characters, Blender output or art approval."""
import argparse
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import time
from PIL import Image, ImageDraw
from studio.intensity_forge_v2 import compile_plan, inspect, cache_plan

CASES = [('radawn-pursuit','pursuit','amber'),('blackthorn-encounter','encounter','violet'),
         ('veridian-awakening','spirit','azure'),('cataclysm','spectacle','amber'),
         ('city-in-chaos','crowd','violet'),('the-final-moment','emotion','azure')]
PALETTES={'amber':(248,175,96),'azure':(83,201,230),'violet':(187,137,247)}
W,H=480,270


def recipe(name,style,palette):
    phases=['stillness','anticipation','escalation','climax','resolution']
    counts=[20,24,32,40,28]
    return {'id':name,'style':style,'palette':palette,'fps':24,'asset_revision':'schematic-v1',
            'beats':[{'id':f'b{i}','phase':phase,'frames':n,'rate':.5 if phase=='climax' else 1}
                     for i,(phase,n) in enumerate(zip(phases,counts))]}


def draw_frame(plan, f, palette):
    """Graphic blocking only; motion follows the compiled intensity and camera layers."""
    row=plan['layers']['timeline'][f]; g=row['genome']; t=row['source_time']; style=plan['style']; a=PALETTES[palette]
    shot=next(c for c in plan['layers']['camera'] if c['start']<=f<c['end']); zoom={'close':1.4,'medium':1.1,'wide':.85,'track':1.,'reveal':1.15}[shot['framing']]
    im=Image.new('RGB',(W,H),(15,20,37)); d=ImageDraw.Draw(im); energy=g['cinematic_energy']; fx=g['vfx_intensity']; x=W/2; y=H*.52
    for k in range(100):
        c=(15+k//9,20+k//7,37+k//4); d.rectangle((0,k*2,W,k*2+2),fill=c)
    # Abstract skyline/parallax: different depths drift at different rates.
    for layer in (0,1):
        rng=random.Random(74+layer); shift=int(t*(12+layer*25)*g['perceived_speed']) if style=='pursuit' else 0
        for i in range(18):
            h=rng.randint(20,105); xx=(i*40-shift)%720-80
            d.rectangle((xx,182+layer*15-h,xx+28,202+layer*10),fill=(25+layer*10,34+layer*9,57+layer*7))
    d.rectangle((0,198,W,H),fill=(18,25,40))
    for j in range(9):
        yy=204+j*j*.9; d.line((0,yy,W,yy),fill=(31,42,60))
    # Symbolic subjects, not production character models.
    count=22 if style=='crowd' else (2 if style in ('pursuit','encounter','emotion') else 1)
    for i in range(count):
        if count>2:
            cx=25+(i%11)*43+math.sin(t*2+i)*7; cy=178+(i//11)*18; r=5
        else:
            cx=x+(i-(count-1)/2)*80*zoom; cy=180; r=12*zoom
            if style=='pursuit': cx+=math.sin(t*2+i)*22; cy+=math.sin(t*12+i)*4*g['physical_activity']
        col=a if i==0 else (164,181,211)
        d.ellipse((cx-r,cy-r*3,cx+r,cy-r),fill=col)
        d.rounded_rectangle((cx-r*.8,cy-r,cx+r*.8,cy+r*1.8),radius=max(2,int(r*.4)),fill=col)
        d.ellipse((cx-r*1.2,cy+r*2,cx+r*1.2,cy+r*2+3),fill=(8,14,28))
    # Layered magical light rings and graphic particles.
    if style in ('spirit','spectacle','encounter'):
        for i in range(5):
            r=(15+i*22+9*math.sin(t*2+i))*zoom*(.45+fx); cy=y-10
            col=tuple(int(20+(q-20)*fx*(1-i*.12)) for q in a)
            d.ellipse((x-r,cy-r*.55,x+r,cy+r*.55),outline=col,width=2)
    rng=random.Random(101)
    for i in range(int(45*fx)):
        xx=(rng.randrange(W)+t*(18+i%9))%W; yy=(rng.randrange(180)-t*(4+i%4))%180
        d.line((xx,yy,xx+2+7*energy,yy-2),fill=a,width=1)
    if style=='pursuit':
        for i in range(int(18*energy)):
            yy=35+i*9; xx=(i*79-int(t*110))%W; d.line((xx,yy,xx+20+50*energy,yy),fill=a,width=1)
    d.rectangle((0,0,W,27),fill=(10,15,26)); d.text((12,8),plan['id'].replace('-',' ').upper(),fill=(224,233,247)); d.text((W-134,8),'SCHEMATIC / NOT FINAL',fill=(160,175,193))
    d.rectangle((0,H-31,W,H),fill=(10,15,26)); d.text((12,H-24),f'{shot["beat"]} | {shot["framing"]} | {f/plan["fps"]:.2f}s',fill=(225,232,244)); d.rectangle((276,H-20,466,H-14),fill=(40,49,65)); d.rectangle((276,H-20,276+190*energy,H-14),fill=a)
    return im


def run(out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True); reports=[]; files=[]; stills=[]
    if not shutil.which('ffmpeg'): raise RuntimeError('FFmpeg required for diagnostic clips')
    for name,style,palette in CASES:
        spec=recipe(name,style,palette); start=time.perf_counter(); plan=compile_plan(spec); compiled=time.perf_counter()-start
        cache=out/'cache'/name; cold=cache_plan(plan,cache); warm=cache_plan(plan,cache); revised=cache_plan(compile_plan({**spec,'camera':'medium'}),cache)
        (out/(name+'.json')).write_text(json.dumps(spec,indent=2)); (out/(name+'-plan.json')).write_text(json.dumps(plan,separators=(',',':')))
        target=out/(name+'.mp4'); start=time.perf_counter()
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p',str(target)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for f in range(plan['frames']):
                im=draw_frame(plan,f,palette); proc.stdin.write(im.tobytes())
                if f==100: stills.append(im); im.save(out/(name+'.png'))
            proc.stdin.close()
            if proc.wait(): raise RuntimeError('FFmpeg failed')
        files.append(target); reports.append({'id':name,'frames':plan['frames'],'compile_seconds':round(compiled,5),'preview_seconds':round(time.perf_counter()-start,3),'cold':cold,'warm':warm,'camera_revision':revised,'inspection':inspect(plan)})
    sheet=Image.new('RGB',(W*2,H*3));
    for i,im in enumerate(stills): sheet.paste(im,((i%2)*W,(i//2)*H))
    sheet.save(out/'contact-sheet.png')
    listing=out/'concat.txt'; listing.write_text(''.join("file '"+f.name+"'\n" for f in files)); subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(listing),'-c','copy',str(out/'showcase.mp4')],check=True)
    (out/'report.json').write_text(json.dumps(reports,indent=2)); return reports


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('out'); print(json.dumps(run(p.parse_args().out),indent=2))
