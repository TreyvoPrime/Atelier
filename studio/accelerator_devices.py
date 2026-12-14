"""Optional, explicit device probes. No downloads, device auto-fallback or power changes."""
import importlib.metadata as metadata
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter


def version(name):
    try: return metadata.version(name)
    except metadata.PackageNotFoundError: return None


def inventory():
    result={'os':platform.platform(),'machine':platform.machine(),'cpu':platform.processor() or None,
            'logical_threads':os.cpu_count(),'total_bytes':None,'available_bytes':None,
            'free_bytes':shutil.disk_usage('.').free,'gpus':[],'npus':[],
            'runtimes':{k:version(k) for k in ('bpy','numpy','onnxruntime','onnxruntime-directml','openvino','psutil')},
            'ffmpeg':bool(shutil.which('ffmpeg')),'errors':[]}
    try:
        import psutil
        m=psutil.virtual_memory(); result.update(total_bytes=m.total,available_bytes=m.available)
    except ImportError: pass
    if os.name=='nt':
        script='''$cpu=Get-CimInstance Win32_Processor | Select-Object Name,NumberOfLogicalProcessors
$gpu=@(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,PNPDeviceID)
$npu=@(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object {$_.Class -eq 'ComputeAccelerator' -or $_.FriendlyName -match 'NPU|Neural Processing|AI Boost'} | Select-Object FriendlyName,Class,Status)
$os=Get-CimInstance Win32_OperatingSystem
@{cpu=@($cpu);gpu=$gpu;npu=$npu;totalKiB=$os.TotalVisibleMemorySize;freeKiB=$os.FreePhysicalMemory} | ConvertTo-Json -Depth 5 -Compress'''
        try:
            data=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],timeout=25))
            result.update(cpu=data['cpu'],gpus=data['gpu'],npus=data['npu'],total_bytes=int(data['totalKiB'])*1024,available_bytes=int(data['freeKiB'])*1024)
        except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc: result['errors'].append(type(exc).__name__+': Windows inventory unavailable')
    if result['runtimes']['openvino']:
        try:
            from openvino import Core
            result['openvino_devices']=list(Core().available_devices)
        except Exception as exc: result['errors'].append(type(exc).__name__+': OpenVINO discovery failed')
    if result['runtimes']['onnxruntime'] or result['runtimes']['onnxruntime-directml']:
        try:
            import onnxruntime as ort
            result['onnx_providers']=ort.get_available_providers()
        except Exception as exc: result['errors'].append(type(exc).__name__+': ONNX discovery failed')
    result['scope']='inventory only; an empty list may mean detection unavailable; no device qualification implied'
    return result


def openvino_probe(device,repeats=5):
    """Small exact-device graph. CPU/GPU/NPU qualification is workload-specific."""
    if not isinstance(device,str) or not re.fullmatch(r'(CPU|GPU|NPU)(\.\d+)?',device): raise ValueError('Explicit device required; no AUTO/HETERO')
    if type(repeats) is not int or not 3<=repeats<=20: raise ValueError('Probe repeat budget')
    import numpy as np
    import openvino as ov
    import openvino.opset13 as ops
    core=ov.Core()
    if device not in core.available_devices: raise ValueError('Requested device unavailable')
    rng=np.random.default_rng(1234)
    x=rng.uniform(-1,1,(1,128)).astype(np.float32); w=rng.uniform(-1,1,(128,128)).astype(np.float32)
    p=ops.parameter([1,128],np.float32); model=ov.Model([ops.relu(ops.matmul(p,ops.constant(w),False,False))],[p],'accelerator-probe')
    t=perf_counter(); compiled=core.compile_model(model,device); compile_seconds=perf_counter()-t
    observed=list(compiled.get_property('EXECUTION_DEVICES'))
    if not observed or any(d.split('.')[0]!=device.split('.')[0] for d in observed) or ('.' in device and observed!=[device]):
        raise ValueError('Unexpected runtime execution device')
    ref=np.maximum(x.astype(np.float64)@w.astype(np.float64),0); samples=[]; error=0.
    for _ in range(repeats+1):
        t=perf_counter(); output=np.asarray(compiled([x])[compiled.output(0)]); samples.append(perf_counter()-t)
        error=max(error,float(np.max(np.abs(output-ref))))
        if not np.isfinite(output).all() or not np.allclose(output,ref,rtol=.02,atol=.05): raise ValueError('Device numerical mismatch')
    return {'backend':'openvino','runtime_version':ov.__version__,'requested_device':device,'observed_devices':observed,
            'compile_seconds':compile_seconds,'first_seconds':samples[0],'median_seconds':median(samples[1:]),
            'max_absolute_error':error,'qualified':True,'scope':'synthetic matmul/ReLU; not DINOv2, renderer or power qualification'}


ENCODERS=('libx264','h264_amf','h264_qsv','h264_nvenc','h264_videotoolbox')


def encoder_probe(encoder):
    """Encode/decode a short synthetic sequence; a listed encoder may still fail."""
    if encoder not in ENCODERS: raise ValueError('Unsupported encoder')
    exe=shutil.which('ffmpeg')
    if not exe: raise ValueError('FFmpeg unavailable')
    with tempfile.TemporaryDirectory(prefix='atelier-encoder-') as d:
        path=Path(d)/'probe.mp4'; t=perf_counter()
        p=subprocess.run([exe,'-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=24',
                          '-frames:v','24','-an','-pix_fmt','yuv420p','-c:v',encoder,'-n',str(path)],capture_output=True,timeout=30)
        elapsed=perf_counter()-t
        if p.returncode or not path.is_file(): raise ValueError('Encoder execution failed: '+p.stderr[-800:].decode('utf-8','replace'))
        p=subprocess.run([exe,'-nostdin','-v','error','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,timeout=30)
        if p.returncode or len(p.stdout)!=24*320*180*3: raise ValueError('Encoded sequence did not decode to 24 expected frames')
        return {'encoder':encoder,'qualified':True,'frames':24,'seconds':elapsed,'file_bytes':path.stat().st_size,
                'scope':'synthetic encode/decode; hardware residency and production visual quality not measured'}
