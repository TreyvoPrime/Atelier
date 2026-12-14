"""Buildsona V1 geometry preview port. Standalone, not Blender execution."""
import math,random
from pathlib import Path
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
OUT=Path(__file__).parent
P={'stone':(.48,.43,.36),'stone_light':(.65,.58,.47),'stone_dark':(.33,.29,.25),'mortar':(.24,.21,.18),'wood':(.24,.12,.065),'wood_light':(.41,.24,.13),'iron':(.12,.14,.16),'glass':(.16,.34,.40),'roof':(.27,.095,.105),'plaster':(.72,.65,.51),'ground':(.37,.40,.36)}
parts=[]
def box(c,s,m,b=.025,tilt=0):
    h=np.array(s)/2;b=min(b,min(s)*.2)
    if b:
        # Chamfered box, one-segment proxy for Blender's two-segment bevel.
        points=[]
        for sign in np.array(list(__import__('itertools').product([-1,1],repeat=3))):
            for i in range(3):
                q=h-b;q=q.copy();q[i]=h[i];points.append(q*sign)
        mesh=trimesh.convex.convex_hull(points)
    else:mesh=trimesh.creation.box(extents=s)
    if tilt:mesh.apply_transform(trimesh.transformations.rotation_matrix(tilt,[0,1,0]))
    mesh.apply_translation(c);parts.append((mesh,m))
def masonry(x0,x1,z0,z1,depth=.32,seed=1):
    if x1<=x0 or z1<=z0:return
    box(((x0+x1)/2,0,(z0+z1)/2),(x1-x0,depth-.045,z1-z0),'mortar',.008)
    rng=random.Random(seed);rows=max(1,round((z1-z0)/.30));h=(z1-z0)/rows
    for row in range(rows):
        x=x0
        while x<x1-1e-6:
            step=min(x1-x,.30 if row%2 and x==x0 else rng.uniform(.48,.73))
            if x1-x-step<.13:step=x1-x
            gap=min(.016,step*.12,h*.12);m=rng.choices(['stone','stone_light','stone_dark'],[7,2,1])[0]
            box((x+step/2,0,z0+(row+.5)*h),(step-gap,depth,h-gap),m,.026);x+=step
def wall(op=None):
    if op is None:masonry(-1.5,1.5,0,3)
    else:
        w,lo,hi=op
        masonry(-1.5,-w/2,0,3,seed=2);masonry(w/2,1.5,0,3,seed=3)
        masonry(-w/2,w/2,0,lo,seed=4);masonry(-w/2,w/2,hi,3,seed=5)
    box((0,0,2.94),(3,.39,.12),'stone_light',.018)
def timber():
    box((0,0,1.5),(3,.3,3),'plaster',.018)
    for x in [-1.42,0,1.42]:box((x,-.17,1.5),(.15,.11,3),'wood',.018)
    for z in [.09,1.5,2.91]:box((0,-.17,z),(3,.11,.16),'wood',.018)
    for x,t in [(-.71,-.72),(.71,.72)]:box((x,-.18,2.2),(.12,.10,1.70),'wood_light',.012,t)
def window():
    for x in [-.54,.54]:box((x,0,.675),(.12,.32,1.35),'wood',.014)
    for z in [.06,1.29]:box((0,0,z),(1.08,.32,.12),'wood',.014)
    for x in [-.24,.24]:
        for z in [.36,.99]:box((x,0,z),(.45,.035,.56),'glass',.006)
    box((0,0,.675),(.08,.14,1.11),'wood_light',.009);box((0,0,.675),(.96,.14,.08),'wood_light',.009)
    box((0,0,.03),(1.28,.44,.06),'stone_light',.015)
def door():
    for x in [-.54,.54]:box((x,0,1.1),(.12,.32,2.2),'stone_light',.02)
    box((0,0,2.14),(1.08,.32,.12),'stone_light',.02)
    for i in range(6):box((-.375+i*.15,0,1),(.145,.13,1.98),'wood' if i%2 else 'wood_light',.012)
    for z in [.35,1.65]:box((0,-.082,z),(.9,.035,.09),'iron',.009)
    box((.32,-.12,1.05),(.11,.1,.1),'iron',.02)
def roof():
    for side in [-1,1]:
        t=side*math.atan2(1.2,1.5)
        box((side*.75,0,.60),(1.92,3,.12),'wood',.02,t)
        for row in range(5):
            x=side*(.15+.3*row)
            for j in range(10):box((x,-1.35+j*.3,1.2-.8*abs(x)+.085),(.4,.295,.09),'roof',.016,t)
    box((0,0,1.29),(.16,3,.15),'roof',.03)
def floor():
    box((0,0,.075),(3,3,.15),'wood',.015)
    for i in range(10):
        for j in range(2):box((-1.35+i*.3,-.75+j*1.5,.18),(.287,1.487,.08),'wood_light' if (i+j)%3 else 'wood',.012)
def fence():
    for x in [-1.395,1.395]:
        box((x,0,.6),(.16,.16,1.2),'wood',.025);box((x,0,1.21),(.21,.21,.12),'wood_light',.022)
    for z in [.25,.9]:box((0,0,z),(2.79,.12,.13),'wood_light',.018)
    for i in range(9):box((-1.2+i*.3,0,.61),(.09,.09,.96),'wood',.012)
def column():
    for z,s,h in [(.12,.66,.24),(.31,.52,.14),(2.69,.52,.14),(2.88,.66,.24)]:box((0,0,z),(s,s,h),'stone_light',.035)
    for i in range(7):box((0,0,.38+(i+.5)*.32),(.39,.39,.309),'stone' if i%3 else 'stone_light',.025)
