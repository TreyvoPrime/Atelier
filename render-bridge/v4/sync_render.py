"""Render Bridge V4: local, opt-in review handoff. No network or credentials.
Can run with normal Python 3.10+ or Blender's bundled Python.
Only report-listed completed videos and generated review artifacts are copied.
"""
from pathlib import Path
import argparse, datetime as dt, hashlib, json, os, re, shutil, subprocess, sys, tempfile, math

VERSION = 4

def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def utc(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')

def slug(s):
    s=re.sub(r'[^A-Za-z0-9 _.-]+','-',s).strip(' .-')[:80].rstrip(' .')
    if not s or s.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}: raise ValueError('Invalid production/scene name')
    return s

def simple_name(s,ext):
    if not isinstance(s,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,180}',s) or not s.lower().endswith(ext): raise ValueError('Unsafe report filename')
    return s

def write_json(p,obj):
    tmp=p.with_name(p.name+'.partial');tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');os.replace(tmp,p)

def safe_file(root,name):
    p=root/name
    if not p.is_file() or p.is_symlink() or p.resolve().parent!=root.resolve(): raise ValueError(f'Missing or unsafe file: {name}')
    return p

def tool(name):
    local=Path(__file__).resolve().parent/(name+'.exe')
    if local.is_file():return str(local)
    return shutil.which(name)

def probe(p,expected,fps):
    result={'expected_frames':expected,'expected_fps':fps,'warnings':[],'verified':False}
    fp=tool('ffprobe')
    if not fp:
        with p.open('rb') as f:head=f.read(32)
        if b'ftyp' not in head:raise ValueError(f'Not a recognizable MP4: {p.name}')
        result['warnings'].append('ffprobe unavailable; frame count, audio and encoding not independently verified')
        return result
    data=json.loads(subprocess.run([fp,'-v','error','-show_streams','-show_format','-of','json',str(p)],capture_output=True,text=True,check=True,timeout=120).stdout)
    v=next((x for x in data['streams'] if x.get('codec_type')=='video'),None)
    if not v: raise ValueError('No video stream: '+p.name)
    aud=[x for x in data['streams'] if x.get('codec_type')=='audio']; rat=v.get('avg_frame_rate','0/1').split('/');actual=float(rat[0])/float(rat[1]) if float(rat[1]) else 0
    n=v.get('nb_frames');n=int(n) if n and str(n).isdigit() else None
    if n is None:
        result['warnings'].append('Encoded frame count unavailable in container metadata')
    elif n!=expected:raise ValueError(f'Frame count mismatch: {p.name}: {n} vs {expected}')
    if abs(actual-fps)>.05:raise ValueError(f'FPS mismatch: {p.name}: {actual} vs {fps}')
    dur=float(v.get('duration') or data['format'].get('duration') or 0)
    if not math.isfinite(dur) or abs(dur-expected/fps)>max(.15,2/fps):raise ValueError(f'Duration mismatch: {p.name}')
    if not aud:result['warnings'].append('No audio stream (may be intentional)')
    result.update(verified=n is not None,video_codec=v.get('codec_name'),width=v.get('width'),height=v.get('height'),fps=actual,frames=n,duration_seconds=round(dur,4),audio_streams=len(aud),audio_codec=aud[0].get('codec_name') if aud else None)
    return result

def sample_indexes(n,limit=12):
    if n<=limit:return list(range(n))
    return sorted({round(i*(n-1)/(limit-1)) for i in range(limit)})

def sheet_from_video(video,target,indexes):
    ff=tool('ffmpeg')
    if not ff:return False
    expr='+'.join(f'eq(n,{i})' for i in indexes)
    cols=3;rows=math.ceil(len(indexes)/cols)
    vf=f"select='{expr}',scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2:color=black,tile={cols}x{rows}:padding=5:margin=5:color=black"
    try:
        subprocess.run([ff,'-hide_banner','-loglevel','error','-y','-i',str(video),'-vf',vf,'-frames:v','1','-threads','1','-q:v','4','-update','1',str(target)],check=True,capture_output=True,timeout=180)
        return target.is_file() and target.stat().st_size>100
    except (OSError,subprocess.SubprocessError):return False

