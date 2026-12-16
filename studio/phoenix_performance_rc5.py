"""Reusable anticipation, burst, settle and secondary response curves."""
import math
FPS=60
FRAMES=8*FPS
# t, crouch, lateral shift, yaw, left arm, right arm, energy, spirit
BEATS=(
(0,0,0,0,0,0,0,0),(.65,.03,-.02,-7,.10,.04,.08,0),
(1.45,.14,-.08,-19,.32,.15,.38,0),(2.5,.16,-.075,-24,.48,.35,.61,0),
(3.45,.19,-.055,-18,.52,.47,.85,0),(3.90,.20,-.045,-15,.55,.52,.92,0),
(4.08,.035,.045,10,.96,1.0,1,.9),(4.22,.008,.065,16,.85,.98,1,1),
(4.55,.026,.035,5,.65,.90,.98,1),(5.55,.035,.02,-5,.58,.72,.86,.92),
(6.35,.06,-.015,-4,.37,.54,.60,.65),(7.2,.035,0,0,.18,.25,.22,.20),
(7.95,0,0,0,.02,.05,0,0),(8,0,0,0,0,0,0,0))
KEYS=('crouch','shift','yaw','left','right','energy','phoenix')
def ease(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)
def sample(t):
    t=max(0.,min(8.,float(t)))
    for a,b in zip(BEATS,BEATS[1:]):
        if t<=b[0]:
            x=ease((t-a[0])/(b[0]-a[0]));d=dict(zip(KEYS,(v+(w-v)*x for v,w in zip(a[1:],b[1:]))));break
    d['t']=t;d['gather']=ease((t-1.3)/1.5)*(1-ease((t-3.90)/.22))
    # Delayed damped follow-through, independently available to hair, cloth and camera.
    q=max(0,t-4.02);d['impulse']=math.exp(-2.7*q)*math.sin(8.5*q) if t>=4.02 else 0.
    d['pulse']=d['energy']*(.94+.06*math.sin(13*t)**2)
    d['eye']=min(1.,d['energy']*1.35);d['cape']=d['impulse']+.15*d['energy']*math.sin(4*t)
    d['step']=ease((t-.35)/1.12);d['return_step']=ease((t-6.75)/1.05)
    return d
def timeline():return [sample(i/FPS) for i in range(FRAMES)]
