"""Optional local DINOv2 specialist, compatible with the Neural Academy feature contract."""
from collections import Counter, OrderedDict
from hashlib import sha256, file_digest
from io import BytesIO
import json
from pathlib import Path
import re
import tempfile
from time import perf_counter

MODEL_SHA='83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea'
FEATURE_VERSION='dinov2-cls-rgbstats-v1'
ORT_PROVIDERS=('CPUExecutionProvider','DmlExecutionProvider','CUDAExecutionProvider','CoreMLExecutionProvider')


def pinned_model(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>100_000_000: raise ValueError('Missing or oversized pinned DINOv2 model; no download attempted')
    with p.open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=MODEL_SHA: raise ValueError('DINOv2 model revision mismatch')
    return p


def preprocess(data):
    import numpy as np
    from PIL import Image
    if not isinstance(data,bytes) or not 0<len(data)<=32*1024*1024: raise ValueError('Image byte budget')
    with Image.open(BytesIO(data)) as src:
        if max(src.size)>4096 or max(src.size)/min(src.size)>10: raise ValueError('Image dimension budget')
        im=src.convert('RGB'); w,h=im.size
        resized=im.resize((round(w*256/min(w,h)),round(h*256/min(w,h))),Image.Resampling.BICUBIC)
        crop=resized.crop(((resized.width-224)//2,(resized.height-224)//2,(resized.width-224)//2+224,(resized.height-224)//2+224))
        x=np.asarray(crop,dtype=np.float32)/255
        x=(x-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
        full=np.asarray(im.resize((160,90)),dtype=np.float32)/255
    luma=full@np.array([.2126,.7152,.0722],np.float32)
    stats=np.r_[full.mean((0,1)),full.std((0,1)),luma.mean(),luma.std(),np.quantile(luma,[.05,.25,.5,.75,.95]),(luma<.03).mean(),(luma>.97).mean()]
    return np.ascontiguousarray(x.transpose(2,0,1)[None]),stats.astype(np.float32)


class FeatureCache:
    """One immutable model/session context; exact-image LRU, no cross-device reuse."""
    def __init__(self,infer,capacity=128):
        if type(capacity) is not int or not 1<=capacity<=256: raise ValueError('Feature cache budget')
        self.infer=infer; self.capacity=capacity; self.cache=OrderedDict(); self.hits=0; self.calls=0

    def extract(self,data,*,reuse=True):
        import numpy as np
        key=sha256(data).hexdigest()
        if reuse and key in self.cache:
            self.hits+=1; self.cache.move_to_end(key); return self.cache[key].copy()
        x,stats=preprocess(data); result=np.asarray(self.infer(x)); self.calls+=1
        vec=result[0,0] if result.ndim==3 else result[0] if result.ndim==2 else result
        if vec.shape!=(384,) or not np.isfinite(vec).all(): raise ValueError('Invalid DINOv2 embedding')
        norm=float(np.linalg.norm(vec))
        if not np.isfinite(norm) or norm<1e-8: raise ValueError('Degenerate embedding')
        out=np.r_[vec/norm,stats].astype(np.float32)
        self.cache[key]=out.copy(); self.cache.move_to_end(key)
        while len(self.cache)>self.capacity: self.cache.popitem(last=False)
        return out


def compare_features(reference,candidate):
    import numpy as np
    a,b=np.asarray(reference),np.asarray(candidate)
    if a.shape!=(399,) or b.shape!=(399,) or not np.isfinite(a).all() or not np.isfinite(b).all(): raise ValueError('Feature mismatch')
    cosine=float(np.dot(a[:384],b[:384])/(np.linalg.norm(a[:384])*np.linalg.norm(b[:384])))
    error=float(np.max(np.abs(a[384:]-b[384:])))
    return {'embedding_cosine':cosine,'rgb_stats_max_error':error,'passed':cosine>=.995 and error<=1e-6,
            'scope':'feature agreement only; not visual task accuracy'}


class DinoSession:
    """Explicit ORT provider or OpenVINO device, pinned bytes, one persistent session."""
    def __init__(self,path,backend):
        import numpy as np
        path=pinned_model(path); self.backend=backend; self.temp=None; self.closed=False
        start=perf_counter()
        if backend.startswith('ort:'):
            import onnxruntime as ort
            provider=backend[4:]
            if provider not in ORT_PROVIDERS or provider not in ort.get_available_providers(): raise ValueError('Requested ONNX provider unavailable')
            self.temp=tempfile.TemporaryDirectory(); opts=ort.SessionOptions()
            opts.enable_mem_pattern=False; opts.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
            opts.enable_profiling=True; opts.profile_file_prefix=str(Path(self.temp.name)/'ort')
            try:
                self.session=ort.InferenceSession(str(path),sess_options=opts,providers=[provider] if provider=='CPUExecutionProvider' else [provider,'CPUExecutionProvider'])
                self.session.disable_fallback(); inputs=self.session.get_inputs()
                if len(inputs)!=1 or inputs[0].type!='tensor(float)': raise ValueError('Unexpected DINO input')
                output=next((n for n in ('last_hidden_state','pooler_output') if n in [o.name for o in self.session.get_outputs()]),None)
                if output is None: raise ValueError('Unexpected DINO outputs')
                self.infer=lambda x:self.session.run([output],{inputs[0].name:x})[0]
            except Exception:
                self.temp.cleanup(); raise
            self.version=ort.__version__; self.device=None
        elif backend.startswith('ov:'):
            import openvino as ov
            device=backend[3:]
            if not re.fullmatch(r'(CPU|GPU|NPU)(\.\d+)?',device): raise ValueError('Require explicit OpenVINO device')
            core=ov.Core()
            if device not in core.available_devices: raise ValueError('Requested OpenVINO device unavailable')
            model=core.read_model(str(path))
            if len(model.inputs)!=1: raise ValueError('Unexpected DINO input')
            model.reshape({model.input(0):[1,3,224,224]})
            self.session=core.compile_model(model,device)
            self.device=list(self.session.get_property('EXECUTION_DEVICES'))
            if not self.device or any(d.split('.')[0]!=device.split('.')[0] for d in self.device) or ('.' in device and self.device!=[device]): raise ValueError('Unexpected OpenVINO execution device')
            outputs={name:o for o in self.session.outputs for name in o.get_names()}
            port=next((outputs[n] for n in ('last_hidden_state','pooler_output') if n in outputs),None)
            if port is None: raise ValueError('Unexpected DINO outputs')
            self.infer=lambda x:np.asarray(self.session([x])[port]); self.version=ov.__version__
        else: raise ValueError('Unknown inference backend')
        self.setup_seconds=perf_counter()-start; self.features=FeatureCache(self.infer)

    def close(self):
        if self.closed: raise ValueError('Session already closed')
        self.closed=True; events={}; observed=None
        if self.backend.startswith('ort:'):
            try:
                path=self.session.end_profiling(); rows=json.loads(Path(path).read_text(encoding='utf-8'))
                events=dict(Counter(r['args']['provider'] for r in rows if r.get('cat')=='Node' and r.get('args',{}).get('provider')))
                observed=events.get(self.backend[4:],0)>0
            finally: self.temp.cleanup()
        else: observed=self.features.calls>0
        return {'backend':self.backend,'runtime_version':self.version,'model_sha256':MODEL_SHA,
                'setup_seconds':self.setup_seconds,'requested_execution_observed':observed,
                'observed_devices':self.device,'profiled_provider_events':events,
                'cpu_node_fallback_observed':bool(self.backend.startswith('ort:') and self.backend!='ort:CPUExecutionProvider' and events.get('CPUExecutionProvider',0)),
                'inference_calls':self.features.calls,'cache_hits':self.features.hits,'scope':'runtime reported placement; not hardware utilization or artistic quality'}
