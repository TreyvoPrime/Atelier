"""Low-cost image diagnostics and review sampling; never a visual approval engine."""
from hashlib import sha256
from io import BytesIO
from math import isfinite
from PIL import Image, ImageChops, ImageStat


def review_frames(frames, *, mandatory=(), limit=12):
    """Inspect every supplied PNG; deduplicate exact content, select review candidates.

    frames is an ordered iterable of (stable frame ID, PNG bytes). Caller must
    establish shot boundaries and completeness. Similarity is not motion proof.
    """
    if type(limit) is not int or not 1<=limit<=64: raise ValueError('Review budget exceeded')
    required=set(mandatory); seen=set(); cached={}; rows=[]; previous=None
    total_bytes=0
    for key,data in frames:
        if not isinstance(key,str) or not key or key in seen or len(seen)>=2400: raise ValueError('Invalid frame inventory')
        if not isinstance(data,bytes) or not 0<len(data)<=32*1024*1024: raise ValueError('Invalid frame byte budget')
        total_bytes+=len(data); seen.add(key); h=sha256(data).hexdigest()
        hit=h in cached
        if not hit:
            with Image.open(BytesIO(data)) as im:
                if im.format!='PNG' or max(im.size)>4096: raise ValueError('Expected bounded PNG')
                dims=list(im.size); rgb=im.convert('RGB').resize((96,54),Image.Resampling.BILINEAR)
                gray=rgb.convert('L'); hist=gray.histogram(); count=96*54
                magenta=sum(1 for r,g,b in rgb.getdata() if r>175 and b>175 and g<45 and abs(r-b)<55)/count
                metric={'dimensions':dims,'luma':ImageStat.Stat(gray).mean[0]/255,
                        'dark_fraction':sum(hist[:8])/count,'bright_fraction':sum(hist[249:])/count,'magenta_fraction':magenta}
                cached[h]=(metric,rgb.tobytes())
        metric,raw=cached[h]; rgb=Image.frombytes('RGB',(96,54),raw)
        delta=None if previous is None else sum(ImageStat.Stat(ImageChops.difference(previous,rgb)).mean)/765
        previous=rgb
        score=metric['magenta_fraction']*4+max(metric['dark_fraction'],metric['bright_fraction'])+ (delta or 0.)
        rows.append({'id':key,'sha256':h,'cache_hit':hit,'rgb_delta':delta,'priority':score,**metric})
    if not rows or not required<=seen: raise ValueError('Missing required frames')
    required|={rows[0]['id'],rows[-1]['id']}
    if len(required)>limit: raise ValueError('Review budget cannot omit mandatory frames')
    chosen=set(required)
    for r in sorted(rows,key=lambda r:(-r['priority'],r['id'])):
        if len(chosen)>=limit: break
        if r['id'] in chosen: continue
        if any(q['sha256']==r['sha256'] and q['id'] in chosen for q in rows): continue
        chosen.add(r['id'])
    return {'frames':rows,'frames_scanned':len(rows),'unique_decodes':len(cached),'cache_hits':len(rows)-len(cached),
            'input_bytes':total_bytes,'selected':[r['id'] for r in rows if r['id'] in chosen],
            'scope':'RGB diagnostics and exact-content reuse only; not visual approval or freeze detection'}


def review_native_bundle(data,plan):
    """Inspect every verified camera in an existing native review bundle."""
    import json
    import zipfile
    from production.virtuoso_evidence import verify_bundle
    evidence=verify_bundle(data,plan)
    with zipfile.ZipFile(BytesIO(data)) as z:
        report=json.loads(z.read('native-report.json'))
        files={r['camera']:r['file'] for r in report['images']}
        ids=[c['id'] for c in plan['cameras']]
        result=review_frames(((key,z.read(files[key])) for key in ids),mandatory=ids,limit=len(ids))
    for row in result['frames']:
        row['rgb_delta']=None; row['priority']=None
    result['bundle_evidence']=evidence
    result['scope']='verified independent camera stills; all cameras selected; no temporal or artistic approval'
    return result
