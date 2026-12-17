"""RC2 native asset preparation. Review only; no proxy or fallback meshes."""
from pathlib import Path
import argparse, copy, hashlib, json, subprocess, sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PERSONA = ROOT / 'experimental' / 'persona_v10'
RADAWN_HASH = '23c1fcca1f5c2a4799ac49c07fa0764f1154a183836dd63f2500faefe63baaaf'
REQUIRED_EXISTING = (
    'kordian', 'flamora', 'blemish', 'mystery',
    'convoy_wagon', 'aid_crate', 'grain_sack', 'supply_barrel',
    'bribe_pouch', 'coins', 'transport_order', 'lodging_price_board',
    'courtyard_lantern', 'imperial_rose_insignia', 'blackthorn_emblem',
)
# Design inputs only; Wardrobe 5 supplies native geometry, UVs, cloth and rig.
DESIGNS = {
    'transporter_01': dict(name='Transporter 1', age=25,
        design=dict(hair='#523825', hair_highlight='#a47a52', iris='#796746',
                    hair_sweep=.60, hairstyle='short_sweep', face_length=1.04,
                    face_width=1.01, jaw=1.04, eye_openness=.84, eye_tilt=.07,
                    cloth='#72513b', waist_width=1.00, cape=False),
        costume=dict(style='traveler', primary='#72513b', secondary='#dac7a7',
                     lining='#493a30', trim='#9f845a', material='linen',
                     neckline='v', sleeve='rolled', motif='plain',
                     hem=.70, flare=.28, folds=.010, cape=False)),
    'transporter_02': dict(name='Transporter 2', age=24,
        design=dict(hair='#26252b', hair_highlight='#67616b', iris='#63715b',
                    hair_sweep=-.65, hairstyle='medium_part', face_length=1.02,
                    face_width=.96, jaw=.91, eye_openness=.92, eye_tilt=.035,
                    cloth='#606044', waist_width=.96, cape=True),
        costume=dict(style='traveler', primary='#606044', secondary='#747056',
                     lining='#343236', trim='#8e7754', material='wool',
                     neckline='high', sleeve='rolled', motif='plain',
                     hem=.60, flare=.29, folds=.012, cape=True)),
    'aristocrat': dict(name='Imperial aristocrat', age=None,
        design=dict(hair='#41382e', hair_highlight='#827566', iris='#7a6b51',
                    hair_sweep=.35, hairstyle='short_crop', face_length=.94,
                    face_width=1.09, jaw=1.19, eye_openness=.74, eye_tilt=.025,
                    cheek=1.08, stature=1.04, hip_width=1.18, waist_width=1.18,
                    shoulder_width=1.12, cloth='#563b52', cape=False),
        costume=dict(style='imperial', primary='#563b52', secondary='#dfcead',
                     lining='#532d35', trim='#c39b59', material='silk',
                     neckline='high', sleeve='tailored', motif='royal',
                     hem=.50, flare=.40, folds=.014, cape=False))
}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def revision(root):
    return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],
                                   text=True).strip()

