"""Reusable procedural stylized VFX profile, not a full shader or fluid simulation.
Samples coherent moving silhouettes and energy layers for a future renderer.
"""
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class FlameProfile:
    seed:int=0
    advection:float=2.0
    turbulence:float=.22
    lean:float=.34

    def section(self,u,t,energy,emitter_velocity=0.):
        if not all(math.isfinite(v) for v in (u,t,energy,emitter_velocity)):raise ValueError('nonfinite sample')
        u=max(0.,min(1.,u));e=max(0.,min(1.,energy));p=self.seed*2.399963
        # Phase moves upward with time instead of rigidly rotating the whole shape.
        q=9*u-self.advection*t+p
        n=.55*math.sin(q)+.28*math.sin(1.83*q+p)+.17*math.sin(3.17*q-p)
        bend=u**1.6*(self.turbulence*n-self.lean*math.tanh(emitter_velocity))
        envelope=(.45+.72*math.sin(math.pi*u))*(1-u)**.73
        w=e*envelope*(1+self.turbulence*n)
        asymmetric=.18*w*math.sin(1.3*q-p)
        return {'center':bend,'left':bend-w+asymmetric,'right':bend+w+asymmetric,
                'core_halfwidth':w*(.43-.24*u),'opacity':e*(1-u)**.45,
                'emission':e*(1-.7*u)}

    def outline(self,t,energy,emitter_velocity=0.,samples=48):
        if samples<4:raise ValueError('at least four sections')
        return [self.section(i/(samples-1),t,energy,emitter_velocity) for i in range(samples)]
