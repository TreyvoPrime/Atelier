"""AUREL integrated review and independent stationary-region temporal repair."""
import argparse
import json
from pathlib import Path
from production.anime_look import compare
from studio.aurel_cinema import Extension
from studio.aurel_motion import deflicker,exposure_schedule


def read(path):
    if path.stat().st_size>2_000_000: raise ValueError('Recipe exceeds byte budget')
    return json.loads(path.read_text(encoding='utf8'))


def repair(args):
    import numpy as np
    from PIL import Image
    def rgb(path):
        with Image.open(path) as im:
            if im.mode!='RGB': raise ValueError('Expected RGB PNG')
            return np.array(im)
    with Image.open(args.mask) as im:
        if im.mode not in ('1','L'): raise ValueError('Expected binary stationary mask')
        mask=np.array(im)
        if not np.all((mask==0)|(mask==255)) and im.mode!='1': raise ValueError('Mask must be binary')
        mask=mask.astype(bool)
    result,report=deflicker(rgb(args.previous),rgb(args.current),rgb(args.following),mask)
    with args.output.open('xb') as f: Image.fromarray(result).save(f,format='PNG')
    return {**report,'state':'unapproved_temporal_repair'}


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('compare'); a.add_argument('stage',type=Path); a.add_argument('recipe',type=Path); a.add_argument('output',type=Path); a.add_argument('frames',type=int,nargs='+')
    a=s.add_parser('repair')
    for name in ('previous','current','following','mask','output'): a.add_argument(name,type=Path)
    a.add_argument('--stationary-same-shot',action='store_true',required=True)
    a=s.add_parser('exposures'); a.add_argument('start',type=int); a.add_argument('end',type=int); a.add_argument('--step',type=int,default=2); a.add_argument('--protect',type=int,action='append',default=[])
    args=p.parse_args()
    if args.command=='compare':
        recipe=read(args.recipe)
        if set(recipe)!={'look','cinema'}: raise ValueError('Expected look and cinema recipes')
        result=compare(args.stage,recipe['look'],args.output,args.frames,extension=Extension(recipe['cinema']))
    elif args.command=='repair': result=repair(args)
    else: result={'exposures':exposure_schedule(args.start,args.end,args.step,args.protect),'state':'authoring_plan_only'}
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
