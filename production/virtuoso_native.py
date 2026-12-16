"""Trusted child process adapter for the existing Genesis IV native review."""
import json
from pathlib import Path
import sys
import zipfile
from PIL import Image
from forge.environment_v3 import inspect_city
from production.environment_v4_review import native,write
from production.environment_v4_compare import load_review


def run(request,bundle):
    p=Path(request); root=p.parent/'native'; root.mkdir(exist_ok=False)
    data=json.loads(p.read_text(encoding='utf-8')); plan=data['plan']; haze=data['haze']
    if not inspect_city(plan)['passed'] or not plan['world_revision'].startswith('synthetic'):
        raise ValueError('Invalid synthetic review plan')
    write(root/'plan.json',plan)
    report=native(plan,root,'adaptive',True,haze)
    write(root/'native-report.json',report)
    _,_,images=load_review(root)
    files=[root/'plan.json',root/'native-report.json',root/'city.blend']
    for camera in plan['cameras']:
        _,path=images[camera['id']]
        with Image.open(path) as im:
            if im.format!='PNG' or im.size!=tuple(n//2 for n in camera['resolution']):
                raise ValueError('Unexpected native image dimensions or format')
            im.verify()
        files.append(path)
    if sum(p.stat().st_size for p in files)>512*1024*1024: raise ValueError('Review data budget exceeded')
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for p in files: z.write(p,p.name)


if __name__=='__main__': run(sys.argv[1],sys.argv[2])
