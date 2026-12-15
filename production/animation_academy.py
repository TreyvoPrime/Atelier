"""Local animation preference experiments. No paid APIs or synthetic labels.
The generated candidates are motion plans, not approved or rendered animation.
"""
import argparse
import hashlib
import json
from math import exp, isfinite
from pathlib import Path
from studio.motion_plan import plan, measure

FEATURES=("stride_m","clearance_m","ramp","bob_m","flight_fraction","speed_m_s")
SCALE=(.5,.06,.15,.02,.2,1.0)
HUMAN={"L":(-.10,0,.10),"R":(.10,0,.10)}
QUAD={"FL":(-.14,-.45,.12),"FR":(.14,-.45,.12),"HL":(-.14,.45,.12),"HR":(.14,.45,.12)}
GROUPS=(
    ("straight","train","walk",[(0,0),(0,-2)],HUMAN),
    ("turn","train","walk",[(0,0),(0,-1),(1,-2)],HUMAN),
    ("run","train","run",[(0,0),(0,-3)],HUMAN),
    ("wolf","train","wolf_walk",[(0,0),(0,-2)],QUAD),
    ("unseen-turn","holdout","walk",[(0,0),(.4,-1),(-.4,-2)],HUMAN),
    ("unseen-trot","holdout","wolf_trot",[(0,0),(.5,-2)],QUAD),
)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path,data):
    path=Path(path)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,indent=2,sort_keys=True),encoding="utf-8")
    tmp.replace(path)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def generate(root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    if (root/"catalog.json").exists():
        raise ValueError("Use a new experiment directory; existing data is protected")
    params=[
        (.60,.065,.15,.018),(.48,.050,.18,.012),
        (.72,.080,.12,.023),(.60,.065,.25,.018),
        (.60,.045,.15,.010),(.60,.085,.15,.028),
    ]
    catalog={}
    for group,split,gait,path,offsets in GROUPS:
        candidates={}
        for i,(stride,clearance,ramp,bob) in enumerate(params):
            name=f"take-{i+1:02}"
            result=plan(path,offsets,gait=gait,stop=193,stride_m=stride,
                        clearance_m=clearance,ramp=ramp,bob_m=bob)
            m=measure(result)
            if m["stance_drift_m"]>1e-8:
                raise ValueError("Candidate violates planner contact constraint")
            file=f"{group}-{name}.json"
            write(root/file,result)
            candidates[name]={"file":file,"params":{"stride_m":stride,
                "clearance_m":clearance,"ramp":ramp,"bob_m":bob},
                "features":[stride,clearance,ramp,bob,m["flight_fraction"],m["length_m"]/8]}
        catalog[group]={"split":split,"gait":gait,"candidates":candidates}
    write(root/"catalog.json",catalog)
    write(root/"labels.json",[])
    return catalog


def choose(root,group,winner,loser):
    root=Path(root)
    catalog=read(root/"catalog.json")
    labels=read(root/"labels.json")
    g=catalog[group]
    if winner==loser or not {winner,loser}<=set(g["candidates"]):
        raise ValueError("Choose two distinct candidates in the same group")
    if g["split"]=="holdout":
        if not (root/"predictions.json").exists():
            raise ValueError("Freeze predictions before recording held-out feedback")
        prediction=read(root/"predictions.json")
        if prediction["catalog_hash"]!=fingerprint(catalog):
            raise ValueError("Held-out catalog has changed")
    if any(r["group"]==group and {r["winner"],r["loser"]}=={winner,loser} for r in labels):
        raise ValueError("Comparison already labeled")
    labels.append({"group":group,"winner":winner,"loser":loser})
    write(root/"labels.json",labels)


def difference(group,winner,loser):
    a=group["candidates"][winner]["features"]
    b=group["candidates"][loser]["features"]
    if len(a)!=len(FEATURES) or len(b)!=len(FEATURES) or not all(isfinite(v) for v in a+b):
        raise ValueError("Invalid feature vector")
    return [(x-y)/s for x,y,s in zip(a,b,SCALE)]


def fit_model(catalog,labels):
    examples=[]
    groups=set()
    seen=set()
    for r in labels:
        group=catalog[r["group"]]
        if group["split"]!="train":
            continue
        key=(r["group"],*sorted((r["winner"],r["loser"])))
        if r["winner"]==r["loser"] or key in seen:
            raise ValueError("Invalid or duplicated training label")
        seen.add(key)
        examples.append(difference(group,r["winner"],r["loser"]))
        groups.add(r["group"])
    if len(examples)<5 or len(groups)<2:
        raise ValueError("Need at least five unique comparisons across two training groups")
    w=[0.0]*len(FEATURES)
    for _ in range(500):
        grad=[0.0]*len(w)
        for x in examples:
            margin=sum(a*b for a,b in zip(w,x))
            error=1/(1+exp(max(-50,min(50,margin))))
            for i,v in enumerate(x):
                grad[i]+=v*error
        w=[v+.12*(g/len(examples)-.03*v) for v,g in zip(w,grad)]
    return {"weights":w,"features":list(FEATURES),"scale":list(SCALE),
            "labels":len(examples),"groups":sorted(groups),
            "catalog_hash":fingerprint(catalog)}


def fit(root):
    root=Path(root)
    model=fit_model(read(root/"catalog.json"),read(root/"labels.json"))
    write(root/"model.json",model)
    return model


def predict(root):
    root=Path(root)
    catalog,model=read(root/"catalog.json"),read(root/"model.json")
    labels=read(root/"labels.json")
    if (root/"predictions.json").exists() or any(catalog[r["group"]]["split"]=="holdout" for r in labels):
        raise ValueError("Held-out prediction already frozen or feedback already recorded")
    if model["catalog_hash"]!=fingerprint(catalog) or model["features"]!=list(FEATURES):
        raise ValueError("Model/catalog mismatch")
    scores={}
    for name,group in catalog.items():
        if group["split"]=="holdout":
            scores[name]={k:sum(w*x/s for w,x,s in zip(model["weights"],v["features"],SCALE))
                          for k,v in group["candidates"].items()}
    snapshot={"scores":scores,"catalog_hash":fingerprint(catalog),
              "model_hash":fingerprint(model)}
    write(root/"predictions.json",snapshot)
    return snapshot


def grade(root):
    root=Path(root)
    catalog,labels=read(root/"catalog.json"),read(root/"labels.json")
    snapshot=read(root/"predictions.json")
    if snapshot["catalog_hash"]!=fingerprint(catalog):
        raise ValueError("Catalog changed after prediction")
    correct=total=ties=0
    for r in labels:
        if catalog[r["group"]]["split"]!="holdout":
            continue
        scores=snapshot["scores"][r["group"]]
        d=scores[r["winner"]]-scores[r["loser"]]
        total+=1
        correct+=d>1e-10
        ties+=abs(d)<=1e-10
    return {"correct":correct,"comparisons":total,"ties":ties,
            "accuracy":correct/total if total else None,
            "scope":"held-out pairwise preferences; not visual quality certification"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("generate","choose","fit","predict","grade"))
    parser.add_argument("--out",required=True)
    parser.add_argument("--group")
    parser.add_argument("--winner")
    parser.add_argument("--loser")
    a=parser.parse_args()
    if a.command=="choose":
        if not all((a.group,a.winner,a.loser)):
            parser.error("choose needs --group --winner --loser")
        choose(a.out,a.group,a.winner,a.loser)
        print("Preference recorded")
    else:
        result={"generate":generate,"fit":fit,"predict":predict,"grade":grade}[a.command](a.out)
        print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
