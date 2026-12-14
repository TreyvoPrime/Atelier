"""Reviewed pure planning adapters; no arbitrary command execution or rendering."""
from studio.core_state import canonical
from studio.motion_timing import step_schedule


def _args(p, suffix):
    return p['inputs'][p['scope']+'.'+suffix]


def world(p, deps):
    from studio import ascension as a
    return canonical(a.world_state(**_args(p,'world'))).encode()


def rig(p, deps):
    from studio import ascension as a
    return canonical(a.rig_qualification(**_args(p,'rig'))).encode()


def timing(p, deps):
    return canonical({'phases':step_schedule(**_args(p,'timing')),
                      'scope':'mathematical step schedule; not baked animation'}).encode()


def budget(p, deps):
    from studio import ascension as a
    return canonical(a.render_budget(**_args(p,'budget'))).encode()


def urban_ward(p,deps):
    from forge.urban_grammar import plan_ward
    return canonical(plan_ward(**_args(p,'ward'))).encode()


def urban_audit(p,deps):
    import json
    from forge.urban_grammar import audit
    if len(deps)!=1: raise ValueError('Require one ward plan dependency')
    result=audit(json.loads(next(iter(deps.values()))))
    if not result['passed']: raise ValueError('Invalid ward envelopes')
    return canonical(result).encode()


def environment_city(p,deps):
    from forge.environment_v3 import city_plan,inspect_city
    plan=city_plan(_args(p,'city'))
    if not inspect_city(plan)['passed']: raise ValueError('City reservation audit failed')
    return canonical(plan).encode()


def environment_audit(p,deps):
    import json
    from forge.environment_v3 import inspect_city
    if len(deps)!=1: raise ValueError('Require one city plan')
    result=inspect_city(json.loads(next(iter(deps.values()))))
    if not result['passed']: raise ValueError(str(result))
    return canonical(result).encode()


def genesis4_city(p,deps):
    from forge.environment_v4 import city_v4
    return canonical(city_v4(_args(p,'city4'))).encode()


def genesis4_surface(p,deps):
    from forge.surface_memory import surface_fields
    return canonical(surface_fields(_args(p,'surface'))).encode()


def genesis4_monument(p,deps):
    from forge.monumental_composition import compose
    return canonical(compose(_args(p,'landmark'))).encode()


HANDLERS={'genesis4_city':genesis4_city,'genesis4_surface':genesis4_surface,'genesis4_monument':genesis4_monument,'environment_city_audit':environment_audit,'environment_city_plan':environment_city,'world_state':world,'rig_qualification':rig,'motion_timing':timing,'render_budget':budget,
          'urban_ward_plan':urban_ward,'urban_ward_audit':urban_audit}
