"""Same character, view, color, lighting and camera; only CPU shader differs."""
from pathlib import Path
from PIL import Image,ImageDraw
from persona import identity,harmony,anime_preview,cinema_preview
import json

def main():
    p,d,*_=identity.generate(*identity.load(json.loads(Path('designs_v7/rosery.json').read_text())));size=360;f=(.39*d.stature,1.62*d.stature);im=Image.new('RGB',(size*2,size+28),'#262a35');draw=ImageDraw.Draw(im)
    for i,(r,n) in enumerate([(anime_preview.render,'V8 | Harmony'),(cinema_preview.render,'V9 | Role-dependent highlights')]):
        im.paste(r(p,20,size,frame=f,lighting=harmony.PROFILE['preview']),(i*size,0));draw.text((i*size+10,size+8),n,fill='white')
    im.save('shading_comparison.jpg',quality=94)
if __name__=='__main__':main()
