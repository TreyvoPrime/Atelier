"""Local Ascension planning CLI. Does not run arbitrary commands or upload files."""
import argparse
import json
from pathlib import Path
from studio import ascension as a


def camera_academy():
    groups={}
    for name,split,bounds in (
        ('wide-set','train',[[0,0,0],[3,2,2]]),
        ('portrait','train',[[0,0,1],[.5,.4,1.8]]),
        ('new-subject','holdout',[[1,2,0],[1.8,2.5,1.5]])):
        candidates=a.camera_candidates(bounds,scale='wide' if name=='wide-set' else 'medium')
        groups[name]={'split':split,'candidates':{c['id']:c['features'] for c in candidates if not c['cropped'] and c['occlusion_fraction']==0},'proposals':candidates}
    return groups


def grade(groups,snapshot,labels):
    if snapshot['catalog_hash']!=a.digest(groups):
        raise ValueError('Catalog changed after prediction')
    correct=total=ties=0; seen=set()
    for row in labels:
        if groups[row['group']]['split']!='holdout':
            raise ValueError('Grade held-out groups only')
        winner,loser=row['winner'],row['loser']
        key=(row['group'],*sorted((winner,loser)))
        if winner==loser or key in seen:
            raise ValueError('Invalid examination comparison')
        seen.add(key)
        scores=snapshot['scores'][row['group']]
        delta=scores[winner]-scores[loser]
        total+=1; correct+=delta>1e-9; ties+=abs(delta)<=1e-9
    return {'correct':correct,'total':total,'ties':ties,'accuracy':correct/total if total else None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    def cmd(name,inputs,output=False):
        c=sub.add_parser(name)
        for item in inputs: c.add_argument(item)
        if output: c.add_argument('--out',required=True)
        return c
    cmd('compile',['spec'],True)
    cmd('ready',['plan','receipts'])
    c=cmd('visual',['image']); c.add_argument('--mask'); c.add_argument('--baseline')
    cmd('camera',['spec'],True)
    cmd('academy-generate',[],True)
    cmd('academy-fit',['catalog','labels'],True)
    cmd('academy-predict',['catalog','model'],True)
    cmd('academy-grade',['catalog','predictions','labels'])
    cmd('remember',['root','record'])
    cmd('recall',['root','production','category'])
    args=p.parse_args(); c=args.command
    if c=='compile': result=a.compile_production(a.read(args.spec))
    elif c=='ready': result=a.ready_jobs(a.read(args.plan),a.read(args.receipts))
    elif c=='visual':
        result=a.visual_metrics(args.image,args.mask)
        if args.baseline: result={'metrics':result,'comparison':a.compare_visual(a.visual_metrics(args.baseline,args.mask),result)}
    elif c=='camera': result=a.camera_candidates(**a.read(args.spec))
    elif c=='academy-generate': result=camera_academy()
    elif c=='academy-fit': result=a.fit_preferences(a.read(args.catalog),a.read(args.labels))
    elif c=='academy-predict': result=a.freeze_predictions(a.read(args.catalog),a.read(args.model))
    elif c=='academy-grade': result=grade(a.read(args.catalog),a.read(args.predictions),a.read(args.labels))
    elif c=='remember': result={'key':a.remember(args.root,a.read(args.record))}
    else: result=a.recall(args.root,args.production,args.category)
    if hasattr(args,'out'):
        a.write_new(args.out,result); print('Wrote',args.out)
    else: print(json.dumps(result,indent=2))


if __name__=='__main__': main()
