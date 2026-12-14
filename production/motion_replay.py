"""Offline replay of planned or evaluated ankle coordinates (not a mesh render)."""
import argparse
import json
from pathlib import Path

HTML = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Atelier Motion Review</title><style>
body{font:16px system-ui;background:#171c25;color:#e6edf3;margin:24px;max-width:980px}
canvas{width:100%;height:auto;background:#232c39;border-radius:12px}
button,select,input{margin:8px;padding:8px}input{width:55%}
small{color:#bbc5d4} </style>
<h1>Atelier motion review</h1><p>Top-down diagnostic replay of root and ankle coordinates. Not character deformation or rendered footage.</p>
<select id="take"></select><button id="play">Play / pause</button>
<input type="range" id="frame" min="0" value="0"><p id="status"></p>
<canvas id="canvas" width="900" height="540"></canvas>
<script>
const data=__DATA__; const sel=document.getElementById('take'), slider=document.getElementById('frame');
const ctx=document.getElementById('canvas').getContext('2d');
const colors=['#ffcc80','#80cbc4','#c2a7ff','#f28b82']; let running=false,last=0;
for(const k of Object.keys(data)){const o=document.createElement('option');o.textContent=k;sel.appendChild(o)}
function draw(){const rows=data[sel.value]||[];if(!rows.length)return;
slider.max=rows.length-1;const i=Number(slider.value),r=rows[i];
const points=rows.flatMap(q=>[q.root,...Object.values(q.feet).map(f=>f.position)]);
const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
const s=Math.min(760/Math.max(.3,maxX-minX),420/Math.max(.3,maxY-minY));
const at=p=>[450+(p[0]-(minX+maxX)/2)*s,270+(p[1]-(minY+maxY)/2)*s];
ctx.clearRect(0,0,900,540);ctx.strokeStyle='#576579';ctx.lineWidth=2;ctx.beginPath();
rows.forEach((q,j)=>{const [x,y]=at(q.root);j?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke();
const [x,y]=at(r.root);ctx.fillStyle='#f0f5ff';ctx.beginPath();ctx.arc(x,y,10,0,2*Math.PI);ctx.fill();
Object.entries(r.feet).forEach(([k,v],j)=>{const [a,b]=at(v.position);ctx.strokeStyle=colors[j%4];
ctx.fillStyle=colors[j%4];ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.stroke();
ctx.beginPath();ctx.arc(a,b,8,0,2*Math.PI);v.contact?ctx.fill():ctx.stroke();ctx.font='15px system-ui';ctx.fillText(k+(v.contact?' planted':' swing'),a+12,b-7)});
document.getElementById('status').textContent='Frame '+r.frame+' / '+rows.at(-1).frame+' • filled = scheduled stance; outlined = swing';}
sel.onchange=()=>{slider.value=0;draw()};slider.oninput=draw;
document.getElementById('play').onclick=()=>{running=!running};
function tick(t){if(running&&t-last>1000/24){last=t;slider.value=(Number(slider.value)+1)%(Number(slider.max)+1);draw()}requestAnimationFrame(tick)}
draw();requestAnimationFrame(tick);
</script></html>"""

def write_replay(source,destination):
    value=json.loads(Path(source).read_text(encoding="utf-8"))
    if "reports" in value:
        data={k:r["samples"] for k,r in value["reports"].items() if "samples" in r}
    elif "frames" in value:
        data={value.get("gait","planned"):value["frames"]}
    else:
        raise ValueError("No motion records")
    if not data:
        raise ValueError("No completed gait samples")
    encoded=json.dumps(data,allow_nan=False).replace("<","\\u003c")
    Path(destination).write_text(HTML.replace("__DATA__",encoded),encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("destination")
    a=p.parse_args()
    write_replay(a.source,a.destination)
