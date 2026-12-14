"""Extract explicit scene headings, action paragraphs and dialogue without invention."""
import argparse
import json
from pathlib import Path
import re


def parse_screenplay(text):
    """Accept the studio's Markdown screenplay convention.
    No automatic shot timings, character IDs, inferred actions or visual choices.
    Every source paragraph remains in the returned ordered beats.
    """
    scenes=[]; scene=None; speaker=None; metadata=[]
    paragraphs=re.split(r'\n[ \t]*\n+',text.replace('\r\n','\n'))
    for block in paragraphs:
        # Headings may occur on adjacent lines, so split standalone heading lines.
        pieces=re.split(r'(?m)(?=^#{1,6}\s)',block)
        for piece in pieces:
            piece=piece.strip()
            if not piece:continue
            if piece.startswith('#'):
                heading=piece.splitlines()[0].lstrip('#').strip()
                rest=piece[len(piece.splitlines()[0]):].strip()
                if re.match(r'^Scene\s+\d+\b',heading,re.I):
                    if speaker:raise ValueError('Dialogue speaker without a line: '+speaker)
                    scene={'id':f'scene-{len(scenes)+1:02d}','heading':heading,'beats':[]}
                    scenes.append(scene)
                else:
                    if scene is None:
                        metadata.append(heading)
                    else:
                        if speaker:raise ValueError('Dialogue speaker without a line: '+speaker)
                        scene['beats'].append({'kind':'heading','text':heading})
                if not rest:continue
                piece=rest
            piece=piece.strip()
            if piece.startswith('**') and piece.endswith('**'):
                piece=piece[2:-2].strip()
            if scene is None:
                metadata.append(piece);continue
            if re.fullmatch(r'[A-Z][A-Z0-9 .#\-]{0,48}:',piece):
                if speaker:raise ValueError('Dialogue speaker without a line: '+speaker)
                if piece in ('TITLE REVEAL:',):
                    scene['beats'].append({'kind':'action','text':piece});continue
                speaker=piece[:-1]
                continue
            if speaker:
                scene['beats'].append({'kind':'dialogue','speaker':speaker,'text':piece})
                speaker=None
            elif re.match(r'^(INT\.|EXT\.|INT\./EXT\.)\s',piece):
                scene['beats'].append({'kind':'slugline','text':piece})
            else:
                scene['beats'].append({'kind':'action','text':piece})
    if speaker:raise ValueError('Dialogue speaker without a line: '+speaker)
    if not scenes or any(not s['beats'] for s in scenes):
        raise ValueError('Expected named Scene headings and nonempty beats')
    for s in scenes:
        for i,b in enumerate(s['beats'],1):b['id']=f"{s['id']}-beat-{i:03d}"
    return {'schema':'atelier.screenplay/1','metadata':metadata,'scenes':scenes,'timing_status':'unassigned'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source');p.add_argument('--out',required=True)
    a=p.parse_args()
    data=parse_screenplay(Path(a.source).read_text(encoding='utf-8-sig'))
    with Path(a.out).open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
