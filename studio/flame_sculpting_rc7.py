"""RC7 layered illustrated flame geometry based on RC5's FlameProfile.
Fixed topology per seed enables shape key animation. Artistic geometry only.
"""
import math
import numpy as np
from studio.effects_flow import FlameProfile


def sculpt(seed,t,energy=1.,velocity=0.,sections=32):
    """A main tongue plus two separately tapered curved tributaries.
    Local Z up; width and core profile inherit RC5. Return vertices, quad faces, UV.
    Energy is used by the caller to scale/animate visibility, not collapse geometry.
    """
    if type(seed) is not int or not np.isfinite([t,energy,velocity]).all() or not 0<=energy<=1 or not 8<=sections<=96:raise ValueError('Flame parameters')
    profile=FlameProfile(seed,advection=6.8,turbulence=.39,lean=.21)
    vertices=[];faces=[];uv=[]
    # Branches leave the primary tongue at different heights and curve back with flow.
    for branch,(start,span,side,width) in enumerate(((0.,1.,0,1.),(.18,.58,-1,.43),(.36,.56,1,.35))):
        off=len(vertices);phase=seed*2.399963+branch*1.71
        for j,s in enumerate(np.linspace(0,1,sections)):
            u=start+span*s;sample=profile.section(float(u),t,1.,velocity)
            base=sample['center'];w=max(.002,(sample['right']-sample['left'])*.5)
            branch_curve=side*(.05+.32*s**1.25+.085*math.sin(8*s-3*t+phase)*s)
            bend=base+branch_curve;half=max(.001,w*width*(1 if branch==0 else (.24+.76*math.sin(math.pi*s)**.7))*(1-s*.96)**(.15 if branch==0 else .55))
            # Two curved depth sheets per branch, with continuous coherent edge motion.
            for plane in range(2):
                for i in range(5):
                    q=i/2-1.;ripple=.05*half*math.sin(11*u-4*t+q*2+phase);x=bend+q*half*(.74 if plane==0 else .23)+ripple;y=q*half*(.17 if plane==0 else .57)+.20*half*(1-q*q)*math.sin(5*u-3*t+phase)+.045*side*s;z=u+.04*math.sin(7*u-3*t+phase)*s*(1-s)
                    vertices.append((x,y,z));uv.append((i/4,float(s)))
        for j in range(sections-1):
            for plane in range(2):
                for i in range(4):
                    a=off+j*10+plane*5+i;faces.append((a,a+1,a+11,a+10))
    return np.array(vertices,float),np.array(faces,int),np.array(uv,float)
