"""Compositional exterior landmark grammar with real open arcades.

The native Forge supplies the occupied masses. The connecting gallery and
portico are exterior components, not certified structures or navigable interiors.
"""
from math import cos, sin, pi, isfinite
from collections import Counter


def column(height,radius,segments=20):
    if not all(isfinite(v) and v>0 for v in (height,radius)) or height<radius*4 or type(segments) is not int or not 8<=segments<=64:
        raise ValueError('Invalid column proportions')
    profile=[(0,1.5),(.05,1.5),(.08,1.2),(.12,1.0),(.83,.85),(.88,1.),(.92,1.35),(1.,1.35)]
    vertices=[(radius*r*cos(2*pi*i/segments),radius*r*sin(2*pi*i/segments),height*z) for z,r in profile for i in range(segments)]
    faces=[list(reversed(range(segments)))]
    for row in range(len(profile)-1):
        for i in range(segments):
            j=(i+1)%segments; a=row*segments
            faces.append([a+i,a+j,a+j+segments,a+i+segments])
    faces.append(list(range(len(vertices)-segments,len(vertices))))
    return vertices,faces


def arch_segments(span,rise,thickness,depth,segments=11):
    """Closed extruded elliptical arch voussoirs; the central opening is empty."""
    if not all(isfinite(v) and v>0 for v in (span,rise,thickness,depth)) or thickness>=min(span/2,rise) or type(segments) is not int or not 5<=segments<=31:
        raise ValueError('Invalid arch proportions')
    out=[]; r=span/2
    for i in range(segments):
        a=i*pi/segments+.004; b=(i+1)*pi/segments-.004
        poly=[(r*cos(a),rise*sin(a)),((r+thickness)*cos(a),(rise+thickness)*sin(a)),
              ((r+thickness)*cos(b),(rise+thickness)*sin(b)),(r*cos(b),rise*sin(b))]
        vertices=[(x,y,z) for y in (-depth/2,depth/2) for x,z in poly]
        faces=[[0,1,2,3],[7,6,5,4]]+[[j,j+4,(j+1)%4+4,(j+1)%4] for j in range(4)]
        out.append((vertices,faces))
    return out


def mesh_audit(vertices,faces):
    edges=Counter(); oriented=Counter(); volume=0.
    for f in faces:
        if len(f)<3 or len(set(f))!=len(f): raise ValueError('Invalid polygon')
        for a,b in zip(f,f[1:]+f[:1]):
            edges[tuple(sorted((a,b)))]+=1; oriented[a,b]+=1
        a=vertices[f[0]]
        for i in range(1,len(f)-1):
            b,c=vertices[f[i]],vertices[f[i+1]]
            volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
    return {'closed':all(n==2 for n in edges.values()),'oriented':all(oriented[b,a]==n for (a,b),n in oriented.items()),'volume':volume}


def compose(lot):
    """Central hall, lower flanking pavilions and two open arch galleries."""
    w,d=lot['width_m'],lot['depth_m']
    if not all(isfinite(v) for v in (w,d)) or not 24<=w<=40 or not 12<=d<=40:
        raise ValueError('Compositional landmark requires 24..40 m width and 12..40 m depth')
    key=lot['id']; hall=.44*w; wing=.20*w; gap=(w-hall-2*wing)/2
    offset=hall/2+gap+wing/2
    masses=[{'id':key+'/hall','center':[0,0],'width':hall,'depth':d*.82,'floors':[4.5,3.8,3.4],'roof':'hip','roof_height':3.1}]
    for side in (-1,1):
        masses.append({'id':key+('/west' if side<0 else '/east'),'center':[side*offset,.06*d],
                       'width':wing,'depth':d*.70,'floors':[3.7,3.2],'roof':'mansard','roof_height':2.1})
    galleries=[]; spring=2.35; radius=.16; thickness=.16; depth=.36
    for side in (-1,1):
        mid=side*(hall/2+gap/2); span=gap-.72
        galleries.append({'id':key+('/gallery-w' if side<0 else '/gallery-e'),
                          'center':[mid,-.29*d],'span':span,'rise':.47*span,'spring':spring,
                          'column_radius':radius,'thickness':thickness,'depth':depth,
                          'interface':'open exterior passage; no claim of connected interior'})
    return {'id':key,'masses':masses,'galleries':galleries,'plinth':[w,d,.24],
            'scope':'separate enclosed masses and open arcades on shared platform; no roof boolean union'}


def supported_arch(span,rise,thickness,depth,segments=24):
    """Continuous closed elliptical arch ring with flat bearing surfaces.

    Coordinate system: X across the opening, Y depth, Z above spring line.
    The inner opening is polygonal; no certification of structural capacity.
    """
    # Reuse the existing profile validation, but do not use separated stones.
    arch_segments(span,rise,thickness,depth,segments)
    r=span/2
    vertices=[]
    for i in range(segments+1):
        a=pi*i/segments
        c,s=cos(a),sin(a) if 0<i<segments else 0.
        vertices.extend([(r*c,-depth/2,rise*s),((r+thickness)*c,-depth/2,(rise+thickness)*s),
                         (r*c,depth/2,rise*s),((r+thickness)*c,depth/2,(rise+thickness)*s)])
    faces=[[0,2,3,1]]
    for i in range(segments):
        a=i*4; b=a+4
        faces.extend([[a,a+1,b+1,b],[a+3,a+2,b+2,b+3],
                      [a+1,a+3,b+3,b+1],[a+2,a,b,b+2]])
    a=segments*4
    faces.append([a,a+1,a+3,a+2])
    return vertices,faces


def bearing_margin(gallery,segments=20):
    """Minimum radial margin of the arch foot inside the inscribed capital."""
    from math import hypot
    radius=gallery['column_radius']*1.35*cos(pi/segments)
    return radius-hypot(gallery['thickness']/2,gallery['depth']/2)
