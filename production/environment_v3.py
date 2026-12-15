"""Generate and audit an explicit Genesis V3 city plan locally."""
import argparse
import json
from pathlib import Path
from forge.environment_v3 import city_plan,inspect_city

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec'); p.add_argument('--out',required=True)
    a=p.parse_args()
    spec=json.loads(Path(a.spec).read_text(encoding='utf-8'))
    plan=city_plan(spec)
    report=inspect_city(plan)
    if not report['passed']: raise RuntimeError(str(report))
    out=Path(a.out); out.mkdir(parents=True,exist_ok=False)
    for name,value in [('city.json',plan),('audit.json',report)]:
        (out/name).write_text(json.dumps(value,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
