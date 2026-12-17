import math
import numpy as np
import pytest
from studio.dynamic_performance import Track
from studio.locomotion_rc3 import ContactTimeline, Proportions, contact_report, anchor
from studio.pose_first import RUN_KEYS, WALK_KEYS, pose_at, authored_movement
from studio.living_performance import STYLES

@pytest.mark.parametrize('keys',[RUN_KEYS,WALK_KEYS])
def test_pose_interpolation(keys):
    for row in keys:
        np.testing.assert_allclose(pose_at(row[0],keys),row[1:],atol=1e-12)
    for a,b in zip(keys[:-1],keys[1:]):
        v=np.array([pose_at(p,keys) for p in np.linspace(a[0],b[0],21)])
        assert np.all(v>=np.minimum(a[1:],b[1:])-1e-10)
        assert np.all(v<=np.maximum(a[1:],b[1:])+1e-10)
    eps=1e-6
    np.testing.assert_allclose((pose_at(0,keys)-pose_at(1-eps,keys))/eps,
                               (pose_at(eps,keys)-pose_at(0,keys))/eps,atol=1e-3)

def curve(d):
    r=5.
    a=d/r
    return (r*(1-math.cos(a)),-r*math.sin(a),a)

def slope(x,y):
    return .08*x-.035*y

@pytest.mark.parametrize('leg,width',[(.72,.19),(.90,.23),(1.10,.28)])
@pytest.mark.parametrize('path,ground',[(lambda d:(0.,-d,0.),lambda x,y:0.),(curve,slope)])
@pytest.mark.parametrize('speed',[1.4,3.8])
def test_contact_timeline(leg,width,path,ground,speed):
    track=Track((0.,1.,2.,4.,5.,6.),(0.,0.,1.1,speed,0.,0.))
    body=Proportions(leg,width)
    take=ContactTimeline(track,body,path,ground)
    samples=[take.sample(t) for t in np.linspace(0,take.end_time,501)]
    assert contact_report(samples,501,ground)['passed']
    for side in ('L','R'):
        assert samples[-1][side]['contact']
        np.testing.assert_allclose(samples[-1][side]['target'],anchor(track,6.,side,body,path,ground))
        assert all(a.end<=b.start+1e-9 for a,b in zip(take.events[side],take.events[side][1:]))

def test_terrain_offset():
    track=Track((0.,1.,2.),(0.,2.,0.))
    for t in np.linspace(0,2,21):
        a=authored_movement(t,track,STYLES['urgent'])
        b=authored_movement(t,track,STYLES['urgent'],ground=lambda x,y:.25)
        for side in ('L','R'):
            np.testing.assert_allclose(b['feet'][side]['target']-a['feet'][side]['target'],[0,0,.25])

def test_incomplete_and_bad_contact():
    track=Track((0.,1.),(0.,0.))
    take=ContactTimeline(track)
    a,b=take.sample(0),take.sample(1)
    assert not contact_report([a],2)['passed']
    b['L']['target'][0]+=.02
    assert not contact_report([a,b],2)['passed']

def test_idle_no_spurious_steps():
    take=ContactTimeline(Track((0.,2.),(0.,0.)))
    assert not any(take.events.values())
    assert all(x['contact'] for x in take.sample(1).values())
