"""Content-addressed, resumable local frame and clip artifacts (review only)."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def file_hash(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def png_signature(path, size):
    from PIL import Image
    with Image.open(path) as im:
        if im.format!='PNG' or im.size!=tuple(size) or im.mode not in ('RGB','RGBA'):
            raise ValueError('Expected full-size 8-bit RGB/RGBA PNG')
        im.load()
        return {'size':list(im.size),'mode':im.mode,'pixels':sha256(im.tobytes()).hexdigest()}


class Cache:
    def __init__(self,root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)

    def folder(self,key):
        if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
            raise ValueError('Invalid artifact key')
        return self.root/key

    def read(self,key,filename):
        folder=self.folder(key)
        if not folder.exists(): return None
        path=folder/filename
        try:
            record=json.loads((folder/'receipt.json').read_text(encoding='utf8'))
            if record['key']!=key or record['file']!=filename or record['sha256']!=file_hash(path):
                raise ValueError('Cache integrity mismatch')
        except (OSError,KeyError,ValueError) as e:
            raise ValueError('Corrupt cache entry; inspect and quarantine '+str(folder)) from e
        return path,record

    @contextmanager
    def lock(self,key):
        path=self.root/(key+'.lock'); self.folder(key)
        try: path.mkdir()
        except FileExistsError: raise RuntimeError('Job locked; verify no worker is running before clearing '+str(path))
        try: yield
        finally: path.rmdir()

    def build(self,key,filename,writer,verify):
        existing=self.read(key,filename)
        if existing: return (*existing,True)
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            work=Path(scratch)/'artifact'; work.mkdir(); path=work/filename
            writer(path)
            details=verify(path)
            record={'key':key,'file':filename,'sha256':file_hash(path),'bytes':path.stat().st_size,'details':details}
            with (work/'receipt.json').open('x',encoding='utf8') as f: json.dump(record,f,allow_nan=False)
            work.rename(self.folder(key))
        return self.folder(key)/filename,record,False


def frame_key(job,shot,frame): return digest(['frame-v3',job,shot,frame])


def clip_key(encoder,fps,records):
    return digest(['clip-v3',encoder,fps,[r['sha256'] for r in records]])


def layout(plan):
    fps=plan['fps']; offset=1; shots=[]; names=set()
    if type(fps) is not int or not 1<=fps<=120: raise ValueError('Invalid frame rate')
    for shot in plan['shots']:
        name=shot['id']; count=round(shot['seconds']*fps)
        if not isinstance(name,str) or not name or name in names or not 1<=count<=7200:
            raise ValueError('Invalid shot ID or duration')
        names.add(name); shots.append((name,offset,count)); offset+=count
    if not shots or offset>7201: raise ValueError('Choose 1–7200 frames per review job')
    return shots


def missing_frames(cache,job,shots):
    return sum(cache.read(frame_key(job,name,f),'frame.png') is None for name,start,count in shots for f in range(start,start+count))


def run_job(cache,job,shots,*,fps,size,encoder,max_renders,render,encode,verify_clip,advance=lambda name,f:None):
    """One writer at a time. Every frame is advanced; only missing frames render."""
    if type(max_renders) is not int or max_renders<0: raise ValueError('Explicit nonnegative render budget required')
    t=perf_counter(); results=[]; renders=hits=encodes=clip_hits=0; render_seconds=encode_seconds=0.
    with cache.lock(job):
        missing=missing_frames(cache,job,shots)
        if missing>max_renders: raise ValueError(f'Render budget exceeded: {missing} required')
        for name,start,count in shots:
            paths=[]; records=[]
            for f in range(start,start+count):
                advance(name,f)
                start_time=perf_counter()
                path,record,hit=cache.build(frame_key(job,name,f),'frame.png',
                    lambda p:render(name,f,p),lambda p:png_signature(p,size))
                render_seconds+=perf_counter()-start_time if not hit else 0.
                hits+=int(hit); renders+=int(not hit); paths.append(path); records.append(record)
            key=clip_key(encoder,fps,records)
            start_time=perf_counter()
            # Clip keys may be shared between otherwise independent jobs.
            with cache.lock(key):
                clip,receipt,hit=cache.build(key,'clip.mp4',lambda p:encode(paths,p,fps),lambda p:verify_clip(p,count,fps,size))
            encode_seconds+=perf_counter()-start_time if not hit else 0.
            clip_hits+=int(hit); encodes+=int(not hit)
            results.append({'shot':name,'start':start,'count':count,'clip_key':key,'clip':str(clip),
                            'clip_sha256':receipt['sha256'],'frames':[r['details'] for r in records]})
    return {'job':job,'shots':results,'render_calls':renders,'frame_cache_hits':hits,'encode_calls':encodes,
            'clip_cache_hits':clip_hits,'render_seconds':render_seconds,'encode_seconds':encode_seconds,
            'total_seconds':perf_counter()-t,'paid_api_calls':0,'delivery_approved':False}


def compare(reference,candidate):
    """Compare decoded frame signatures in exact timeline order, not averages."""
    def flatten(r):
        return [(s['shot'],s['start']+i,p) for s in r['shots'] for i,p in enumerate(s['frames'])]
    a,b=flatten(reference),flatten(candidate)
    if not a or len(a)!=len(b): raise ValueError('Timeline length mismatch')
    mismatches=[{'shot':x[0],'frame':x[1]} for x,y in zip(a,b) if x!=y]
    return {'frames':len(a),'exact_pixels':not mismatches,'mismatches':mismatches,'delivery_approved':False}