def sheet_from_cache(root,shot,first,indexes,target):
    # Fallback runs inside Blender; uses cached images, NOT a decoded video.
    try:import bpy;import numpy as np
    except ImportError:return False
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',shot):return False
    frames=root/(shot+'-frames'); cols=3;rows=math.ceil(len(indexes)/cols);w,h=480,270;gap=5
    W=cols*w+(cols+1)*gap;H=rows*h+(rows+1)*gap;canvas=np.zeros((H,W,4),dtype=np.float32);canvas[:,:,3]=1
    for k,j in enumerate(indexes):
        p=frames/f'{first+j:04d}.jpg'
        if not p.is_file():return False
        im=bpy.data.images.load(str(p),check_existing=False)
        try:
            iw,ih=im.size;ratio=min(w/iw,h/ih);nw,nh=max(1,round(iw*ratio)),max(1,round(ih*ratio));im.scale(nw,nh)
            pix=np.empty(nw*nh*4,dtype=np.float32);im.pixels.foreach_get(pix);pix=pix.reshape(nh,nw,4)
            x=gap+(k%cols)*(w+gap)+(w-nw)//2;y=H-gap-(k//cols)*(h+gap)-h+(h-nh)//2
            canvas[y:y+nh,x:x+nw,:]=pix
        finally:bpy.data.images.remove(im)
    im=bpy.data.images.new('RB4 contact sheet',width=W,height=H,alpha=False)
    try:
        im.pixels.foreach_set(canvas.ravel());im.filepath_raw=str(target);im.file_format='JPEG';im.save()
    finally:bpy.data.images.remove(im)
    return target.is_file()

def cache_check(root,shot,first,last):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',shot):return None
    path=root/(shot+'-frames')
    if not path.is_dir():return None
    prev=None;dups=0;missing=0;longest=0;run=0
    for i in range(first,last+1):
        p=path/f'{i:04d}.jpg'
        if not p.is_file():missing+=1;prev=None;run=0;continue
        h=digest(p)
        if h==prev:dups+=1;run+=1;longest=max(longest,run)
        else:run=1;longest=max(longest,1)
        prev=h
    return {'missing_cached_jpegs':missing,'exact_consecutive_cached_jpeg_matches':dups,'longest_identical_run':longest,'note':'Exact JPEG matches only; intentional stillness is possible. Does not establish natural motion.'}

