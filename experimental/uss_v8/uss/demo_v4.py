"""Reproducible synthetic terrain and placement study; not native Sona output."""
import argparse,json
from pathlib import Path
from .core import Ledger,Bus,file_hash
from .harmony import set_style,register_harmony
from .collaboration import write_report

STYLE={'name':'Radawn review palette','palette':['#77875B','#B8AA91','#6B5440'],'max_slope_deg':22,'plant_ground_tolerance_m':.03,'foundation_tolerance_m':.25}

def demo(root,locked=False):
    import trimesh,numpy as np
    from PIL import Image,ImageDraw
    root=Path(root);root.mkdir(parents=True,exist_ok=False);l=Ledger(root/'demo.sqlite');b=Bus(l);register_harmony(b)
    production,scene='roses-review','courtyard';set_style(l,production,scene,0,STYLE)
    def asset(owner,name,mesh,meta):
        d=root/owner;d.mkdir();p=d/name;mesh.export(p)
        return l.register({'root':str(d.resolve()),'owner':owner,'source_revision':'synthetic-review-fixture','files':{name:file_hash(p)},'metadata':{**meta,'scope':[production,scene]},'dependencies':[]})
    vertices=np.array([[x,y,.08*x+.03*y] for y in range(11) for x in range(11)],float);faces=[]
    for y in range(10):
        for x in range(10):
            i=y*11+x;faces.extend([[i,i+1,i+12],[i,i+12,i+11]])
    t=asset('Terrasona','terrain.ply',trimesh.Trimesh(vertices=vertices,faces=faces,process=False),{'mesh':'terrain.ply'})
    # Building mesh and vegetation proxy geometry are illustrative; authored placement metadata drives constraints.
    a=asset('Buildsona','building.ply',trimesh.creation.box(extents=[2,2,2]),{'footprints':[{'id':'house','rect':[3,3,5,5],'base_z':1.5}]})
    v=asset('Vegasona','tree.ply',trimesh.creation.cone(radius=.4,height=2),{'plants':[{'id':'tree-a','xyz':[4,4,1.2],'radius_m':.4},{'id':'tree-b','xyz':[7,2,1.2],'radius_m':.4},{'id':'tree-c','xyz':[2,7,.37],'radius_m':.4},{'id':'tree-d','xyz':[8,8,.88],'radius_m':.4}]})
    r=b.request('USS','v4.environment.harmony',{'terrain':t['id'],'architecture':a['id'],'vegetation':v['id'],'allow_repair':not locked,'max_shift_m':3,'roads':[[6,0,8,5]]},production,scene)
    report={'classification':'synthetic terrain mesh and authored footprint/anchor study; no native generator calls','result':r,'trace':l.trace(),'metrics':{'plants_before_invalid':sum(not p['before_valid'] for p in r['plants']),'plants_after_unresolved':sum(p['status']=='unresolved' for p in r['plants']),'changed_plants':sum(p['changed'] for p in r['plants']),'assistance_requests':sum(x['kind']=='ASSISTANCE_REQUEST' for x in l.trace()),'terrain_triangles':len(faces)},'production_approved':False}
    write_report(root/'report.json',report);l.db.close()
    im=Image.new('RGB',(1000,590),'#F6F4EF');d=ImageDraw.Draw(im)
    from PIL import ImageFont
    try:
        font=ImageFont.truetype('DejaVuSans.ttf',18);head=ImageFont.truetype('DejaVuSans-Bold.ttf',23)
    except OSError:
        font=ImageFont.load_default(size=18);head=ImageFont.load_default(size=23)
    d.text((30,20),'USS V4 | Static environmental placement study',fill='#25342B',font=head)
    d.text((30,53),'Synthetic geometry • authored footprint constraints • not a cinematic render',fill='#4C5C51',font=font)
    for off,after in [(30,False),(530,True)]:
        d.text((off,94),'AFTER — candidate' if after else 'BEFORE — original',fill='#25342B',font=head)
        def xy(x,y):return (off+40*x,535-40*y)
        d.rectangle((*xy(0,10),*xy(10,0)),fill='#DDE6CE',outline='#677961',width=2)
        for i in range(11):
            d.line([xy(i,0),xy(i,10)],fill='#C2D2B2');d.line([xy(0,i),xy(10,i)],fill='#C2D2B2')
        for rr in r['roads']:d.rectangle((*xy(rr[0],rr[3]),*xy(rr[2],rr[1])),fill='#D6BE96')
        for f in r['footprints']:
            q=f['rect'];d.rectangle((*xy(q[0],q[3]),*xy(q[2],q[1])),fill='#88735B',outline='#554737',width=2)
        for p in r['plants']:
            pos=p['candidate_xyz'] if after else p['before_xyz'];
            if pos is None:continue
            x,y=xy(*pos[:2]);radius=40*p['radius_m'];color='#28774C' if after or p['before_valid'] else '#B84138';d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=color,outline='#25342B',width=1);d.text((x+radius+2,y-10),p['id'][-1].upper(),fill='#25342B',font=font)
    d.text((30,554),'Brown: building   •   Tan: road   •   Green: compatible   •   Red: invalid',fill='#25342B',font=font)
    im.save(root/'placement-review.png');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--locked',action='store_true');a=p.parse_args();r=demo(a.out,a.locked);print(json.dumps(r['metrics'],indent=2))
