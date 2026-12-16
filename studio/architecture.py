"""Reusable editable settlement kit with shared mesh data."""
from math import cos, sin, pi, atan2
from random import Random

import bpy
import bmesh

from studio.shading import stylize_material
from studio.world import road


def linear(hex_color):
    return tuple((int(hex_color[i:i+2],16)/255)**2.2 for i in (0,2,4))


class Kit:
    def __init__(self, spec, stylized=True, quality="preview", *, bulk_meadow=False):
        self.spec = spec
        self.stylized = stylized
        self.quality = quality
        self.bulk_meadow = bulk_meadow
        self.materials = {}
        self.meshes = {}
        self.groups = {}
        rural = spec.get("kind") == "village"
        for key, color in spec["palette"].items():
            if stylized and key in ("ground", "road"):
                try:
                    from terrain.materials import build_ground_material
                    surf = "grass" if key == "ground" else ("packed_dirt" if rural else "cobblestone")
                    mat = build_ground_material(
                        surf,
                        profile="cinematic_anime",
                        quality="preview" if quality in ("draft", "preview") else "production",
                        mat_name=f"Kit_{spec.get('id', 'set')}_{key}",
                        use_uv=False,
                    )
                    mat.diffuse_color = (*linear(color), 1)
                    self.materials[key] = mat
                    continue
                except Exception:
                    pass
            mat = bpy.data.materials.new(key)
            mat.diffuse_color = (*linear(color),1)
            mat.roughness = .93
            if stylized:
                stylize_material(mat, role=key if key != "light" else "plaster", quality=quality)
            self.materials[key] = mat
        self.group("Land")

    def group(self, name):
        if name not in self.groups:
            collection = bpy.data.collections.new(name)
            bpy.context.scene.collection.children.link(collection)
            self.groups[name] = collection
        self.collection = self.groups[name]

    def piece(self, name, xyz, size, paint, shape="box", yaw=0):
        key = shape, paint
        if key not in self.meshes:
            mesh = bpy.data.meshes.new(f"{shape} | {paint}")
            bm = bmesh.new()
            if shape == "box":
                bmesh.ops.create_cube(bm, size=1)
                if self.stylized:
                    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.018, segments=1, affect="EDGES")
            elif shape == "leaf":
                bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.5)
            elif shape == "roof":
                vertices = [bm.verts.new((x,y,z)) for y in (-.5,.5)
                            for x,z in ((-.5,-.5),(.5,-.5),(0,.5))]
                for face in ((0,1,2),(3,5,4),(0,3,4,1),(1,4,5,2),(2,5,3,0)):
                    bm.faces.new([vertices[i] for i in face])
                if self.stylized:
                    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.012, segments=1, affect="EDGES")
            else:
                bmesh.ops.create_cone(bm, cap_ends=True, segments=14 if self.stylized else 10, radius1=.5,
                                      radius2=0 if shape=="spire" else .5, depth=1)
            bm.to_mesh(mesh)
            bm.free()
            if self.stylized and paint in ("ground", "road", "stone") and not mesh.uv_layers:
                uv_layer = mesh.uv_layers.new(name="AtelierUV")
                for poly in mesh.polygons:
                    axis = max(range(3), key=lambda i: abs(poly.normal[i]))
                    u_i, v_i = ((1, 2), (0, 2), (0, 1))[axis]
                    for li in poly.loop_indices:
                        co = mesh.vertices[mesh.loops[li].vertex_index].co
                        uv_layer.data[li].uv = (co[u_i], co[v_i])
            if self.stylized and hasattr(mesh, "polygons"):
                for poly in mesh.polygons:
                    poly.use_smooth = shape in ("leaf", "round", "spire")
            mesh.materials.append(self.materials[paint])
            self.meshes[key] = mesh
        obj = bpy.data.objects.new(name,self.meshes[key])
        self.collection.objects.link(obj)
        obj.location = xyz
        obj.scale = size
        obj.rotation_euler.z = yaw
        return obj

    def path(self, name, a, b, width, z=.016, paint="road"):
        dx, dy = b[0]-a[0], b[1]-a[1]
        self.piece(name, ((a[0]+b[0])/2,(a[1]+b[1])/2,z),
                   ((dx*dx+dy*dy)**.5+.14,width,.025), paint, yaw=atan2(dy,dx))

    def house(self, lot):
        self.group(lot["id"])
        x,y,d,w = (lot[k] for k in ("x","y","depth","width"))
        side, floors, variant = lot["side"], lot["floors"], lot["variant"]
        village = self.spec["kind"] == "village"
        story = 2.75 if village else 3.4
        h = story*floors
        facade = x-side*d/2
        beam = "wood" if village else "light"
        roof = "slate" if variant%3 == 0 else "roof"
        self.piece("Foundation",(x,y,.27),(d+.24,w+.24,.58),"stone")
        self.piece("Stucco",(x,y,h/2+.27),(d,w,h-.5),"light" if variant%2 else "plaster")
        self.piece("Pitched roof",(x,y,h+1.02),(d+.8,w+.82,2.12),roof,"roof")
        self.piece("Ridge",(x,y,h+2.06),(.18,w+.96,.18),beam)
        self.piece("Flue",(x+.9,y+w*.28,h+1.42),(.62,.68,2.8),"stone")
        self.piece("Chimney cap",(x+.9,y+w*.28,h+2.83),(.8,.84,.2),beam)
        self.piece("Entry",(facade-side*.07,y,1.12),(.17,1.18,2.24),"wood")
        self.path("Threshold", (facade,y), (road(self.spec,y)+side*lot["street"]*13,y), 1.48,.035)
        if lot["street"] >= 2:
            return
        # Exposed gables face the crossing streets and the camera on approach.
        for end in (-1, 1):
            wall_y = y + end*(w/2+.04)
            for xx in (-.47, .47):
                self.piece("Corner joint",(x+xx*d,wall_y,h/2),(.14,.18,h),beam)
            for floor in range(floors):
                for xx in (-.22,.22):
                    z = floor*story+1.52
                    self.piece("Gable light",(x+xx*d,wall_y,z),(1.03,.13,1.31),"glass")
                    self.piece("Transom",(x+xx*d,wall_y+end*.09,z+.18),(1.11,.08,.09),beam)
                    self.piece("Lintel",(x+xx*d,wall_y+end*.09,z+.73),(1.29,.17,.13),beam)
                    self.piece("Stone ledge",(x+xx*d,wall_y+end*.09,z-.69),(1.27,.26,.14),"stone")
            self.piece("Gable tie",(x,wall_y,h-.12),(d,.25,.23),beam)
            if village:
                for sign in (-1,1):
                    brace = self.piece("Gable brace",(x+sign*d*.19,wall_y+end*.13,h-.66),
                                       (1.56,.12,.11),beam)
                    brace.rotation_euler.y = sign*.78
        for offset in (-.49,-.145,.145,.49):
            self.piece("Upright",(facade-side*.09,y+offset*w,h/2),(.16,.14,h),beam)
        for floor in range(floors):
            z = floor*story
            self.piece("Cornice",(x,y,z+story-.12),(d+.34,w+.32,.24),beam)
            for offset in (-.31,.31):
                wy = y+offset*w
                self.piece("Recess",(facade-side*.1,wy,z+1.55),(.15,1.18,1.48),"wood")
                self.piece("Window",(facade-side*.19,wy,z+1.55),(.055,.96,1.23),"glass")
                self.piece("Mullion",(facade-side*.23,wy,z+1.55),(.065,.06,1.23),beam)
                self.piece("Sill",(facade-side*.2,wy,z+.85),(.4,1.4,.13),beam)
        if variant%2 == 0:
            for i in range(7):
                awning = self.piece("Canvas",(facade-side*.82,y+(i-3)*.43,2.32),
                                    (1.7,.435,.09),"cloth" if i%2 else "light")
                awning.rotation_euler.y = -side*.27
            for i in (-1,1):
                self.piece("Awning support",(facade-side*1.55,y+i*1.42,1.06),(.09,.09,2.12),"wood")

    def landmark(self):
        self.group(self.spec["landmark"])
        if self.spec["kind"] == "capital":
            for i in range(5):
                self.piece("Civic steps",(0,9,.18*i),(17-i*.66,10-i*.64,.32),"stone")
            self.piece("Assembly hall",(0,10,5.6),(13,6,10),"light")
            for x in range(-6,7,2):
                self.piece("Arcade column",(x,5.95,5.1),(.87,.87,9),"plaster","round")
                self.piece("Capital",(x,5.95,9.52),(1.3,1.3,.6),"light")
            for x in (-4,0,4):
                self.piece("Bronze portal",(x,6.93,3.25),(2.65,.2,5.1),"wood")
                self.piece("Rose window",(x,6.89,7.66),(1.6,.22,2.2),"glass")
                self.piece("Gilt lintel",(x,6.74,5.85),(3.1,.25,.24),"gold")
            self.piece("Entablature",(0,9,10.35),(15,8.3,1.1),"plaster")
            self.piece("Pediment",(0,9,12.1),(16,9,2.5),"roof","roof")
            self.piece("Rotunda",(0,10,14),(7,7,4),"light","round")
            self.piece("Dome",(0,10,16),(7.7,7.7,7),"roof","leaf")
            self.piece("Finial",(0,10,20),(.84,.84,2.5),"gold","spire")
        else:
            for x in (-4.6,4.6):
                for y in (-.8,1.3):
                    self.piece("Stall post",(x,y,1.13),(.12,.12,2.26),"wood")
                for i in range(8):
                    self.piece("Market cloth",(x,-.96+i*.34,2.32),(2.1,.345,.11),
                               "cloth" if i%2 else "light")
                self.piece("Trestle",(x,.2,.84),(1.46,2.54,.16),"wood")
                for y in (-.7,1):
                    self.piece("Trestle leg",(x,y,.44),(1.12,.16,.88),"wood")
                for i in range(3):
                    self.piece("Market basket",(x,.2+i*.34,1.1),(.38,.34,.36),"gold","round")
            for i in range(14):
                t = 2*pi*i/14
                self.piece("Well stone",(cos(t),sin(t),.46),(.38,.46,.92),"stone",yaw=t)
            for y in (-1,1):
                self.piece("Frame",(0,y,1.6),(.17,.2,3.2),"wood")
            self.piece("Well shelter",(0,0,3.05),(2.5,2.6,.95),"roof","roof")

    def _build_contoured_meadow(self, spec, rural, rng):
        """Replace flat plane meadow with contoured rolling countryside terrain, leveled along village lots."""
        bm = bmesh.new()
        n = 84
        span = 340.0
        half = span * 0.5
        seed_off = float(spec.get("seed", 423) % 97) * 0.37
        verts = []
        for iy in range(n + 1):
            y = -half + (iy / n) * span
            road_cx = road(spec, y)
            clear_half = 18.0 + (0.0 if rural else 8.0)
            row = []
            for ix in range(n + 1):
                x = -half + (ix / n) * span
                dx = max(0.0, abs(x - road_cx) - clear_half)
                edge_t = min(1.0, dx / 26.0)
                edge_t = edge_t * edge_t * (3.0 - 2.0 * edge_t)
                hills = (
                    3.2 * sin(x * 0.032 + seed_off) * cos(y * 0.028 - seed_off)
                    + 5.5 * (0.5 + 0.5 * sin(x * 0.017 - y * 0.015 + seed_off))
                    + 1.6 * sin(x * 0.075 + y * 0.065)
                )
                z = (hills * edge_t) if dx > 0.0 else -0.025
                row.append(bm.verts.new((x, y, z)))
            verts.append(row)

        uv_layer = bm.loops.layers.uv.verify()
        for iy in range(n):
            for ix in range(n):
                v00, v10 = verts[iy][ix], verts[iy][ix + 1]
                v11, v01 = verts[iy + 1][ix + 1], verts[iy + 1][ix]
                f = bm.faces.new([v00, v10, v11, v01])
                f.smooth = True
                for lp in f.loops:
                    lp[uv_layer].uv = (lp.vert.co.x, lp.vert.co.y)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("Kit_Meadow_Terrain")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(self.materials["ground"])
        obj = bpy.data.objects.new("Meadow", me)
        obj["atelier_ground_surface"] = "grass"
        self.collection.objects.link(obj)
        return obj

    def build(self, layout, skip_orchard=False):
        spec = self.spec
        extent = layout["extent"]
        rural = spec["kind"] == "village"
        rng = Random(spec["seed"])
        if self.stylized:
            if self.bulk_meadow:
                from studio.accelerator_v7 import build_meadow
                build_meadow(self, spec, rural)
            else:
                self._build_contoured_meadow(spec, rural, rng)
        else:
            self.piece("Meadow",(0,0,-.25),(340,340,.5),"ground")
        for offset in range(1-spec["rows"],spec["rows"]):
            for y in range(-extent,extent,2):
                rw = spec["road_width"] if offset == 0 else 3.2
                self.path("Avenue",(road(spec,y)+offset*13,y),(road(spec,y+2)+offset*13,y+2), rw, z=0.02 if self.stylized else 0.016)
                if self.stylized and rural and offset == 0 and abs(y) % 6 == 0:
                    # Curb stones / dirt shoulder transition along Lakstin track
                    for sgn in (-1, 1):
                        vx = road(spec, y) + sgn * (rw * 0.5 + 0.35)
                        self.piece("RoadsideVerge", (vx, y + 0.5, 0.015), (0.55, 2.2, 0.05), "road", yaw=rng.uniform(-0.1, 0.1))
        for i in range(-spec["blocks"],spec["blocks"]+1):
            if i%4 == 0:
                y = i*spec["spacing"]
                self.path("Cross street",(-13*spec["rows"],y),(13*spec["rows"],y),4,.03)
        sq = self.piece("Square",(0,0,.028),(14 if rural else 28,11,.058),"road")
        sq["atelier_ground_surface"] = "packed_dirt" if rural else "cobblestone"
        for lot in layout["lots"]:
            self.house(lot)
        self.landmark()
        self.group("Banners")
        for side in (-1, 1):
            x = side*(3.5 if rural else 7)
            y = 2 if rural else -3
            top = 3.1 if rural else 6.5
            self.piece("Staff",(x,y,top/2),(.09,.09,top),"wood","round")
            self.piece("Finial",(x,y,top+.1),(.22,.22,.35),"gold","spire")
            for i in range(9):
                cloth = self.piece("Pennant pleat",(x+side*(i+.5)*.115,y,top-.54),
                                   (.125,.035,.87-.038*i),"cloth" if i<8 else "gold")
                for frame in range(1, 601, 6):
                    cloth.location.y = y+.14*(i/8)*sin(.13*frame-i*.62+side)
                    cloth.keyframe_insert("location",index=1,frame=frame)

        self.group("Horizon")
        for i in range(48):
            t = i*pi/24
            distance = rng.uniform(98,132)
            self.piece("Hills",(distance*cos(t),distance*sin(t),-3),
                       (rng.uniform(36,75),55,rng.uniform(26,62)),"leaf" if i%3 else "ground","leaf")
        if not skip_orchard:
            self.group("Orchard" if rural else "Promenade")
            edge = spec["rows"]*13
            for i in range(80):
                x = rng.choice([-1,1])*rng.uniform(edge,edge+15)
                y = rng.uniform(-extent,extent)
                h = rng.uniform(3,7)
                self.piece("Trunk",(x,y,h*.33),(.39,.39,h*.66),"wood","round")
                for j in range(3):
                    self.piece("Crown",(x+cos(j*2),y+sin(j*2),h*.78+j*.45),
                               (h*.69,h*.63,h*.67),"leaf" if j<2 else "ground","leaf")
        if rural and self.stylized:
            self.group("Cropland")
            try:
                from terrain.materials import build_ground_material
                farm_mat = build_ground_material("agricultural_field", profile="cinematic_anime", quality="preview", mat_name=f"Kit_{spec.get('id','v')}_field")
            except Exception:
                farm_mat = self.materials["road"]
            for side in (-1, 1):
                for plot_y in (-22.0, 22.0):
                    p_obj = self.piece("AgriculturalField", (side * 38.0, plot_y, 0.04), (24.0, 32.0, 0.10), "road")
                    p_obj.data = p_obj.data.copy()
                    p_obj.data.materials.clear()
                    p_obj.data.materials.append(farm_mat)
                    p_obj["atelier_ground_surface"] = "agricultural_field"
                for y in range(-36, 37, 3):
                    self.piece("Post",(side*11,y,.56),(.16,.16,1.12),"wood")
                    if y%40 and y < 36:
                        self.piece("Fence",(side*11,y+1.5,.7),(.11,3,.16),"wood")
        elif rural:
            self.group("Cropland")
            for side in (-1,1):
                for i in range(34):
                    x = side*(31+i*.86)
                    self.piece("Furrow",(x,0,.09),(.65,90,.18),"gold" if i%5 else "road")
                for y in range(-36,37,3):
                    self.piece("Post",(side*11,y,.56),(.16,.16,1.12),"wood")
                    if y%40 and y < 36:
                        self.piece("Fence",(side*11,y+1.5,.7),(.11,3,.16),"wood")
