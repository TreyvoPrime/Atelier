"""Fursona review CLI. Run in a fresh output directory; no implicit approval."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from studio.fursona import VERSION, Creature, preset, field_mesh, audit, weights


def build(spec,out,resolution=64,native=False):
    verts,faces,bones=field_mesh(spec,resolution)
    report=audit(verts,faces,bones)
    if not report["finite"] or not report["quads"] or any(
        report[k] for k in ("nonmanifold_edges","unused_vertices","degenerate_faces")):
        raise ValueError("mesh failed structural review: "+str(report))
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    with (out/"creature.obj").open("w",encoding="utf8") as f:
        f.write("# Fursona experimental review mesh, metres\n")
        for v in verts:
            f.write("v %.9f %.9f %.9f\n"%v)
        for face in faces:
            f.write("f "+" ".join(str(i+1) for i in face)+"\n")
    skin=list(weights(verts,bones))
    (out/"rig.json").write_text(json.dumps(dict(bones=bones,weights=skin),indent=2),encoding="utf8")
    if native:
        from studio.fursona_blender import save_review
        save_review(spec,verts,faces,bones,skin,out/"creature.blend")
    manifest=dict(version=VERSION,recipe=asdict(spec),resolution=resolution,
                  recipe_digest=spec.digest(resolution),audit=report,
                  source="Atelier generated review geometry",rights="pending creator review",
                  approval="unapproved",native_requested=native,
                  native_saved=native)
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preset",choices=["black_wolf","phoenix"])
    g.add_argument("--spec",type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--resolution",type=int,default=64)
    p.add_argument("--native",action="store_true")
    a=p.parse_args()
    spec=preset(a.preset) if a.preset else Creature(**json.loads(a.spec.read_text(encoding="utf8")))
    print(json.dumps(build(spec,a.out,a.resolution,a.native),indent=2))


if __name__=="__main__":
    main()
