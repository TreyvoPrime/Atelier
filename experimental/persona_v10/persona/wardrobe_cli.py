"""Generate a single custom outfit without rebuilding the artist's base specifications."""
import argparse,json,hashlib
from pathlib import Path
from . import performance as p, motion
from .run_v9 import build,evaluate,sheet

def main():
    a=argparse.ArgumentParser();a.add_argument('--character',type=Path,required=True);a.add_argument('--wardrobe',type=Path,required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args()
    spec=p.Wardrobe(**json.loads(args.wardrobe.read_text())).validate();parts,d,i,b,w,t=build(args.character,spec);args.out.mkdir(parents=True,exist_ok=False)
    raw=p.export(parts,d,b,w,t,spec.material);(args.out/'character_rigged.glb').write_bytes(raw);rep=evaluate(parts,d,b,w,t,spec);rep.update(glb_sha256=hashlib.sha256(raw).hexdigest(),animation_clips=len(motion.GLB(raw).g['animations']));(args.out/'report.json').write_text(json.dumps(rep,indent=2));frame=(2.02*d.stature,.89*d.stature);sheet([(parts,a,frame,n) for a,n in [(0,'FRONT'),(40,'3/4'),(180,'BACK')]],args.out/'wardrobe.jpg',320)
if __name__=='__main__':main()
