"""Bounded, shot-ordered local byte staging; no network or native imports."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
import re
from studio.accelerator_v4 import digest, file_hash


def plan_assets(root, rows, frame, horizon, max_bytes):
    root=Path(root).resolve(strict=True)
    if any(type(x) is not int or x<0 for x in (frame,horizon,max_bytes)) or max_bytes>20_000_000_000 or not isinstance(rows,list) or len(rows)>2048:
        raise ValueError('Invalid lookahead budget')
    chosen=[]; skipped=[]; seen=set(); total=0
    for row in sorted(rows,key=lambda r:(r['needed_at'],r['path'])):
        path=Path(row['path']); p=(root/path).resolve(strict=True); key=row['sha256']; size=row['bytes']; when=row['needed_at']
        if path.is_absolute() or not p.is_relative_to(root) or not p.is_file() or not isinstance(key,str) or not re.fullmatch('[0-9a-f]{64}',key) or type(size) is not int or size<0 or p.stat().st_size!=size or type(when) is not int or when<0:
            raise ValueError('Invalid local asset pin')
        item={'path':str(p),'sha256':key,'bytes':size,'needed_at':when}
        if when>frame+horizon or total+size>max_bytes or key in seen:
            skipped.append(item); continue
        seen.add(key); total+=size; chosen.append(item)
    body={'root':str(root),'selected':chosen,'skipped':skipped,'selected_bytes':total,'frame':frame,'horizon':horizon,'max_bytes':max_bytes}
    return {**body,'approval_digest':digest(body)}


def stage_assets(plan, cache, approval, workers=2):
    if digest({k:v for k,v in plan.items() if k!='approval_digest'})!=approval or plan['approval_digest']!=approval:
        raise ValueError('Exact asset staging plan required')
    if type(workers) is not int or not 1<=workers<=4: raise ValueError('Choose 1..4 I/O workers')
    cache=Path(cache).resolve(); root=Path(plan['root'])
    if cache==root or cache.is_relative_to(root): raise ValueError('Cache must be outside source root')
    cache.mkdir(parents=True,exist_ok=True); lock=cache/'prefetch.lock'; lock.mkdir()
    def one(row):
        p=Path(row['path']); key=row['sha256']; target=cache/key
        if not p.resolve(strict=True).is_relative_to(root) or p.stat().st_size!=row['bytes'] or file_hash(p)!=key:
            raise ValueError('Source asset changed: '+str(p))
        if target.exists():
            if target.is_symlink() or target.stat().st_size!=row['bytes'] or file_hash(target)!=key: raise ValueError('Corrupt asset cache')
            return {'sha256':key,'path':str(target),'cache_hit':True,'bytes':row['bytes']}
        temp=None
        try:
            h=sha256(); size=0
            with p.open('rb') as source, NamedTemporaryFile(dir=cache,delete=False) as out:
                temp=Path(out.name)
                for block in iter(lambda:source.read(1024*1024),b''):
                    size+=len(block)
                    if size>row['bytes']: raise ValueError('Asset grew during staging')
                    h.update(block); out.write(block)
                out.flush(); os.fsync(out.fileno())
            if size!=row['bytes'] or h.hexdigest()!=key or file_hash(p)!=key: raise ValueError('Source changed during staging')
            os.replace(temp,target)
            return {'sha256':key,'path':str(target),'cache_hit':False,'bytes':size}
        finally:
            if temp is not None: temp.unlink(missing_ok=True)
    try:
        import shutil
        if shutil.disk_usage(cache).free<plan['selected_bytes']+64*1024**2: raise OSError('Insufficient staging space')
        with ThreadPoolExecutor(max_workers=workers) as pool: rows=list(pool.map(one,plan['selected']))
        return {'state':'verified_byte_staging','assets':rows,'staged_bytes':sum(r['bytes'] for r in rows if not r['cache_hit']),
                'paid_api_calls':0,'scope':'Local byte copies only; not loaded Blender assets, GPU residency, or rights approval.'}
    finally: lock.rmdir()
