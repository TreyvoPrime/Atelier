from pathlib import Path
import struct,json
p=Path("Studio/blemish.glb")
raw=p.read_bytes()
n=struct.unpack_from("<I",raw,12)[0]
g=json.loads(raw[20:20+n])
out=dict(name="Performance",samplers=[],channels=[])
seen=set()
for anim in g['animations']:
 offset=len(out["samplers"])
 out["samplers"]+=anim["samplers"]
 for ch in anim["channels"]:
  key=tuple(ch["target"][k] for k in ("node","path"))
  assert key not in seen
  seen.add(key)
  ch["sampler"]+=offset
  out["channels"].append(ch)
g['animations']=[out]
data=json.dumps(g,separators=(',',':')).encode()
data+=b' '*(-len(data)%4)
p.write_bytes(raw[:8]+struct.pack('<II',len(raw)+len(data)-n,len(data))+raw[16:20]+data+raw[20+n:])
print(len(seen),'animation channels')
