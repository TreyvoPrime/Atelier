"""Independent native bundle verification at the governed runtime boundary."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
import zipfile
from studio.core_state import digest


def verify_bundle(data,expected_plan):
    """Validate exact plan, report, camera images and stage hashes without extraction.

    Integrity checks are not signatures or proof of artistic quality. The caller
    trusts the fixed renderer and local filesystem; synthetic tests do not qualify it.
    """
    from PIL import Image
    if not isinstance(data,bytes) or not 0<len(data)<=256*1024*1024:
        raise ValueError('Native bundle byte budget exceeded')
    with zipfile.ZipFile(BytesIO(data)) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or not 4<=len(names)<=7:
            raise ValueError('Unexpected or duplicate bundle members')
        if any(i.is_dir() or PurePosixPath(i.filename).name!=i.filename or '\\' in i.filename or i.flag_bits&1 for i in infos):
            raise ValueError('Unsafe bundle member')
        if sum(i.file_size for i in infos)>512*1024*1024:
            raise ValueError('Native uncompressed budget exceeded')
        def read_json(name):
            if z.getinfo(name).file_size>16*1024*1024: raise ValueError('Oversized metadata')
            return json.loads(z.read(name))
        plan=read_json('plan.json'); report=read_json('native-report.json')
        if digest(plan)!=digest(expected_plan) or report['plan_digest']!=digest(plan):
            raise ValueError('Native review changed its input plan')
        expected_ids={r['id'] for w in plan['wards'] for r in w['buildings']}|{r['id'] for r in plan['landmarks']}
        rows=report['validation']; actual_ids=[r['id'] for r in rows]
        if (report['mode']!='adaptive' or report['native_buildings']!=len(expected_ids) or
                len(actual_ids)!=len(expected_ids) or set(actual_ids)!=expected_ids or
                not all(r['validation']['passed'] is True for r in rows)):
            raise ValueError('Incomplete native validation')
        cameras={c['id']:c for c in plan['cameras']}; images=report['images']
        if len(cameras)!=len(plan['cameras']) or len(images)!=len(cameras):
            raise ValueError('Incomplete native camera coverage')
        def hash_member(name):
            h=sha256()
            with z.open(name) as f:
                for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
            return h.hexdigest()
        if hash_member('city.blend')!=report['stage_sha256'] or z.getinfo('city.blend').file_size==0:
            raise ValueError('Native stage hash mismatch')
        seen=set(); expected_names={'city.blend','plan.json','native-report.json'}
        for row in images:
            camera=row['camera']; filename=row['file']
            if camera not in cameras or camera in seen or filename in expected_names or not filename.endswith('.png'):
                raise ValueError('Unexpected native camera image')
            if z.getinfo(filename).file_size>32*1024*1024: raise ValueError('Oversized camera image')
            if hash_member(filename)!=row['sha256']: raise ValueError('Native image hash mismatch')
            with Image.open(BytesIO(z.read(filename))) as im:
                if im.format!='PNG' or im.size!=tuple(n//2 for n in cameras[camera]['resolution']):
                    raise ValueError('Native image format or size mismatch')
                im.verify()
            seen.add(camera); expected_names.add(filename)
        if seen!=set(cameras) or set(names)!=expected_names:
            raise ValueError('Unexpected native artifact inventory')
    return {'bundle_sha256':sha256(data).hexdigest(),'plan_digest':digest(plan),
            'verified_buildings':len(expected_ids),'verified_cameras':sorted(seen),
            'scope':'bundle integrity and technical report checks; no artistic approval'}