def stairs():
    for i in range(6):
        h=(i+1)*.18;box((0,-.75+i*.3,h/2),(1.5,.3,h),'stone',.022)
KIT={'stone wall':wall,'timber wall':timber,'window wall':lambda:wall((1.2,.9,2.25)),'door wall':lambda:wall((1.2,0,2.2)),'floor':floor,'fence':fence,'window':window,'door':door,'column':column,'roof':roof,'stairs':stairs}
def place(name,xyz,rot=0):
    start=len(parts);KIT[name]();T=trimesh.transformations.rotation_matrix(rot,[0,0,1]);T[:3,3]=xyz
    for mesh,_ in parts[start:]:mesh.apply_transform(T)
def gable(y):
    # Preview-only closure: V1 has no gable end module.
    v=[[-1.5,y-.12,3],[1.5,y-.12,3],[0,y-.12,4.2],[-1.5,y+.12,3],[1.5,y+.12,3],[0,y+.12,4.2]]
    m=trimesh.convex.convex_hull(v);parts.append((m,'plaster'))
    for s in [-1,1]:
        box((s*.75,y-.14 if y<0 else y+.14,3.6),(1.92,.08,.13),'wood',.014,s*math.atan2(1.2,1.5))
    box((0,y-.14 if y<0 else y+.14,3.55),(.12,.08,1.1),'wood',.014)
def assemble():
    # 3 x 6 meter cottage: side modules sit on the module grid; corner overlaps intentionally left uncorrected in V1.
    place('door wall',(0,-3,0));place('door',(0,-3,0))
    place('stone wall',(0,3,0),math.pi)
    for x,rot in [(1.5,math.pi/2),(-1.5,-math.pi/2)]:
        for y in [-1.5,1.5]:
            place('window wall',(x,y,0),rot);place('window',(x,y,.9),rot)
    for y in [-1.5,1.5]:place('roof',(0,y,3));place('floor',(0,y,-.22))
    gable(-3);gable(3)
    place('fence',(3.1,-1.5,0),math.pi/2);place('fence',(3.1,1.5,0),math.pi/2)
def combined(items):
    return {m:trimesh.util.concatenate([q for q,n in items if n==m]) for m in set(n for _,n in items)}
def render(items,path,cam,focal,scale,w=1500,h=1100):
    r=vtk.vtkRenderer();r.SetBackground(.12,.15,.19);r.SetBackground2(.31,.36,.42);r.GradientBackgroundOn()
    for m,q in combined(items).items():
        p=vtk.vtkPoints();p.SetData(numpy_to_vtk(np.ascontiguousarray(q.vertices),deep=True));poly=vtk.vtkPolyData();poly.SetPoints(p)
        ff=np.ascontiguousarray(np.column_stack([np.full(len(q.faces),3),q.faces]).ravel(),dtype=np.int64)
        ca=vtk.vtkCellArray();ca.SetCells(len(q.faces),numpy_to_vtkIdTypeArray(ff,deep=True));poly.SetPolys(ca)
        mapper=vtk.vtkPolyDataMapper();mapper.SetInputData(poly);a=vtk.vtkActor();a.SetMapper(mapper);pr=a.GetProperty();pr.SetColor(*P[m]);pr.SetAmbient(.34);pr.SetDiffuse(.72);pr.SetSpecular(.13 if m=='glass' else .04);pr.SetSpecularPower(18);pr.SetInterpolationToFlat();r.AddActor(a)
    for pos,col,intensity in [(( -6,-8,12),(1,.89,.76),.9),((8,-2,7),(.72,.83,1),.52),((0,9,10),(1,.84,.65),.4)]:
        l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(*focal);l.SetColor(*col);l.SetIntensity(intensity);r.AddLight(l)
    c=r.GetActiveCamera();c.SetPosition(*cam);c.SetFocalPoint(*focal);c.SetViewUp(0,0,1);c.ParallelProjectionOn();c.SetParallelScale(scale);r.ResetCameraClippingRange()
    rw=vtk.vtkRenderWindow();rw.SetOffScreenRendering(1);rw.AddRenderer(r);rw.SetSize(w,h);rw.SetMultiSamples(4);rw.Render()
    f=vtk.vtkWindowToImageFilter();f.SetInput(rw);f.Update();writer=vtk.vtkPNGWriter();writer.SetFileName(str(path));writer.SetInputConnection(f.GetOutputPort());writer.Write();rw.Finalize()
if __name__=='__main__':
    assemble();model=list(parts)
    s=trimesh.Scene()
    for m,q in combined(model).items():
        q.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(name=m,baseColorFactor=[*P[m],1],roughnessFactor=.82 if m!='glass' else .28,metallicFactor=.65 if m=='iron' else 0));s.add_geometry(q,geom_name=m)
    s.export(OUT/'buildsona_cottage.glb')
    box((0,0,-.32),(7.8,8.6,.2),'ground',.05)
    render(parts,OUT/'cottage.png',(10,-12,8),(0,0,1.7),5.3)
    parts.clear()
    for i,n in enumerate(KIT):place(n,((i%4-1.5)*4.3,(i//4-1)*4.7,0))
    render(parts,OUT/'kit.png',(12,-21,17),(0,0,1),9.0,1600,1250)
    print('cottage components',len(model),'triangles',sum(len(q.faces) for q,_ in model),'kit components',len(parts))
