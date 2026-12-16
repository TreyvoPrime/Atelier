"""Reusable, deterministic Frugal procedures; creative values remain operator inputs."""
from math import isfinite, isclose
from studio.accelerator_v10 import VERSION as V10, LIMITS, digest, compile_directive

VERSION='atelier.procedure/1'
CATALOG={
    'lens':'camera.lens','aperture':'camera.aperture','horizontal_shift':'camera.shift',
    'vertical_shift':'camera.shift_y','light_balance':'light.energy',
    'soften_local_light':'light.radius','soften_sun':'light.sun_angle',
    'surface_roughness':'material.roughness','surface_metallic':'material.metallic',
    'surface_specular':'material.specular',
}


def tasks(plan, request):
    required={'version','expected_plan','procedures','max_operations','max_panels','max_frames'}
    if not isinstance(request,dict) or set(request)!=required or request['version']!=VERSION or digest(plan)!=request['expected_plan']:
        raise ValueError('Invalid procedure request or stale plan')
    shots=plan['shots']; fps=plan['fps']
    if type(fps) is not int or fps not in (12,24,30) or not 1<=len(shots)<=80:
        raise ValueError('Unsupported timeline')
    frames=sum(round(s['seconds']*fps) for s in shots)
    for key,actual,cap in [('max_panels',len(shots),80),('max_frames',frames,7200),('max_operations',1,32)]:
        if type(request[key]) is not int or not actual<=request[key]<=cap: raise ValueError('Budget exceeded: '+key)
    procedures=request['procedures']
    if not isinstance(procedures,list) or not 1<=len(procedures)<=32: raise ValueError('Declare 1..32 procedures')
    selected=[]; seen=set()
    for row in procedures:
        if not isinstance(row,dict) or set(row)!={'procedure','targets','mode','value'} or row['procedure'] not in CATALOG or row['mode'] not in ('set','scale'):
            raise ValueError('Unsupported procedure; no automatic fallback')
        targets=row['targets']; value=row['value']
        if not isinstance(targets,list) or not targets or len(targets)>32 or type(value) not in (int,float) or not isfinite(value):
            raise ValueError('Explicit bounded targets and finite value required')
        if row['mode']=='scale' and not 0<=value<=4: raise ValueError('Scale must be between zero and four')
        op=CATALOG[row['procedure']]
        for target in targets:
            if not isinstance(target,str) or not 1<=len(target)<=200 or (op,target) in seen:
                raise ValueError('Invalid or duplicate property target')
            seen.add((op,target)); selected.append({'op':op,'target':target,'mode':row['mode'],'value':value})
            if len(selected)>request['max_operations']: raise ValueError('Operation budget exceeded')
    return sorted(selected,key=lambda x:(x['op'],x['target']))


def expand(plan,request,static_values):
    """Use exact plan values and values captured by the trusted native adapter."""
    selected=tasks(plan,request); shots={s['id']:s for s in plan['shots']}; ops=[]; unchanged=[]
    expected_static={(r['op'],r['target']) for r in selected if not r['op'].startswith('camera.')}
    if set(static_values)!=expected_static: raise ValueError('Exact requested native value set required')
    for row in selected:
        op,target=row['op'],row['target']
        if op.startswith('camera.'):
            field=op.split('.')[1]
            if target not in shots or field not in shots[target] or (field=='lens' and shots[target].get('projection','PERSP')!='PERSP'):
                raise ValueError('Unavailable camera field: '+target+'/'+field)
            before=shots[target][field]
        else: before=static_values[(op,target)]
        if type(before) not in (int,float) or not isfinite(before): raise ValueError('Invalid current value')
        after=row['value'] if row['mode']=='set' else before*row['value']
        if not isfinite(after): raise ValueError('Nonfinite computed value')
        lo,hi=LIMITS[op]
        if not lo<=before<=hi or not lo<=after<=hi: raise ValueError('Property outside allowed range: '+op)
        if op.startswith('camera.'):
            if type(before) is int and int(after)!=after: raise ValueError('Integer camera field requires an integral result')
            after=type(before)(after)
        else: after=float(after)
        edit={'op':op,'target':target,'before':before,'after':after}
        if before==after or (not op.startswith('camera.') and isclose(before,after,rel_tol=1e-6,abs_tol=1e-6)):
            unchanged.append(edit)
        else: ops.append(edit)
    if not ops: return {'route':'no_change','unchanged':unchanged,'new_native_runs':0,'paid_api_calls':0,'delivery_approved':False}
    directive={'version':V10,'objective':'Apply reviewed V11 procedure batch','expected_plan':digest(plan),'quality':'preserve',
               'asset_regeneration':False,'operations':ops,'max_panels':request['max_panels'],'max_frames':request['max_frames']}
    compiled=compile_directive(plan,directive)
    if compiled['route']!='native_candidate': raise ValueError('Procedure expansion not supported')
    return {'route':'native_candidate','directive':directive,'unchanged':unchanged,'affected_shots':compiled['affected_shots'],
            'operations':len(ops),'review_panels':compiled['review_panels'],'timeline_frames':compiled['timeline_frames'],
            'paid_api_calls':0,'delivery_approved':False}
