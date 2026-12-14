"""Bounded production review, verified receipts and offline stem automation."""
import hashlib
import os
from pathlib import Path
import shutil
from math import ceil, isfinite
from studio.ascension_support import audio_envelopes


def file_sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def receipt(task, artifact, *, approved_by=None):
    """Evidence receipt for a concrete file. Explicit review approval is required."""
    p=Path(artifact).resolve(strict=True)
    if not p.is_file():
        raise ValueError('Evidence must be a file')
    review=task['stage']=='review'
    if review and not approved_by:
        raise ValueError('Creator review needs explicit approver')
    result={'key':task['key'],'artifact':str(p),'sha256':file_sha(p),'status':'approved' if review else 'complete'}
    if approved_by:result['approved_by']=approved_by
    return result


def verified_receipts(plan, evidence):
    """Discard stale, missing or modified evidence. Does not infer artistic approval."""
    valid={}
    for key,r in evidence.items():
        task=plan['tasks'].get(key)
        if task is None or task['key']!=r.get('key') or not r.get('sha256') or not r.get('artifact'):
            continue
        path=Path(r['artifact'])
        try:
            if path.is_file() and file_sha(path)==r['sha256']:
                valid[key]=r
        except OSError:
            continue
    return valid


def workload(frames, *, measured_seconds_per_frame, measured_bytes_per_frame,
             destination, max_minutes=60, reserve_bytes=5*1024**3, max_frames=240):
    """Estimate from operator-measured representative frames, never guessed GPU speed."""
    if type(frames) is not int or frames<1 or type(max_frames) is not int or max_frames<1:
        raise ValueError('Invalid frame budget')
    values=(measured_seconds_per_frame,measured_bytes_per_frame,max_minutes,reserve_bytes)
    if not all(isfinite(v) for v in values) or min(values[:3])<=0 or reserve_bytes<0:
        raise ValueError('Invalid measured render budget')
    free=shutil.disk_usage(Path(destination)).free
    seconds=frames*measured_seconds_per_frame
    bytes_needed=ceil(frames*measured_bytes_per_frame)
    blockers=[]
    if frames>max_frames:blockers.append('frame_limit')
    if seconds>max_minutes*60:blockers.append('time_limit')
    if bytes_needed+reserve_bytes>free:blockers.append('disk_reserve')
    return {'frames':frames,'estimated_seconds':seconds,'estimated_bytes':bytes_needed,
            'free_bytes':free,'cpu_threads':os.cpu_count(),'allowed':not blockers,'blockers':blockers,
            'scope':'estimate based on supplied measured sample, not an enforced render timeout'}


def automate_stems(stems, frames, fps, sample_rate, cues):
    """Apply frame gains to actual aligned PCM stems; preserve separate stem arrays.
    No source generation, no automatic normalization or clipping concealment.
    """
    import numpy as np
    if type(fps) is not int or type(sample_rate) is not int or not 1<=fps<=120 or not 8000<=sample_rate<=192000:
        raise ValueError('Invalid audio rate')
    if set(stems)!={'dialogue','music','ambience','sfx'}:
        raise ValueError('Provide all four named aligned stems')
    if frames*sample_rate/fps>sample_rate*120:
        raise ValueError('Limit each PCM review to 120 seconds')
    rows=audio_envelopes(frames,cues)
    samples=round(frames*sample_rate/fps)
    frame_samples=np.minimum(frames-1,np.arange(samples)*fps//sample_rate)
    processed={}
    for key,pcm in stems.items():
        data=np.asarray(pcm,dtype=np.float32)
        if data.shape!=(samples,2) or not np.isfinite(data).all():
            raise ValueError('Expected aligned finite stereo PCM: '+key)
        gains=np.array([r[key] for r in rows],dtype=np.float32)
        processed[key]=data*gains[frame_samples,None]
    master=sum(processed.values())
    peak=float(np.abs(master).max()) if samples else 0.
    return processed,master,{'peak':peak,'clipped':peak>1.,'samples':samples,'sample_rate':sample_rate}
