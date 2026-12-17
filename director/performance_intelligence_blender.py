"""Blender review adapter for calibrated existing rigs. No mesh fabrication."""
import argparse
import json
import sys
from pathlib import Path
from director.performance_intelligence import compile_graph, legacy_projection, inspect
from director.actors_guilde_blender import bake, preflight

def main():
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('stage','graph','bindings','out'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--allow-partial',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    if a.out.suffix!='.blend' or a.out.exists() or a.out.resolve()==a.stage.resolve():
        raise ValueError('fresh output blend required')
    receipt=a.out.with_suffix('.json')
    if receipt.exists(): raise ValueError('receipt exists')
    graph=json.loads(a.graph.read_text(encoding='utf8'))
    bindings=json.loads(a.bindings.read_text(encoding='utf8'))
    plan=compile_graph(graph); legacy=legacy_projection(plan)
    bpy.ops.wm.open_mainfile(filepath=str(a.stage))
    entries,missing=preflight(legacy,bindings,bpy.data.objects)
    if missing and not a.allow_partial: raise ValueError('unbound channels: '+repr(missing))
    report=bake(legacy,bindings,bpy.data.objects,bpy.context.scene)
    report.update({'intelligence_fingerprint':plan['fingerprint'],'sample_inspection':inspect(plan),
                   'source_stage':a.stage.name,'visual_status':'unreviewed'})
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out))
    with receipt.open('x',encoding='utf8') as f: json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__': main()
