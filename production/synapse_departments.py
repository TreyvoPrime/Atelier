"""Reviewed pure planning adapters; no arbitrary command execution or rendering."""
from studio import ascension as a
from studio.core_state import canonical
from studio.motion_timing import step_schedule


def _args(p, suffix):
    return p['inputs'][p['scope']+'.'+suffix]


def world(p, deps):
    return canonical(a.world_state(**_args(p,'world'))).encode()


def rig(p, deps):
    return canonical(a.rig_qualification(**_args(p,'rig'))).encode()


def timing(p, deps):
    return canonical({'phases':step_schedule(**_args(p,'timing')),
                      'scope':'mathematical step schedule; not baked animation'}).encode()


def budget(p, deps):
    return canonical(a.render_budget(**_args(p,'budget'))).encode()


HANDLERS={'world_state':world,'rig_qualification':rig,'motion_timing':timing,'render_budget':budget}
