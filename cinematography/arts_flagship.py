"""The Imperial Capital: 20-second authored candidate, requires scene calibration.
The binding file supplies existing object/bone names; the offsets are review candidates.
No replacement geometry or actor animation is generated.
"""
import argparse
import json
from pathlib import Path
from cinematography.arts_blender import hashfile
from cinematography.arts_unity import montage, require


def recipe(bindings, stage_sha256):
    require(set(bindings)=={'city','street','character','background','reveal'},'five explicit stage anchors required')
    require(all(isinstance(v,dict) and isinstance(v.get('object'),str) and v['object'] for v in bindings.values()),'invalid object bindings')
    data=[('aerial',4,'city',[[-18,-26,20],[4,-17,12],[8,-10,7]],'zoom',24,28,['city'],'revealing'),
          ('street',3,'street',[[2,-9,1.3],[-1,-4,1.2]],'zoom',28,32,['street'],'revealing'),
          ('medium',3,'character',[[.45,-3.5,.1],[.2,-3.0,.1]],'zoom',35,45,['character'],'restrained'),
          ('perspective',3,'character',[[0,-3,0],[0,-6,0]],'dolly_zoom',35,70,['character'],'dramatic'),
          ('focus',3,'character',[[.2,-4,0],[.2,-4,0]],'zoom',50,50,['character','background'],'reflective'),
          ('final-reveal',4,'reveal',[[-3,-8,1],[3,-12,3]],'zoom',35,28,['reveal'],'revealing')]
    arts={}; shots=[]
    for name,seconds,subject,path,mode,l0,l1,focus,profile in data:
        n=seconds*24; points=[[round(i*(n-1)/(len(path)-1)),v] for i,v in enumerate(path)]
        arts[name]={'id':name,'anchor':subject,'path':points,'profile':profile,'optics':{'mode':mode,'start':l0,'end':l1,'aperture':4 if name!='aerial' else 11},'focus':focus,'aim_offset':[0,0,0]}
        # Legacy shot schema provides range and cut authority; this is NOT a baseline render plan.
        shots.append({'id':name,'purpose':name,'subject':None,'seconds':seconds,'lens':l0,'movement':'static','transition':'cut','eye':path[0],'aim':[0,0,0]})
    plan={'scene':'imperial-capital-arts-v1','location':'radawn','fps':24,'shots':shots,'audio':[]}
    ranges=[]; a=1
    for s in shots:
        b=a+s['seconds']*24-1; ranges.append((s,a,b)); a=b+1
    assert montage(plan,ranges)['edit_frames']==480
    return {'stage_sha256':stage_sha256,'plan':plan,'arts':arts,'bindings':bindings}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('stage','bindings','out'): p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args(); spec=recipe(json.loads(a.bindings.read_text()),hashfile(a.stage))
    with a.out.open('x',encoding='utf8') as f: json.dump(spec,f,indent=2)
