"""Render Bridge local renderer. Blender 4.5.3 / EEVEE; no network."""
from pathlib import Path
import sys, argparse, shutil, subprocess, json, time, hashlib, os
import bpy
P=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['preview','full','shots','inspect']);ap.add_argument('--encode-only',action='store_true');ap.add_argument('--ffmpeg',default=None);ap.add_argument('--output',required=True);ap.add_argument('--audio',default='');ap.add_argument('--subtitles',default='');ap.add_argument('--test',action='store_true');ap.add_argument('--ranges',default='');ap.add_argument('--control',default='');ap.add_argument('--accelerate',action='store_true');ap.add_argument('--bridge-pid',type=int,default=0)
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['preview'])
s=bpy.context.scene
fps=s.render.fps/s.render.fps_base; first=s.frame_start; last=s.frame_end
if first<0 or last<first or fps<=0:raise RuntimeError('Invalid scene timeline.')
source=Path(bpy.data.filepath);audio=Path(args.audio) if args.audio else None;subs=Path(args.subtitles) if args.subtitles else None
if audio and not audio.is_file():raise RuntimeError('Audio file not found')
if subs and not subs.is_file():raise RuntimeError('Subtitle file not found')
out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
markers=sorted(set([first]+[m.frame for m in s.timeline_markers if m.camera and first<m.frame<=last]))
shots=[{'name':next((m.name for m in s.timeline_markers if m.frame==lo and m.camera),f'Shot {i+1}'),'first':lo,'last':markers[i+1]-1 if i+1<len(markers) else last} for i,lo in enumerate(markers)]
departure=first==1 and last==2460 and fps==60 and 'departure' in source.stem.lower()
departure_ranges=[('letter',145,300),('approach',1136,1320),('embrace',1772,2098),('departure',2239,2460)]
if args.mode=='inspect':
 if departure:shots=[{'name':name,'first':lo,'last':hi} for name,lo,hi in departure_ranges]+shots
 with source.open('rb') as f:source_hash=hashlib.file_digest(f,'sha256').hexdigest()
 (out/'scene-info.json').write_text(json.dumps({'source':source.resolve().as_posix(),'source_sha256':source_hash,'first':first,'last':last,'fps':fps,'shots':shots},indent=2),encoding='utf-8');sys.exit(0)
if args.mode=='full':ranges=[('full',first,last)]
elif args.mode=='shots':
 ranges=[]
 for i,r in enumerate(args.ranges.split(',')):
  lo,hi=map(int,r.split('-'))
  if not first<=lo<=hi<=last:raise ValueError(f'Range {r} outside scene timeline')
  ranges.append((f'shot-{lo}-{hi}',lo,hi))
 ranges=list(dict.fromkeys(ranges))
 if not ranges:raise ValueError('No selected shots')
elif departure:ranges=departure_ranges
else:
 # A bounded preview sample of up to four shots, up to 2 seconds each.
 ranges=[(f'preview-{i+1}',shot['first'],min(shot['last'],shot['first']+max(1,round(2*fps))-1)) for i,shot in enumerate(shots[:4])]
if args.test:ranges=[('test',first,min(first+2,last))]
size=100 if args.mode=='full' else 50
control=Path(args.control).resolve() if args.control else None
if control:control.mkdir(parents=True,exist_ok=True)
total=sum(hi-lo+1 for _,lo,hi in ranges);done=0;rendered=0;elapsed=0.0

def publish(phase,shot):
 if not control:return
 info={'phase':phase,'shot':shot,'done':done,'total':total,'percent':int(100*done/total),'eta_seconds':round((total-done)*elapsed/rendered) if rendered and phase=='rendering' else None}
 tmp=control/'progress.tmp';dest=control/'progress.json'
 try:tmp.write_text(json.dumps(info),encoding='utf-8');tmp.replace(dest)
 except OSError:pass # Windows reader may briefly hold the previous snapshot

