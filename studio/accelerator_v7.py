"""Cold native construction helpers and exact-pixel qualification policy."""
from array import array
from math import sin, cos, isfinite
from statistics import median


def meadow_grid(spec, rural, n=84, span=340.0):
    if type(n) is not int or not 1 <= n <= 512 or not isfinite(span) or span <= 0:
        raise ValueError('Invalid terrain resolution')
    half=span*.5; seed_off=float(spec.get('seed',423)%97)*.37
    coords=[-half+(i/n)*span for i in range(n+1)]
    sx=[sin(x*.032+seed_off) for x in coords]
    clear_half=18.0+(0.0 if rural else 8.0)
    vertices=[]; faces=[]
    for y in coords:
        road_cx=spec['curve']*sin(y/13); cy=cos(y*.028-seed_off)
        for x,s in zip(coords,sx):
            dx=max(0.0,abs(x-road_cx)-clear_half)
            edge=min(1.0,dx/26.0); edge=edge*edge*(3.0-2.0*edge)
            hills=3.2*s*cy+5.5*(.5+.5*sin(x*.017-y*.015+seed_off))+1.6*sin(x*.075+y*.065)
            vertices.append((x,y,hills*edge if dx>0.0 else -.025))
    width=n+1
    for y in range(n):
        for x in range(n):
            i=y*width+x; faces.append((i,i+1,i+width+1,i+width))
    return vertices,faces


def build_meadow(kit, spec, rural):
    """Same authored grid, winding, smoothing and world XY UVs, bulk mesh API."""
    import bpy
    vertices,faces=meadow_grid(spec,rural)
    mesh=bpy.data.meshes.new('Kit_Meadow_Terrain')
    mesh.from_pydata(vertices,[],faces)
    mesh.update(calc_edges=True)
    if mesh.validate(verbose=False):
        raise ValueError('Bulk terrain needed unexpected geometry repair')
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    # Read stored float32 positions and loop order, rather than guessing Blender indexing.
    coords=array('f',[0.0])*(3*len(mesh.vertices)); mesh.vertices.foreach_get('co',coords)
    indices=array('i',[0])*len(mesh.loops); mesh.loops.foreach_get('vertex_index',indices)
    uv=array('f',(coords[3*i+j] for i in indices for j in (0,1)))
    layer=mesh.uv_layers.new(name='UVMap'); layer.uv.foreach_set('vector',uv)
    mesh.materials.append(kit.materials['ground']); mesh.update()
    obj=bpy.data.objects.new('Meadow',mesh); obj['atelier_ground_surface']='grass'
    kit.collection.objects.link(obj)
    return obj


def decide(trials, frames, minimum_gain=.05):
    """Conservative paired sample gate. Full-run candidate remains review-only."""
    if type(frames) is not int or frames<1 or not 0<=minimum_gain<1 or not 2<=len(trials)<=5:
        raise ValueError('Invalid qualification budget')
    ref=trials[0]['still_pixels']; times=[]; costs=[]
    if not isinstance(ref,list) or not ref or len(ref)>frames:
        raise ValueError('Invalid sample')
    for t in trials:
        a,b=t['still_seconds'],t['batch_seconds']
        if any(type(x) not in (float,int) or not isfinite(x) or x<=0 for x in (a,b)):
            raise ValueError('Invalid measured timing')
        if t['still_pixels']!=ref or t['batch_pixels']!=ref:
            return {'eligible':False,'reason':'sample_pixel_mismatch','exact_sample_pixels':False}
        times.append((a,b)); costs.append(a+b)
    a=median(t[0] for t in times); b=median(t[1] for t in times)
    gain=1-b/a; projected=(a-b)*frames/len(ref); qualification=sum(costs)
    return {'eligible':gain>=minimum_gain and projected>qualification,
            'reason':'measured_sample_gate','exact_sample_pixels':True,'sample_speedup':a/b,
            'sample_reduction':gain,'projected_render_seconds_saved':projected,
            'qualification_render_seconds':qualification,'sample_frames':len(ref),
            'scope':'Projection only; excludes setup/verification/encoding, not a guaranteed saving.'}
