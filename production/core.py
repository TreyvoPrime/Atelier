"""Core 3.0 operator entry point: inspect canon and compile pinned job graphs."""
import argparse
import json
from pathlib import Path
from studio.core_state import WorldLedger
from studio.core_runtime import compile_jobs, Runtime


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    c=sub.add_parser("world")
    c.add_argument("database")
    c.add_argument("--tick",type=int)
    c=sub.add_parser("commit")
    c.add_argument("database"); c.add_argument("events")
    c.add_argument("--expected",type=int,required=True); c.add_argument("--tick",type=int,required=True)
    c.add_argument("--operator",required=True); c.add_argument("--evidence",required=True)
    c=sub.add_parser("compile")
    c.add_argument("spec"); c.add_argument("database"); c.add_argument("--code-revision",required=True)
    c.add_argument("--out",required=True)
    c=sub.add_parser("status")
    c.add_argument("plan"); c.add_argument("cache")
    args=p.parse_args()
    if args.command=="status":
        result=Runtime(args.cache,{}).inspect(read(args.plan))[0]
    else:
        world=WorldLedger(args.database)
        try:
            if args.command=="world":
                result=world.read(args.tick)
            elif args.command=="commit":
                result=world.commit(args.expected,args.tick,read(args.events),operator=args.operator,evidence=args.evidence)
            else:
                from studio.ascension import compile_production
                result=compile_jobs(compile_production(read(args.spec)),code_revision=args.code_revision,
                                    world_revision=world.read()["hash"])
                with Path(args.out).open("x",encoding="utf-8") as out:
                    json.dump(result,out,indent=2,sort_keys=True)
                result={"output":args.out,"jobs":len(result["jobs"]),"blockers":result["blockers"]}
        finally:
            world.close()
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