def checkpoint(shot):
 if not control:return
 while (control/'pause.flag').exists():
  if (control/'cancel.flag').exists():break
  publish('paused',shot);time.sleep(.25)
 if (control/'cancel.flag').exists():publish('cancelled',shot);sys.exit(3)

def valid_frame(p):
 try:
  with p.open('rb') as f:
   if f.read(2)!=b'\xff\xd8':return False
   f.seek(-2,2);return f.read()==b'\xff\xd9' and p.stat().st_size>100
 except OSError:return False

ff=args.ffmpeg or (str(P/'ffmpeg.exe') if (P/'ffmpeg.exe').is_file() else shutil.which('ffmpeg'))
log=[]
# Preserve the original scene lighting, compositor, renderer and packed assets. Render JPEG frames for resume.
s.render.resolution_percentage=size;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96;s.render.use_file_extension=True;s.render.use_sequencer=False;s.render.use_overwrite=False;s.render.use_placeholder=False;s.render.use_compositing=True;s.render.threads_mode='AUTO'
# Use the native EEVEE graphics backend on the local machine. No Cycles device override.
if s.render.engine=='BLENDER_EEVEE_NEXT' and args.mode!='full':s.eevee.taa_render_samples=min(8,s.eevee.taa_render_samples)

# Accelerator runtime: no driver writes, no overclocking, no scene save.
def accelerator_threads(logical):
    logical=max(1,int(logical or 1))
    return max(1,logical-min(4,max(2,logical//4)))

def accelerator_delay(seconds, foreground, bridge_pid, render_pid):
    # Yield only between frames; this is not a GPU utilization limiter.
    if foreground is None:
        return min(0.12,max(0.0,seconds)*0.03)
    if foreground in (bridge_pid,render_pid):
        return 0.0
    return min(0.75,max(0.0,seconds)*0.15)

def foreground_pid():
    if os.name!='nt':return None
    try:
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32
        user.GetForegroundWindow.restype=wintypes.HWND
        user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        user.GetWindowThreadProcessId.restype=wintypes.DWORD
        hwnd=user.GetForegroundWindow()
        if not hwnd:return None
        pid=wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        return pid.value or None
    except Exception:return None

def lower_cpu_priority():
    if os.name!='nt':return False
    try:
        import ctypes
        from ctypes import wintypes
        k=ctypes.windll.kernel32
        k.GetCurrentProcess.restype=wintypes.HANDLE
        k.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        k.SetPriorityClass.restype=wintypes.BOOL
        return bool(k.SetPriorityClass(k.GetCurrentProcess(),0x00004000))
    except Exception:return False

def configure_accelerator(scene):
    profile={'engine':scene.render.engine,'device':'native graphics backend','backend':'native','devices':[]}
    if scene.render.engine=='CYCLES':
        profile['device']=scene.cycles.device
        profile['backend']='scene configuration'
        try:
            prefs=bpy.context.preferences.addons['cycles'].preferences
            original=prefs.compute_device_type
            prefs.refresh_devices()
            saved={d.id:bool(d.use) for d in prefs.devices}
            if scene.cycles.device=='GPU':
                profile['backend']=original
                profile['devices']=[d.name for d in prefs.devices if d.use and d.type==original]
            elif not getattr(scene.cycles,'shading_system',False):
                selected=False
                try:
                    for backend in dict.fromkeys([original,'HIP','OPTIX','CUDA','ONEAPI','METAL']):
                        if backend=='NONE':continue
                        try:
                            prefs.compute_device_type=backend
                            prefs.refresh_devices()
                            candidates=[d for d in prefs.devices if d.type==backend]
                            if not candidates:continue
                            gpu=next((d for d in candidates if 'RX 6600' in d.name.upper()),candidates[0])
                            for d in prefs.devices:d.use=(d.id==gpu.id)
                            scene.cycles.device='GPU'
                            profile.update(device='GPU',backend=backend,devices=[gpu.name])
                            selected=True
                            break
                        except Exception:
                            scene.cycles.device='CPU'
                finally:
                    if not selected:
                        scene.cycles.device='CPU'
                        prefs.compute_device_type=original
                        prefs.refresh_devices()
                        for d in prefs.devices:d.use=saved.get(d.id,False)
        except Exception as exc:
            print('Accelerator GPU discovery unavailable: '+str(exc),flush=True)
    # EEVEE already renders on the GPU. Do not replace the engine or change quality.
    scene.render.threads_mode='FIXED'
    scene.render.threads=accelerator_threads(os.cpu_count())
    return profile

accelerator=None
if args.accelerate:
    profile=configure_accelerator(s)
    # Backend/device identity is a resume gate; don't mix CPU/GPU frames.
    profile_path=out/'accelerator-profile.json'
    if profile_path.exists():
        if json.loads(profile_path.read_text(encoding='utf-8'))!=profile:
            raise RuntimeError('Accelerator device changed. Disable Accelerator or choose a fresh output directory; cached frames were preserved.')
    elif any(out.glob('*-frames/*.jpg')):
        raise RuntimeError('Accelerator profile missing for cached frames; use a fresh output directory.')
    profile_path.write_text(json.dumps(profile,indent=2),encoding='utf-8')
    accelerator={'profile':profile,'cpu_threads':s.render.threads,'below_normal_cpu':lower_cpu_priority(),
                 'rendered_frames':0,'render_seconds':0.0,'yield_seconds':0.0,'foreground_yields':0,
                 'quality_changes':'none beyond existing preview policy','complete':False}
    print('ACCELERATOR '+json.dumps(accelerator),flush=True)
    (out/'accelerator-report.json').write_text(json.dumps(accelerator,indent=2),encoding='utf-8')

width=int(s.render.resolution_x*size/100);width-=width%2;height=int(s.render.resolution_y*size/100);height-=height%2
# Ensure even video dimensions for H.264. Blender renders 810*50%=405; encode to 404 by cropping.
for name,lo,hi in ranges:
 frames=out/(name+'-frames');frames.mkdir(exist_ok=True)
 s.render.filepath=str(frames.resolve())+'/'
 print(f'[{name}] {lo}-{hi} at {size}% ({fps:g} fps)',flush=True)
 start=time.monotonic();publish('rendering',name)
 if not args.encode_only:
  for j in range(lo,hi+1):
   checkpoint(name);path=frames/f'{j:04d}.jpg'
   if not valid_frame(path):
    t=time.monotonic();path.unlink(missing_ok=True);s.frame_set(j);s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    if not valid_frame(path):raise RuntimeError(f'Incomplete JPEG: {path}')
    frame_seconds=time.monotonic()-t
    delay=0.0
    if accelerator is not None:
     accelerator['rendered_frames']+=1
     accelerator['render_seconds']+=frame_seconds
     if j<hi:
      delay=accelerator_delay(frame_seconds,foreground_pid(),args.bridge_pid,os.getpid())
      if delay>0:
       before=time.monotonic();time.sleep(delay);delay=time.monotonic()-before
       accelerator['yield_seconds']+=delay
       accelerator['foreground_yields']+=1
     if accelerator['rendered_frames']%30==0:
      (out/'accelerator-report.json').write_text(json.dumps(accelerator,indent=2),encoding='utf-8')
    elapsed+=frame_seconds+delay;rendered+=1
   done+=1;publish('rendering',name)
 else:
  done+=hi-lo+1
 checkpoint(name);publish('encoding (ETA unavailable)',name)
 missing=[j for j in range(lo,hi+1) if not valid_frame(frames/f'{j:04d}.jpg')]
 if missing:raise RuntimeError(f'{name}: {len(missing)} missing or empty frames. Rerun render to resume. First missing: {missing[:12]}')
 video=out/(source.stem+'.mp4' if name=='full' else f'{source.stem}-{name}-preview.mp4')
 final_video=video;video=out/(video.stem+'.working.mp4')
 if video.exists():video.unlink()
 if ff:
  cmd=[ff,'-hide_banner','-loglevel','warning','-y','-framerate',str(fps),'-start_number',str(lo),'-i',str(frames/'%04d.jpg')]
  if audio:cmd+=['-ss',f'{(lo-first)/fps:.6f}','-i',str(audio)]
  if name=='full' and subs:cmd+=['-i',str(subs)]
  cmd+=['-map','0:v']
  if audio:cmd+=['-map','1:a']
  cmd+=['-frames:v',str(hi-lo+1),'-t',f'{(hi-lo+1)/fps:.6f}','-vf','crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p','-c:v','libx264','-preset','fast','-crf','16' if name=='full' else '20','-c:a','aac','-b:a','224k','-ar','48000']
  if name=='full' and subs:cmd+=['-map',('2:s' if audio else '1:s'),'-c:s','mov_text','-metadata:s:s:0','language=eng']
  cmd+=['-movflags','+faststart',str(video)];subprocess.run(cmd,check=True)
 else:
  # Blender's bundled FFmpeg encoder is the fallback when ffmpeg.exe is not on PATH.
  # A fresh video-editing scene avoids rendering the large 3D scene again.
  enc=bpy.data.scenes.new('RC3 encode '+name);enc.render.resolution_x=width;enc.render.resolution_y=height;enc.render.resolution_percentage=100;enc.render.fps=s.render.fps;enc.render.fps_base=s.render.fps_base;enc.frame_start=1;enc.frame_end=hi-lo+1;enc.frame_step=1;enc.render.use_sequencer=True;enc.render.use_compositing=False
  enc.view_settings.view_transform='Standard';enc.view_settings.look='None';enc.view_settings.exposure=0;enc.view_settings.gamma=1
  ed=enc.sequence_editor_create();im=ed.strips.new_image('Rendered frames',str(frames/f'{lo:04d}.jpg'),1,1)
  for j in range(lo+1,hi+1):im.elements.append(f'{j:04d}.jpg')
  if audio:
   au=ed.strips.new_sound('Original mix',str(audio),2,1-(lo-first));au.frame_final_start=1;au.frame_final_end=hi-lo+2
  enc.render.image_settings.file_format='FFMPEG';enc.render.ffmpeg.format='MPEG4';enc.render.ffmpeg.codec='H264';enc.render.ffmpeg.constant_rate_factor='HIGH';enc.render.ffmpeg.ffmpeg_preset='GOOD';enc.render.ffmpeg.audio_codec='AAC';enc.render.ffmpeg.audio_bitrate=224;enc.render.ffmpeg.audio_mixrate=48000;enc.render.ffmpeg.audio_channels='STEREO';enc.render.filepath=str(video)
  # No scene save: the original production file stays untouched.
  bpy.ops.render.render(animation=True,scene=enc.name)
  # Blender may append a frame-range suffix to the output file.
  if not video.is_file():
   candidates=list(out.glob(video.stem+'*.mp4'))
   if len(candidates)==1:candidates[0].replace(video)
  bpy.data.scenes.remove(enc)
 if not video.is_file() or video.stat().st_size<100:raise RuntimeError(f'Encoding failed: {video}')
 video.replace(final_video);video=final_video
 checkpoint(name)
 log.append({'shot':name,'first_frame':lo,'last_frame':hi,'fps':fps,'output':video.name,'elapsed_seconds':round(time.monotonic()-start,2),'bytes':video.stat().st_size,'encoder':'external ffmpeg' if ff else 'Blender built-in'})
 (out/'render-report.json').write_text(json.dumps(log,indent=2));print('SAVED',video,flush=True)
if accelerator is not None:
 accelerator['complete']=True
 (out/'accelerator-report.json').write_text(json.dumps(accelerator,indent=2),encoding='utf-8')
publish('complete','');print('Finished. Return the MP4(s) for artistic review.',flush=True)
