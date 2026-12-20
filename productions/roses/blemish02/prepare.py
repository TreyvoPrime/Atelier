from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path.cwd().parents[2]))
from studio.uss_virtosi_bridge import compute_genome_fingerprint,validate_uss_asset_contract
from studio.render_bridge_manifest import build_render_bridge_packet,verify_render_bridge_packet
from experimental.persona_v10.persona import motion,wardrobe5
recipe=dict(asset_id='erd.blemish.orchid02',schema_version='1',pillar='character',source_owner='Even Roses Die',license_status='procedural_local',render_target='Blender 4.5 / Godot 4.8',fps=30,frames=480)
recipe['geometry']=hashlib.sha256(Path('build.py').read_bytes()).hexdigest()
recipe['genome_fingerprint']=compute_genome_fingerprint(recipe)
assert validate_uss_asset_contract(recipe).valid
data=build_render_bridge_packet('Blemish-Orchid-02',fps=30,resolution=(1280,720),subsystems_used=(),metadata=recipe)
assert verify_render_bridge_packet(data)
Path('bridge.json').write_text(json.dumps(data,indent=2))
Path('motion.json').write_text(json.dumps(dict(face=[motion.facial(j/30%2) for j in range(481)],fabric=wardrobe5.FABRIC)))
