"""Run a registered local planning task or compare matched AI token ledgers."""
import argparse
import json
from pathlib import Path
from studio.accelerator_intelligence import route,route_batch,token_comparison


def read(path):
    if path.stat().st_size>2_000_000: raise ValueError('Input exceeds budget')
    return json.loads(path.read_text(encoding='utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('route'); a.add_argument('request',type=Path)
    a=s.add_parser('batch'); a.add_argument('request',type=Path)
    a=s.add_parser('tokens'); a.add_argument('before',type=Path); a.add_argument('after',type=Path)
    a=p.parse_args(); result=({'route':route,'batch':route_batch}[a.command](read(a.request)) if a.command!='tokens' else token_comparison(read(a.before),read(a.after)))
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__': main()
