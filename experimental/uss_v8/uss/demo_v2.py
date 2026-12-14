"""Synthetic geometric test assets only, never a Sona generation claim."""
import argparse,json
from pathlib import Path
from .core import Ledger,Bus,file_hash,digest
from .collaboration import register_collaboration,contract,write_report

def demo(root,locked=False):
    import trimesh
    root=Path(root);root.mkdir(parents=True,exist_ok=False);l=Ledger(root/'demo.sqlite');b=Bus(l);register_collaboration(b)
    def asset(owner,name,extents,meta,deps=()):
        folder=root/owner;folder.mkdir();p=folder/name;trimesh.creation.box(extents=extents).export(p)
        return l.register({'root':str(folder.resolve()),'owner':owner,'source_revision':'synthetic-fixture','files':{name:file_hash(p)},'metadata':meta,'dependencies':list(deps)})
    sd=digest({'fixture':'same character recipe'})
    p=asset('Persona','character.glb',[.45,1.7,.32],{'spec_digest':sd})
    w=asset('Wardrobe','character.glb',[.55,1.72,.38],{'spec_digest':sd,'report':{'fixture':True}},[p['id']])
    e=asset('Buildsona','environment.glb',[3,3,3],{'doors':[{'id':'narrow','clear_frame_width':.8,'clear_frame_height':2.0},{'id':'wide','clear_frame_width':1.6,'clear_frame_height':2.4}]})
    f=asset('Fursona','creature.ply',[.6,.9,1.1],{})
    c=contract(l,e['id'],'environment.glb','Y-up GLB','Buildsona')
    wr=b.request('USS','v2.wardrobe.review',{'character':p['id'],'dressed':w['id']},'fixture','scene')
    result=b.request('USS','v2.route.negotiate',{'environment':e['id'],'creature':f['id'],'filename':'creature.ply','preferred_door':'narrow','margin_m':.05,'allow_alternate_door':not locked,'max_proposals':8},'fixture','scene')
    report={'classification':'synthetic geometry fixture; no native Sona calls; doorway dimensions authored not measured in fixture environment mesh','assets':[p['id'],w['id'],e['id'],f['id']],'environment_geometry':c['geometry'],'wardrobe':wr,'route':result,'trace':l.trace(),'production_approved':False}
    write_report(root/'report.json',report);l.db.close();return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=demo(a.out);print(json.dumps(r['route'],indent=2))
