"""Masonry-aware window rhythm for opt-in native Forge buildings."""
from math import floor, isfinite


def centers(length, width, spacing, openings=(), *, jamb=.35, pier=.30):
    """Evenly space windows within uninterrupted wall spans.

    All intervals in wall-local metres. Door exclusions include masonry piers.
    A short span receives no window rather than a clipped opening.
    """
    if not all(isfinite(v) for v in (length,width,spacing,jamb,pier)) or min(length,width,spacing)<=0 or min(jamb,pier)<0:
        raise ValueError("Invalid facade dimensions")
    spans=[(jamb,length-jamb)]
    for op in sorted(openings,key=lambda o:o["u0"]):
        left,right=op["u0"]-pier,op["u1"]+pier
        new=[]
        for a,b in spans:
            if right<=a or left>=b: new.append((a,b)); continue
            if a<left: new.append((a,left))
            if right<b: new.append((right,b))
        spans=new
    result=[]
    pitch=max(spacing,width+pier)
    for a,b in spans:
        usable=b-a-width
        if usable<-1e-8: continue
        n=max(1,1+floor(max(0.,usable)/pitch))
        # Equal rhythm centred within each available wall span.
        for i in range(n):
            result.append((a+b)/2+(i-(n-1)/2)*pitch)
    return result
