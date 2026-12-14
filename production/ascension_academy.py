"""Persistent camera preference lifecycle. No fabricated labels or automatic approval."""
import argparse
import json
from pathlib import Path
from studio.ascension_camera import digest
from studio.ascension_support import camera_experiments, fit_camera, predict_camera


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def new(path,value):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False)


def create(root,groups):
    catalog=camera_experiments(groups)
    if sum(g['split']=='train' for g in catalog.values())<2 or not any(g['split']=='holdout' for g in catalog.values()):
        raise ValueError('Need two training groups and a separate holdout group')
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    new(root/'catalog.json',catalog)
    (root/'labels').mkdir()
    return catalog


def labels(root):
    return [read(p) for p in sorted((Path(root)/'labels').glob('*.json'))]


def choose(root,group,winner,loser,reviewer,evidence):
    root=Path(root);catalog=read(root/'catalog.json');g=catalog[group]
    if winner==loser or not {winner,loser}<=set(g['candidates']) or not reviewer.strip() or not evidence.strip():
        raise ValueError('Require distinct candidates, reviewer and comparison evidence')
    if g['split']=='holdout':
        pred=read(root/'predictions.json') if (root/'predictions.json').is_file() else None
        if not pred or pred['catalog_key']!=digest(catalog):
            raise ValueError('Freeze valid predictions before holdout feedback')
    key=digest([group,*sorted((winner,loser))])
    r={'group':group,'winner':winner,'loser':loser,'reviewer':reviewer,'evidence':evidence}
    new(root/'labels'/(key+'.json'),r)
    return r


def freeze(root):
    root=Path(root);catalog=read(root/'catalog.json');records=labels(root)
    if (root/'predictions.json').exists() or any(catalog[r['group']]['split']=='holdout' for r in records):
        raise ValueError('Predictions already frozen or holdout feedback present')
    model=fit_camera(catalog,records)
    prediction=predict_camera(catalog,model)
    # Snapshot model and prediction together, atomically exclusive creation.
    new(root/'predictions.json',{**prediction,'model':model,'training_label_key':digest(records)})
    return prediction


def grade(root):
    root=Path(root);catalog=read(root/'catalog.json');p=read(root/'predictions.json')
    if p['catalog_key']!=digest(catalog) or p['model_key']!=digest(p['model']):
        raise ValueError('Changed catalog or model')
    if predict_camera(catalog,p['model'])['scores']!=p['scores']:
        raise ValueError('Changed predictions')
    n=correct=ties=0
    for r in labels(root):
        if catalog[r['group']]['split']!='holdout':continue
        s=p['scores'][r['group']];d=s[r['winner']]-s[r['loser']]
        n+=1;correct+=d>1e-10;ties+=abs(d)<=1e-10
    return {'comparisons':n,'correct':correct,'ties':ties,'accuracy':correct/n if n else None,'scope':'held-out pairwise preferences, not artistic certification'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('create','choose','freeze','grade'))
    p.add_argument('--out',required=True);p.add_argument('--groups');p.add_argument('--group')
    p.add_argument('--winner');p.add_argument('--loser');p.add_argument('--reviewer');p.add_argument('--evidence')
    a=p.parse_args()
    if a.command=='create':
        if not a.groups:p.error('create requires --groups')
        r=create(a.out,read(a.groups))
    elif a.command=='choose':
        if not all((a.group,a.winner,a.loser,a.reviewer,a.evidence)):p.error('choose requires comparison fields')
        r=choose(a.out,a.group,a.winner,a.loser,a.reviewer,a.evidence)
    else:r={'freeze':freeze,'grade':grade}[a.command](a.out)
    print(json.dumps(r,indent=2))
