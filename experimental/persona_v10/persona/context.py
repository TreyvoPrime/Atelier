"""Art direction preview under three scene-inspired diagnostic palettes, not actual scenes."""
from PIL import Image,ImageDraw
from .preview import render
PRESETS={'lakstin':{'background':[48,59,64],'tint':[.88,.95,1.0],'direction':[-.4,-.75,.55]},'radawn':{'background':[61,61,68],'tint':[.98,.96,1.02],'direction':[.4,-.7,.6]},'court':{'background':[77,55,53],'tint':[1.07,.94,.83],'direction':[-.5,-.8,.4]}}
def context_sheet(parts,path):
    img=Image.new('RGB',(900,328),'#171d28');draw=ImageDraw.Draw(img)
    for i,(name,light) in enumerate(PRESETS.items()):
        img.paste(render(parts,25,300,False,False,light),(i*300,0));draw.text((i*300+12,307),name.upper()+' | LIGHT STUDY',fill='white')
    img.save(path)
