"""Closed exterior roof masses for rectangular native Forge buildings.
Material slots: 0 roofing, 1 underside/trim, 2 gable end. No attic claim.
"""
from math import isfinite


def profiled_roof(kind,width,depth,height):
    if kind not in ('mansard','gambrel') or not all(isfinite(v) and v>0 for v in (width,depth,height)):
        raise ValueError('Invalid rectangular roof profile')
    hx,hy=width/2,depth/2
    if kind=='mansard':
        # Steep lower skirt, shallow upper skirt, small closed crown.
        vertices=[(x*scale,y*scale,z*height) for scale,z in ((1.,0.),(.68,.72),(.20,1.))
                  for x,y in ((-hx,-hy),(hx,-hy),(hx,hy),(-hx,hy))]
        faces=[([3,2,1,0],1)]
        for ring in (0,4):
            for i in range(4):
                j=(i+1)%4
                faces.append(([ring+i,ring+j,ring+4+j,ring+4+i],0))
        faces.append(([8,9,10,11],0))
    else:
        # Two slopes on each side, ridge along the longer plan dimension.
        short,long=min(hx,hy),max(hx,hy)
        section=[(-short,0.),(short,0.),(.62*short,.66*height),(0.,height),(-.62*short,.66*height)]
        vertices=[(x,y,z) for y in (-long,long) for x,z in section]
        if hx>hy:
            vertices=[(-y,x,z) for x,y,z in vertices]
        n=len(section)
        faces=[(list(range(n)),2),(list(range(2*n-1,n-1,-1)),2)]
        for i in range(n):
            j=(i+1)%n
            faces.append(([i,n+i,n+j,j],1 if i==0 else 0))
    return vertices,faces
