"""Compare matched Genesis IV native benchmark evidence; never approve artwork."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
from forge.surface_memory import digest


def file_hash(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def load_review(folder):
    root=Path(folder)
    plan=json.loads((root/'plan.json').read_text(encoding='utf-8'))
    report=json.loads((root/'native-report.json').read_text(encoding='utf-8'))
    if report['plan_digest']!=digest(plan) or report['stage_sha256']!=file_hash(root/'city.blend'):
        raise ValueError('Changed plan or stage evidence')
    if report['native_buildings']!=plan['building_count']+len(plan['landmarks']):
        raise ValueError('Incomplete native build')
    if not report['validation'] or not all(r['validation']['passed'] for r in report['validation']):
        raise ValueError('Native validation not passed')
    ids=[c['id'] for c in plan['cameras']]
    images={}
    if len(report['images'])!=len(ids) or len(set(ids))!=len(ids):
        raise ValueError('Require a rendered image for every unique camera')
    for row in report['images']:
        name=row['file']; camera=row['camera']
        if Path(name).name!=name or not name.endswith('.png') or camera not in ids or camera in images:
            raise ValueError('Invalid image evidence binding')
        path=root/name
        if file_hash(path)!=row['sha256']: raise ValueError('Changed image evidence')
        images[camera]=(row,path)
    return plan,report,images


def compare(before,after):
    pa,a,ai=load_review(before); pb,b,bi=load_review(after)
    if digest(pa)!=digest(pb) or a['render_settings']!=b['render_settings']:
        raise ValueError('Unmatched plan or render settings')
    modes={a['mode'],b['mode']}
    if modes not in ({'adaptive','fixed'},{'adaptive','pigment'}):
        raise ValueError('Compare adaptive with fixed or pigment')
    if modes=={'adaptive','pigment'}:
        for key in ('meshes','vertices','triangles'):
            if a['stats'][key]!=b['stats'][key]: raise ValueError('Weathering comparison changed geometry counts')
    views=[]
    for c in pa['cameras']:
        key=c['id']; ar,ap=ai[key]; br,bp=bi[key]
        with Image.open(ap) as ia, Image.open(bp) as ib:
            if ia.size!=ib.size: raise ValueError('Unmatched image dimensions')
            delta=ImageChops.difference(ia.convert('RGB'),ib.convert('RGB'))
            mean=sum(ImageStat.Stat(delta).mean)/3/255
            views.append({'camera':key,'dimensions':list(ia.size),'mean_absolute_rgb_difference':mean,
                          'before_seconds':ar['seconds'],'after_seconds':br['seconds'],
                          'image_sha256':[ar['sha256'],br['sha256']]})
    return {'plan_digest':digest(pa),'modes':[a['mode'],b['mode']],
            'before_stats':a['stats'],'after_stats':b['stats'],'views':views,
            'scope':'matched operator-supplied benchmark artifacts; pixel differences are not aesthetic scores'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before'); p.add_argument('after'); p.add_argument('--out',required=True)
    a=p.parse_args(); result=compare(a.before,a.after)
    with Path(a.out).open('x',encoding='utf-8') as f: json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