def copy_verified(src,dst,h):
    if dst.is_file() and not dst.is_symlink() and dst.stat().st_size==src.stat().st_size and digest(dst)==h:return False
    if dst.is_symlink():raise ValueError('Unexpected symlink in sync destination')
    tmp=dst.with_name(dst.name+'.partial')
    if tmp.is_symlink():raise ValueError('Unexpected symlink in sync destination')
    shutil.copyfile(src,tmp)
    if digest(tmp)!=h:raise IOError('Copy checksum mismatch: '+dst.name)
    os.replace(tmp,dst);return True

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--drive',required=True);p.add_argument('--project',required=True);p.add_argument('--scene',required=True);p.add_argument('--revision',required=True);p.add_argument('--scene-sha',default='');p.add_argument('--mode',choices=['preview','full','shots','import'],required=True);p.add_argument('--status',required=True);p.add_argument('--expected-ranges',default='');p.add_argument('--expect-audio',action='store_true');a=p.parse_args(argv)
    root=Path(a.source).resolve();drive=Path(a.drive).resolve();status=Path(a.status).resolve();status.parent.mkdir(parents=True,exist_ok=True)
    if not drive.is_dir() or drive.name.casefold()!='atelier':raise ValueError('Select your existing Google Drive Atelier folder')
    if drive==root or drive in root.parents or root in drive.parents:raise ValueError('Render cache and Drive handoff must be separate folders')
    if a.scene_sha and not re.fullmatch('[0-9a-f]{64}',a.scene_sha):raise ValueError('Invalid scene hash')
    project,scene,revision=map(slug,(a.project,a.scene,a.revision));report=safe_file(root,'render-report.json');rows=json.loads(report.read_text(encoding='utf-8-sig'))
    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError('Invalid render report')
    if a.mode=='full' and (len(rows)!=1 or rows[0].get('shot')!='full'):raise ValueError('Not a completed full render report')
    if a.expected_ranges:
        expected=[tuple(map(int,r.split('-'))) for r in a.expected_ranges.split(',')]
        if [(r.get('first_frame'),r.get('last_frame')) for r in rows]!=expected:raise ValueError('Render report does not match the completed job ranges')
    items=[];names=set()
    for row in rows:
        name=simple_name(row['output'],'.mp4');shot=str(row['shot']);lo,hi=row['first_frame'],row['last_frame'];fps=float(row['fps']);n=hi-lo+1
        if not isinstance(lo,int) or not isinstance(hi,int) or lo<0 or not 1<=n<=100000 or not math.isfinite(fps) or not 0<fps<=1000:raise ValueError('Invalid frame range or FPS')
        if name.casefold() in names or '.working.' in name.casefold():raise ValueError('Duplicate or unfinished MP4')
        names.add(name.casefold());src=safe_file(root,name)
        if src.stat().st_size<100 or src.stat().st_size!=row['bytes']:raise ValueError('Size mismatch against render report: '+name)
        items.append((row,src,digest(src)))
    identity={'project':project,'scene':scene,'revision':revision,'scene_sha256':a.scene_sha or None,'mode':a.mode,'videos':[(r['output'],h,r['first_frame'],r['last_frame'],r['fps']) for r,_,h in items]}
    key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]
    target=drive/'Productions'/project/scene/revision/(a.mode+'-'+key)
    target.mkdir(parents=True,exist_ok=True)
    if drive not in target.resolve().parents:raise ValueError('Destination escaped selected folder')
    existing=target/'review-manifest.json'
    def status_update(phase,**kwargs):write_json(status,{'phase':phase,'bundle_id':key,'local_destination':str(target),**kwargs})
    status_update('validating',total=len(items),completed=0)
    # Never treat a partial file as a completed review; manifest is last.
    if existing.is_file():
        try:
            old=json.loads(existing.read_text(encoding='utf-8-sig'))
            expected_video_hashes={r['output']:h for r,_,h in items}
            old_video_hashes={r['file']:r['sha256'] for r in old['artifacts'] if r['kind']=='video'}
            if old.get('bundle_id')==key and old.get('status')=='ready' and old_video_hashes==expected_video_hashes and all(digest(safe_file(target,simple_name(x['file'],Path(x['file']).suffix)))==x['sha256'] for x in old['artifacts']):
                status_update('local_ready',completed=len(items),total=len(items),reused=True);print('Already handed off:',target,flush=True);return
        except (ValueError,KeyError,OSError,TypeError):pass
        existing.unlink()
    artifacts=[];clips=[];warnings=[]
    with tempfile.TemporaryDirectory(prefix='atelier-review-') as td:
        tmp=Path(td)
        def artifact(src,kind,h=None):
            h=h or digest(src);copy_verified(src,target/src.name,h);artifacts.append({'file':src.name,'kind':kind,'bytes':src.stat().st_size,'sha256':h})
        for k,(row,src,h) in enumerate(items):
            status_update('validating',completed=k,total=len(items),current=src.name)
            lo,hi,fps=row['first_frame'],row['last_frame'],float(row['fps']);idx=sample_indexes(hi-lo+1, min(24,max(12,math.ceil((hi-lo+1)/fps/2))) if a.mode=='full' else 12);meta=probe(src,hi-lo+1,fps)
            if a.expect_audio and meta.get('audio_streams')==0:raise ValueError('Expected audio but none encoded: '+src.name)
            cache=cache_check(root,str(row['shot']),lo,hi)
            if cache and cache['exact_consecutive_cached_jpeg_matches']:meta['warnings'].append('Identical adjacent cached frames detected; inspect intended holds')
            contact=tmp/(src.stem+'-contact.jpg');method='decoded video'
            if not sheet_from_video(src,contact,idx):
                method='cached render frames';contact.unlink(missing_ok=True)
                if not sheet_from_cache(root,str(row['shot']),lo,idx,contact):method=None;meta['warnings'].append('Contact sheet unavailable')
            status_update('copying',completed=k,total=len(items),current=src.name)
            artifact(src,'video',h)
            if method:artifact(contact,'contact_sheet')
            clip={'file':src.name,'shot':row['shot'],'first_frame':lo,'last_frame':hi,'fps':fps,'elapsed_seconds':row.get('elapsed_seconds'),'validation':meta,'cache_check':cache,'contact_sheet':contact.name if method else None,'contact_source':method,'contact_frame_numbers':[lo+i for i in idx] if method else []}
            clips.append(clip);warnings.extend(f'{src.name}: {w}' for w in meta['warnings'])
        safe_report=tmp/'render-report.json';write_json(safe_report,[{k:r[k] for k in ('shot','first_frame','last_frame','fps','output','elapsed_seconds','bytes','encoder') if k in r} for r,_,_ in items]);artifact(safe_report,'render_report')
        validation=tmp/'validation.json';write_json(validation,{'checks':clips,'warnings':warnings,'scope':'Metadata and exact cached JPEG comparison; no artistic approval or full decode quality guarantee.'});artifact(validation,'validation')
        manifest={'schema':1,'render_bridge_version':VERSION,'status':'ready','bundle_id':key,'created_utc':utc(),'project':project,'scene':scene,'revision':revision,'source_scene_sha256':a.scene_sha or None,'mode':a.mode,'completion_scope':'manually selected report; not proof of entire scene' if a.mode=='import' else 'successful selected render job','clips':clips,'artifacts':artifacts,'warnings':warnings,'cloud_sync':'Local Drive folder write verified; provider upload must be confirmed separately.'}
        write_json(existing,manifest)
    status_update('local_ready',completed=len(items),total=len(items),reused=False);print('Review package ready in local Drive folder:',target,flush=True)

if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    try:main(argv)
    except Exception as e:
        try:
            s=Path(argv[argv.index('--status')+1]);s.parent.mkdir(parents=True,exist_ok=True);write_json(s,{'phase':'error','message':str(e)})
        except Exception:pass
        raise
