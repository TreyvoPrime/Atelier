"""Local evidence operations and paired-image visualization. No uploads or services."""
import argparse
import base64
import io
import json
from pathlib import Path
from PIL import Image
from studio import synapse as s, synapse_evidence as e
from studio.ascension import read, write_new
from studio.core_state import canonical


def comparison_workspace(before,after,path):
    comparison=e.compare_observations(before,after)
    rows=[]
    for folder in (before,after):
        o,img=e.load_observation(folder)
        with Image.open(img) as im:
            im=im.convert('RGB'); im.thumbnail((1000,1000)); buffer=io.BytesIO(); im.save(buffer,format='PNG')
        rows.append({'observation':o,'image':'data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode('ascii')})
    data=canonical({'rows':rows,'comparison':comparison}).replace('<','\\u003c')
    html='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Synapse paired evidence</title><style>body{font:15px system-ui;background:#141b25;color:#e2e8f0;margin:24px;max-width:1400px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.view{position:relative}img{display:block;width:100%}svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}pre{white-space:pre-wrap;overflow-wrap:anywhere}small{color:#aabdd1}@media(max-width:700px){.grid{display:block}}</style><h1>Synapse / matched visual evidence</h1><small>Downsampled previews of actual supplied images. Rectangles are projected bounds, not segmentation masks or verified visibility.</small><p><label><input id="toggle" type="checkbox" checked> Show projected bounds</label></p><div class="grid" id="views"></div><h2>Measured differences and provenance</h2><pre id="report"></pre><script>const d=__DATA__;const views=document.getElementById('views');document.getElementById('report').textContent=JSON.stringify(d.comparison,null,2);const ns='http://www.w3.org/2000/svg';for(const [i,r] of d.rows.entries()){const col=document.createElement('div'),title=document.createElement('h2');title.textContent=i?'Candidate':'Baseline';col.appendChild(title);const panel=document.createElement('div');panel.className='view';const im=document.createElement('img');im.src=r.image;panel.appendChild(im);const overlay=document.createElementNS(ns,'svg');overlay.setAttribute('viewBox','0 0 1 1');overlay.setAttribute('preserveAspectRatio','none');for(const [id,b] of Object.entries(r.observation.entities||{})){if(!b.projected_bounds||b.hide_render)continue;const [x0,y0,x1,y1]=b.projected_bounds;if(![x0,y0,x1,y1].every(Number.isFinite))continue;const rect=document.createElementNS(ns,'rect');for(const [k,v] of Object.entries({x:x0,y:1-y1,width:x1-x0,height:y1-y0,fill:'none',stroke:'#62d5d1','stroke-width':'.004'}))rect.setAttribute(k,v);const label=document.createElementNS(ns,'title');label.textContent=id;rect.appendChild(label);overlay.appendChild(rect)}panel.appendChild(overlay);col.appendChild(panel);const meta=document.createElement('pre');meta.textContent=JSON.stringify({frame:r.observation.frame,camera:r.observation.camera,entities:r.observation.entities},null,2);col.appendChild(meta);views.appendChild(col)}document.getElementById('toggle').onchange=e=>document.querySelectorAll('svg').forEach(x=>x.style.display=e.target.checked?'':'none');</script></html>'''
    with Path(path).open('x',encoding='utf-8') as f: f.write(html.replace('__DATA__',data))
    return comparison


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('bind'); b.add_argument('spec'); b.add_argument('database'); b.add_argument('references'); b.add_argument('--tick',type=int); b.add_argument('--out',required=True)
    b=sub.add_parser('compare'); b.add_argument('before'); b.add_argument('after'); b.add_argument('--out',required=True); b.add_argument('--html')
    b=sub.add_parser('record'); b.add_argument('root'); b.add_argument('spec'); b.add_argument('alternative'); b.add_argument('before'); b.add_argument('after'); b.add_argument('--operator',required=True); b.add_argument('--note',required=True); b.add_argument('--group',required=True); b.add_argument('--choice',choices=('baseline','candidate'),required=True); b.add_argument('--split',choices=('train','holdout'),required=True)
    b=sub.add_parser('learn'); b.add_argument('root'); b.add_argument('--out',required=True)
    b=sub.add_parser('prioritize'); b.add_argument('proposals'); b.add_argument('--seconds',type=float,required=True); b.add_argument('--bytes',type=int,required=True); b.add_argument('--count',type=int,required=True); b.add_argument('--out',required=True)
    a=p.parse_args()
    if a.command=='bind': result=e.bind_world(read(a.spec),a.database,read(a.references),tick=a.tick)
    elif a.command=='compare': result=comparison_workspace(a.before,a.after,a.html) if a.html else e.compare_observations(a.before,a.after)
    elif a.command=='record': result=e.record_review(a.root,read(a.spec),read(a.alternative),a.before,a.after,operator=a.operator,note=a.note,group=a.group,choice=a.choice,split=a.split)
    elif a.command=='learn': result=e.learn(a.root)
    else: result=s.prioritize(read(a.proposals),seconds=a.seconds,bytes_limit=a.bytes,count=a.count)
    if hasattr(a,'out'): write_new(a.out,result)
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
