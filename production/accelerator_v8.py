"""Local revision operator. Outputs are private draft artifacts, never delivery approval."""
import argparse
import json
from pathlib import Path
from studio.accelerator_v8 import capsule, apply_patch, revision_gate, image_delta, digest


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def publish(path,value):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8') as f: json.dump(value,f,indent=2,allow_nan=False)


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('pin'); a.add_argument('source')
    a=s.add_parser('capsule'); a.add_argument('registry'); a.add_argument('request'); a.add_argument('--out',required=True)
    a=s.add_parser('patch'); a.add_argument('source'); a.add_argument('request'); a.add_argument('--out',required=True)
    a=s.add_parser('gate'); a.add_argument('history'); a.add_argument('--max-attempts',type=int,default=3); a.add_argument('--usage-ceiling',type=float); a.add_argument('--observed-usage',type=float)
    a=s.add_parser('image-delta'); a.add_argument('before'); a.add_argument('after'); a.add_argument('--out',required=True)
    x=p.parse_args()
    if x.cmd=='pin': result={'source_sha256':digest(read(x.source))}
    elif x.cmd=='capsule':
        result=capsule(read(x.registry),**read(x.request)); publish(x.out,result['packet'])
        result={k:v for k,v in result.items() if k not in ('packet','required_hashes')}
    elif x.cmd=='patch':
        result=apply_patch(read(x.source),**read(x.request)); publish(x.out,result['draft'])
        result={k:v for k,v in result.items() if k!='draft'}
    elif x.cmd=='gate': result=revision_gate(read(x.history),max_attempts=x.max_attempts,usage_ceiling=x.usage_ceiling,observed_usage=x.observed_usage)
    else: result=image_delta(x.before,x.after); publish(x.out,result)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