def native_character(key, entry, out):
    from persona import wardrobe5, wardrobe4, v4, identity
    spec=copy.deepcopy(json.loads((PERSONA/'designs_v7/kordian.json').read_text()))
    spec['design'].update(id='erd-part05-'+key, setting='radawn', **entry['design'])
    spec['identity'].update(name=entry['name'], reference='creator-directed original',
                            reference_status='provisional', wardrobe='base',
                            jaw_taper=-.025 if key=='aristocrat' else .025,
                            hair_extension=0.)
    identity.load(spec)  # validate with native schema before any generation
    costume=wardrobe4.Costume(**entry['costume']).validate()
    out.mkdir(parents=True, exist_ok=False)
    spec_path=out/'design.json'
    spec_path.write_text(json.dumps(spec,indent=2),encoding='utf-8')
    (out/'costume.json').write_text(json.dumps(entry['costume'],indent=2),encoding='utf-8')
    original=v4.body_rows
    if key=='aristocrat':
        # Extend the native shared body profile so the torso and fitted garments
        # sample the same heavier silhouette. Do not globally scale a finished rig.
        def fuller(d):
            rows=[]
            for z,w,r,y in original(d):
                belly=float(np.exp(-((z-1.065)/.17)**2))
                rows.append((z,w*(1+.30*belly),r*(1+.60*belly),y-.018*belly))
            return rows
        v4.body_rows=fuller
    try:
        report=wardrobe5.build(spec_path,costume,out)
    finally:
        v4.body_rows=original
    model=out/'character.glb'
    if not model.is_file() or model.read_bytes()[:4]!=b'glTF':
        raise RuntimeError('native generator did not produce a GLB')
    return {'status':'native_review_candidate', 'file':str(model),
            'sha256':sha(model), 'report':report,
            'age':entry['age'], 'production_approved':False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--radawn',type=Path,required=True)
    parser.add_argument('--fursona-root',type=Path,required=True)
    parser.add_argument('--registry',type=Path,required=True,
                        help='JSON mapping existing asset IDs to local paths and SHA256')
    args=parser.parse_args()
    if sha(args.radawn)!=RADAWN_HASH:
        raise SystemExit('Wrong Radawn master; no fallback permitted')
    fursona=args.fursona_root.resolve()
    if not (fursona/'studio/fursona_v8.py').is_file():
        raise SystemExit('Native Fursona V8 source not found; no fallback permitted')
    sys.path.insert(0,str(PERSONA))
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    registry=json.loads(args.registry.read_text())
    records={'radawn':{'status':'canonical_source_verified',
                       'path':str(args.radawn.resolve()),'sha256':RADAWN_HASH}}
    for key in REQUIRED_EXISTING:
        item=registry.get(key)
        if not isinstance(item,dict) or not {'path','sha256'}<=item.keys():
            records[key]={'status':'blocked_missing_registry_entry'}
            continue
        p=Path(item['path'])
        if not p.is_file() or sha(p)!=item['sha256']:
            records[key]={'status':'blocked_source_missing_or_hash_mismatch'}
        else:
            records[key]={'status':'existing_source_verified','path':str(p.resolve()),
                          'sha256':item['sha256']}
    for key, entry in DESIGNS.items():
        try:
            records[key]=native_character(key,entry,out/key)
        except Exception as exc:
            records[key]={'status':'native_build_failed','error':repr(exc)}
    phoenix=out/'flying_phoenix'
    code=('from pathlib import Path; import sys; '
          'from studio import fursona_v8 as v; '
          'g=v.Genome("flying_phoenix","phoenix",element="fire",owner_id="flamora"); '
          'v.bundle(g,v.build(g),Path(sys.argv[1]))')
    result=subprocess.run([sys.executable,'-c',code,str(phoenix)],cwd=fursona,
                          capture_output=True,text=True)
    (out/'fursona.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
    records['flying_phoenix']={'status':'native_review_candidate' if
        result.returncode==0 and (phoenix/'asset.json').is_file() else 'native_build_failed',
        'path':str(phoenix),'production_approved':False}
    manifest={'revision':'RC2','persona_source':revision(ROOT),
              'fursona_source':revision(fursona),'assets':records,
              'production_approved':False,
              'remaining_gates':['native Blender import','front/profile/back artistic review',
                   'face and hand deformation','garment/body fit','phoenix wing motion',
                   'imperial rose and Blackthorn emblem verification',
                   'night lighting and Intensity Forge integration','Render Bridge qualification']}
    (out/'asset-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({k:v['status'] for k,v in records.items()},indent=2))
    return 1 if any(v['status'].startswith(('blocked','native_build_failed')) for v in records.values()) else 0

if __name__=='__main__':
    raise SystemExit(main())
