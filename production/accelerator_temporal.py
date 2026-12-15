"""Experimental optical-flow midpoint; never promote an inferred frame to delivery."""
import argparse
import json
from pathlib import Path


def midpoint(a,b):
    import cv2
    import numpy as np
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=3 or a.dtype!=np.uint8 or b.dtype!=np.uint8:
        raise ValueError('Matched RGB8 frames required')
    h,w=a.shape[:2]
    if not 16<=min(h,w) or h*w>3840*2160: raise ValueError('Frame outside research budget')
    ga,gb=(cv2.cvtColor(x,cv2.COLOR_RGB2GRAY) for x in (a,b))
    def flow(x,y): return cv2.calcOpticalFlowFarneback(x,y,None,.5,4,21,3,5,1.2,0)
    ab,ba=flow(ga,gb),flow(gb,ga)
    grid=np.stack(np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32)),axis=-1)
    def warp(x,coords): return cv2.remap(x,coords,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    error=np.linalg.norm(ab+warp(ba,grid+ab),axis=-1)
    valid=(grid[:,:,0]+ab[:,:,0]>=0)&(grid[:,:,0]+ab[:,:,0]<w)&(grid[:,:,1]+ab[:,:,1]>=0)&(grid[:,:,1]+ab[:,:,1]<h)
    residual=np.abs(a.astype(np.float32)-warp(b,grid+ab).astype(np.float32)).mean(axis=2)
    risk=float(np.mean((error>1.5)|(residual>20)|~valid))
    left=warp(a,grid-ab*.5); right=warp(b,grid-ba*.5)
    result=cv2.addWeighted(left,.5,right,.5,0)
    return result,{'risky_fraction':risk,'candidate_allowed':risk<=.05,'scope':'Heuristic motion/occlusion screening, not proof of fidelity'}


def qualify(candidate,reference,diagnostics):
    import numpy as np
    if candidate.shape!=reference.shape: raise ValueError('Reference dimensions differ')
    err=np.abs(candidate.astype(np.float32)-reference.astype(np.float32))
    mae=float(err.mean()); p95=float(np.percentile(err,95))
    return {'mae_8bit':mae,'p95_error_8bit':p95,'exact_pixels':bool(np.array_equal(candidate,reference)),
            'sample_passed':bool(diagnostics['candidate_allowed'] and mae<=2 and p95<=8),'delivery_approved':False}


def main():
    from PIL import Image
    import numpy as np
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('left',type=Path); p.add_argument('right',type=Path); p.add_argument('output',type=Path)
    p.add_argument('--reference',type=Path); p.add_argument('--same-shot',action='store_true',required=True); a=p.parse_args()
    def read(path):
        with Image.open(path) as im:
            if im.mode!='RGB': raise ValueError('RGB frames only')
            return np.array(im)
    candidate,diag=midpoint(read(a.left),read(a.right))
    report={**diag,'state':'unapproved_temporal_candidate','delivery_approved':False}
    if a.reference: report.update(qualify(candidate,read(a.reference),diag))
    if not diag['candidate_allowed'] or (a.reference and not report['sample_passed']):
        report['state']='rejected_render_original'; print(json.dumps(report,indent=2)); return 1
    with a.output.open('xb') as f: Image.fromarray(candidate).save(f,format='PNG')
    print(json.dumps(report,indent=2)); return 0

if __name__=='__main__': raise SystemExit(main())
