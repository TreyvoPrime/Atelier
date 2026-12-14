"""Lossless-in-video-pixels cut assembly, with explicit verification and no delivery approval."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


def probe(path):
    data = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-show_streams','-show_data_hash','sha256','-of','json',str(path)
    ]))
    streams = data['streams']
    if len(streams) != 1 or streams[0]['codec_type'] != 'video':
        raise ValueError('Expected one silent video stream per shot')
    return streams[0]


def signature(s):
    if s['codec_name'] != 'h264' or not s.get('extradata_hash'):
        raise ValueError('Expected H264 with codec configuration')
    fps = Fraction(s['avg_frame_rate'])
    if fps <= 0 or fps != Fraction(s['r_frame_rate']):
        raise ValueError('Expected matching constant-rate stream metadata')
    fields = ('codec_name','width','height','pix_fmt','profile','level','time_base',
              'sample_aspect_ratio','color_range','color_space','color_transfer',
              'color_primaries','field_order','extradata_hash')
    return (fps, *(s.get(k) for k in fields))


def frame_hashes(path):
    raw = subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(path),
        '-map','0:v:0','-an','-sn','-dn','-fps_mode','passthrough','-f','framemd5','-'],text=True)
    rows = [line.split(',') for line in raw.splitlines() if line and not line.startswith('#')]
    pts = [int(row[2]) for row in rows]
    if pts and pts != list(range(pts[0],pts[0]+len(pts))):
        raise ValueError('Nonuniform decoded frame timestamps')
    return [row[-1].strip() for row in rows]


def assemble(clips, target, expected_counts=None, audio=None):
    """Copy compressed video; verify decoded frame sequence before publishing."""
    clips = [Path(p).resolve(strict=True) for p in clips]
    target = Path(target).resolve()
    if not clips or len(clips)>240 or target.exists() or target.suffix.lower() != '.mp4':
        raise ValueError('Choose 1..240 shots and a new MP4 target')
    if expected_counts is not None and len(expected_counts)!=len(clips):
        raise ValueError('Expected count list length mismatch')
    start = time.monotonic(); streams = [probe(p) for p in clips]
    sig = signature(streams[0])
    if any(signature(s)!=sig for s in streams[1:]):
        raise ValueError('Incompatible streams; use normal edit export')
    source_hashes=[]; counts=[]
    for i,p in enumerate(clips):
        hashes = frame_hashes(p)
        if not hashes or (expected_counts is not None and len(hashes)!=expected_counts[i]):
            raise ValueError('Unexpected source frame count')
        counts.append(len(hashes)); source_hashes.extend(hashes)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root=Path(tmp); lines=[]
        for i,p in enumerate(clips):
            import os
            name=f'shot-{i:04}.mp4'; dest=root/name
            try: os.link(p,dest)
            except OSError: shutil.copyfile(p,dest)
            lines.append(f"file '{name}'\n")
        playlist=root/'shots.txt'; playlist.write_text(''.join(lines),encoding='ascii')
        movie=root/'candidate.mp4'; cmd=['ffmpeg','-v','error','-xerror','-n','-f','concat','-safe','1','-i',str(playlist)]
        if audio is not None:
            cmd += ['-i',str(Path(audio).resolve(strict=True)),'-map','0:v:0','-map','1:a:0','-c:a','aac','-af','apad','-t',str(float(Fraction(len(source_hashes),1)/sig[0]))]
        else: cmd += ['-map','0:v:0','-an']
        cmd += ['-c:v','copy','-movflags','+faststart',str(movie)]
        t=time.monotonic(); subprocess.run(cmd,check=True); copy_seconds=time.monotonic()-t
        actual=frame_hashes(movie)
        if actual!=source_hashes: raise ValueError('Decoded frame mismatch; candidate rejected')
        data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))['streams']
        video=next(s for s in data if s['codec_type']=='video')
        if Fraction(video['avg_frame_rate'])!=sig[0] or (video['width'],video['height'])!=(streams[0]['width'],streams[0]['height']):
            raise ValueError('Output timing or raster mismatch')
        if audio is not None and not any(s['codec_type']=='audio' for s in data): raise ValueError('Missing audio')
        # Publish atomically without replacing an existing output (same filesystem).
        import os
        os.link(movie,target)
    return dict(state='verified_cut_candidate',video_reencoded=False,decoded_frame_match=True,
        frame_count=len(actual),shot_frame_counts=counts,fps=str(sig[0]),copy_seconds=copy_seconds,
        total_seconds=time.monotonic()-start,sequence_digest=hashlib.sha256(''.join(actual).encode()).hexdigest(),
        audio='operator_mix_unreviewed' if audio is not None else 'none',delivery_approved=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path); p.add_argument('clips',type=Path,nargs='+'); p.add_argument('--audio',type=Path)
    a=p.parse_args(); print(json.dumps(assemble(a.clips,a.output,audio=a.audio),indent=2))


if __name__=='__main__': main()
