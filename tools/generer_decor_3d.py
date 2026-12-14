"""Décor 3D de la carte photo (layout: etage).

Usage : python generer_decor_3d.py <jour|nuit> <taille %> <échantillons>  (module pip « bpy »).
Écrit <mode>.png et geo.json (tracés et repères) dans $OUT.
"""
import bpy, bmesh, math, random, json, os, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
R = random.Random(4)
args = sys.argv[1:]; MODE = args[0]; PCT = int(args[1]); SPP = int(args[2])
NIGHT = MODE == "nuit"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

def mat(name, rgb, rough=.6, metal=0., emit=None, es=0., bump=0., bscale=40, var=0., vscale=6, alpha=1., trans=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    lin = [((c/255)/12.92 if c/255 <= .04045 else (((c/255)+.055)/1.055)**2.4) for c in rgb]
    p.inputs["Base Color"].default_value = (*lin, 1); p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal; p.inputs["Alpha"].default_value = alpha
    p.inputs["Transmission Weight"].default_value = trans
    if emit:
        p.inputs["Emission Color"].default_value = (*[(c/255)**2.2 for c in emit], 1); p.inputs["Emission Strength"].default_value = es
    if bump or var:
        tc = nt.nodes.new("ShaderNodeNewGeometry")
    if var:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = vscale; n.inputs["Detail"].default_value = 6
        nt.links.new(tc.outputs["Position"], n.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = .3; mr.inputs["From Max"].default_value = .7
        mr.inputs["To Min"].default_value = 1-var; mr.inputs["To Max"].default_value = 1+var
        nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeVectorMath"); mx.operation = "SCALE"; mx.inputs[0].default_value = lin
        nt.links.new(mr.outputs["Result"], mx.inputs["Scale"]); nt.links.new(mx.outputs["Vector"], p.inputs["Base Color"])
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = bscale; n.inputs["Detail"].default_value = 4
        nt.links.new(tc.outputs["Position"], n.inputs["Vector"])
        b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .02
        nt.links.new(n.outputs["Fac"], b.inputs["Height"]); nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m

def obj(name, verts, faces, m, smooth=False, bevel=0.):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if m: me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 2
    return o

def box(x0, x1, y0, y1, z0, z1, m, bevel=0.):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [(0,1,3,2), (4,6,7,5), (0,4,5,1), (2,3,7,6), (0,2,6,4), (1,5,7,3)]
    return obj("box", v, f, m, bevel=bevel)

def tube(pts, r, m, name="t", res=5):
    c = bpy.data.curves.new(name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = res; c.use_fill_caps = True
    s = c.splines.new("POLY"); s.points.add(len(pts)-1)
    for i, p in enumerate(pts): s.points[i].co = (*p, 1)
    c.materials.append(m); o = bpy.data.objects.new(name, c); col.objects.link(o); return o

def fillet(pts, r=.09, n=6):
    out = [Vector(pts[0])]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        u, v = a-b, c-b; k = min(r, u.length/2, v.length/2)
        p0, p1 = b+u.normalized()*k, b+v.normalized()*k
        for i in range(n+1):
            t = i/n; out.append((1-t)**2*p0 + 2*(1-t)*t*b + t*t*p1)
    out.append(Vector(pts[-1])); return [tuple(p) for p in out]

def cyl(c, r, h, m, axis="z", n=48, bevel=.006):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=h)
    me = bpy.data.meshes.new("cyl"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    for p in me.polygons: p.use_smooth = len(p.vertices) == 4
    o = bpy.data.objects.new("cyl", me); col.objects.link(o); o.location = c
    if axis == "y": o.rotation_euler = (math.pi/2, 0, 0)
    if axis == "x": o.rotation_euler = (0, math.pi/2, 0)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 2; md.limit_method = "ANGLE"
    return o

def poly_prism(poly, y0, y1, m):      # polygone (x,z) extrudé en profondeur
    n = len(poly); v = [(x, y0, z) for x, z in poly] + [(x, y1, z) for x, z in poly]
    f = [tuple(range(n))[::-1], tuple(range(n, 2*n))] + [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
    return obj("prism", v, f, m)

# ---------- matières ----------
white = mat("blanc", (236, 235, 231), .85, bump=.04, bscale=120)
ceil = mat("plafond", (236, 235, 231), .9)
block = mat("parpaing", (152, 150, 146), .95, bump=.6, bscale=70, var=.22, vscale=25)
mortar = mat("mortier", (188, 184, 176), .95, bump=.4, bscale=90)
wool = mat("isolant", (222, 176, 62), 1, bump=1., bscale=45, var=.3, vscale=28)
concrete = mat("beton", (132, 130, 126), .95, bump=.6, bscale=55, var=.18, vscale=14)
screed = mat("chape", (171, 166, 157), .95, bump=.5, bscale=80, var=.1, vscale=20)
xps = mat("pse", (62, 140, 208), .7, bump=.15, bscale=60)
stone = [mat(f"pierre{i}", c, .42, bump=.12, bscale=14, var=.13, vscale=3.5) for i, c in enumerate([(138,137,133), (146,144,139), (131,130,127), (142,139,133)])]
joint = mat("joint", (92, 90, 86), .9)
wood = [mat(f"chene{i}", c, .38, bump=.05, bscale=30, var=.2, vscale=9) for i, c in enumerate([(173,121,72), (158,106,61), (186,135,84), (144,95,54), (167,117,70)])]
grout = mat("fond", (78, 52, 30), .8)
copper = mat("cuivre", (196, 118, 76), .28, 1.)
brass = mat("laiton", (196, 160, 82), .3, 1.)
steel = mat("inox", (196, 198, 200), .3, 1.)
alu = mat("alu", (170, 174, 178), .42, 1.)
paint = mat("laque", (232, 234, 235), .28)
dark = mat("noir", (28, 30, 33), .45)
rubber = mat("caoutchouc", (38, 38, 40), .8)
red = mat("rouge", (176, 38, 34), .35)
redpipe = mat("depart", (178, 182, 188), .35, .8)
pex = mat("per", (214, 214, 210), .4)
foam_a = mat("frigo_a", (48, 46, 52), .75, bump=.2)
water = mat("eau", (70, 130, 190), .25, emit=(40, 90, 150), es=.12)
glass = mat("vitre", (170, 200, 230), .05, emit=(255, 206, 140) if NIGHT else (190, 215, 240), es=.05 if NIGHT else .55)
tile = [mat(f"tuile{i}", c, .75, bump=.3, bscale=50, var=.18, vscale=10) for i, c in enumerate([(176,86,52), (160,72,44), (190,104,66), (146,70,46)])]
zinc = mat("zinc", (74, 76, 80), .45, .7)
timber = mat("bois", (150, 108, 68), .7, var=.2, vscale=12)

# ---------- dimensions ----------
XR = 7.4                     # bord droit (hors champ)
D = 2.6                      # profondeur des pièces
Z1, H = 3.05, 2.55           # sol de l'étage, hauteur sous plafond (identique aux deux niveaux)
CX0, CY0, CY1 = 3.75, .12, 1.8   # ouverture dans le sol (plancher chauffant)

TX0, TY0 = 1.3, 1.3          # saignée dans le sol : de la PAC aux serpentins

def solid(x0, x1, y0, y1):
    """Parties d'un rectangle de sol hors découpe et hors saignée."""
    out = []
    for ax, bx, ay, by in ((-9, TX0, -9, 9), (TX0, CX0, -9, TY0), (TX0, CX0, CY1, 9), (CX0, 99, CY1, 9)):
        r = (max(x0, ax), min(x1, bx), max(y0, ay), min(y1, by))
        if r[1]-r[0] > .02 and r[3]-r[2] > .02: out.append(r)
    return out

# ---------- structure ----------
for z0 in (0., Z1):
    # fond des pièces, plafond
    box(.45, XR, D, D+.3, z0, z0+H, white)
    box(.45, XR, -.02, D, z0+H, z0+H+.06, ceil)
    for x in (1.9, 4.3, 6.2):
        cyl((x, 1.1, z0+H-.012), .085, .02, steel)
        cyl((x, 1.1, z0+H-.026), .065, .01, mat("spot", (255,244,224), .5, emit=(255,232,200), es=14 if NIGHT else 2.5))
    # fenêtre
    wx0, wx1 = 4.75, 6.35
    box(wx0, wx1, D-.015, D, z0+.95, z0+2.1, glass)
    for x in (wx0, (wx0+wx1)/2-.025, wx1-.05): box(x, x+.05, D-.06, D-.01, z0+.95, z0+2.1, paint, .006)
    for z in (z0+.92, z0+2.07): box(wx0-.02, wx1+.02, D-.07, D-.01, z, z+.055, paint, .006)
    skirt = stone[2] if z0 == 0 else wood[1]
    box(.45, XR, D-.022, D, z0, z0+.09, skirt, .004)
    box(.45, .472, .0, D, z0, z0+.09, skirt, .004)

# mur extérieur en coupe : parpaings, isolant, plaque de plâtre
def wall_cut(z0, z1):
    z = z0; k = 0
    while z < z1-.02:
        h = min(.25, z1-z)
        box(0, .24, 0, D+.3, z+.008, z+h-.008, block, .006)
        box(.008, .232, .006, D+.29, z-.01, z+.012, mortar)
        z += h; k += 1
    box(.24, .395, .004, D+.3, z0, z1, wool, .012)
    box(.395, .45, -.002, D+.3, z0, z1, white, .004)
wall_cut(0, H+.02); wall_cut(Z1, Z1+H+.02)

# dalles en coupe
for top in (0., Z1):
    base = top-.5
    for x0, x1, y0, y1, hole in [(*r, False) for r in solid(0, XR, 0, D+.3)] + [(CX0, XR, 0, CY1, True), (TX0, CX0, TY0, CY1, True)]:
        box(x0, x1, y0, y1, base, top-.27, concrete, .008)          # dalle béton
        box(x0, x1, y0+.004, y1, top-.27, top-.17, xps if hole else wool)   # isolant
        if not hole: box(x0, x1, y0+.002, y1, top-.17, top-.035, screed)
    # tranche de la découpe (chape visible)
    box(CX0-.02, CX0, 0, CY1, top-.17, top-.035, screed)
box(0, XR+1, .02, D+.3, -1.6, -.5, mat('terre2', (84,62,44), 1, bump=.8, bscale=30, var=.25, vscale=12)); box(-9, 0, .0, 12, -1.6, -.6, mat('terre3', (84,62,44), 1, bump=.8, bscale=30, var=.25, vscale=12))

# carrelage pierre (rdc)
for a, b, c, d in solid(.45, XR, 0, D): box(a, b, c, d, -.036, -.02, joint)
S = .82
for i in range(int((XR-.45)/S)+1):
    for j in range(int(D/S)+1):
        x0, y0 = .45+i*S, -.0+j*S
        x1, y1 = min(x0+S-.008, XR), min(y0+S-.008, D)
        if x1-x0 < .02 or y1-y0 < .02: continue
        m = R.choice(stone)
        pieces = solid(x0, x1, y0, y1)
        for a, b, c, d in pieces:
            if b-a > .02 and d-c > .02: box(a, b, c, d, -.022, 0, m, .004)

# parquet en point de Hongrie (étage)
def clip(poly, axis, val, keep_less):
    out = []
    for i, p in enumerate(poly):
        q = poly[(i+1) % len(poly)]
        ip = (p[axis] <= val) == keep_less; iq = (q[axis] <= val) == keep_less
        if ip: out.append(p)
        if ip != iq:
            t = (val-p[axis])/(q[axis]-p[axis]); out.append((p[0]+t*(q[0]-p[0]), p[1]+t*(q[1]-p[1])))
    return out
def plank(poly, m):
    if len(poly) < 3: return
    n = len(poly); v = [(x, y, Z1-.02) for x, y in poly] + [(x, y, Z1) for x, y in poly]
    f = [tuple(range(n))[::-1], tuple(range(n, 2*n))] + [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
    obj("lame", v, f, m, bevel=.0025)
for a, b, c, d in solid(.45, XR, 0, D): box(a, b, c, d, Z1-.036, Z1-.019, grout)
W, PW = .46, .125
i = 0; x = .45
while x < XR:
    s = 1 if i % 2 == 0 else -1
    y = -W-PW
    while y < D+W:
        a = y if s > 0 else y+W; b = y+W if s > 0 else y
        q = [(x+.002, a), (x+W-.002, b), (x+W-.002, b+PW-.004), (x+.002, a+PW-.004)]
        q = clip(clip(clip(clip(q, 0, XR, True), 1, 0, False), 1, D, True), 0, .45, False)
        m = R.choice(wood)
        if q:
            mid = clip(clip(q, 0, TX0, False), 0, CX0, True)
            plank(clip(q, 0, TX0, True), m); plank(clip(mid, 1, TY0, True), m); plank(clip(mid, 1, CY1, False), m)
            plank(clip(clip(q, 0, CX0, False), 1, CY1, False), m)
        y += PW
    x += W; i += 1

# ---------- planchers chauffants ----------
paths = {}
def loop(z):
    d, rings = .2, 2
    x0, x1, y0, y1 = CX0+.2, 5.98, CY0+.05, CY1-.14
    def spiral(o):
        pts = []
        for k in range(rings):
            a = k*2*d+o
            if k == 0: pts.append((x0-.0, y1-a))
            pts += [(x1-a, y1-a), (x1-a, y0+a), (x0+a, y0+a), (x0+a, y1-a-2*d)]
        return pts
    go, back = spiral(0), spiral(d)
    end = go[-1]; go.append((end[0]+d*3, end[1])); back.append((end[0]+d*3, back[-1][1])); 
    full_go = [(x, y, z) for x, y in go]
    full_back = [(x, y, z) for x, y in back]
    full_go.append(full_back[-1])
    return full_go, full_back
for level, top in (("c1", 0.), ("c2", Z1)):
    zp = top-.135
    for gx in [CX0+.1+.2*i for i in range(20)]: box(gx, gx+.006, CY0-.1, CY1, top-.17, top-.163, alu)
    go, back = loop(zp)
    paths[level+"_go"], paths[level+"_back"] = go, back

# ---------- unité intérieure ----------
KZ = .88; before = set(col.objects)
ux0, ux1, uy0, uy1, uh = .76, 2.04, 1.86, 2.5, 2.22
box(ux0, ux1, uy1-.04, uy1, .06, uh, dark)
for x in (ux0, ux1-.045): box(x, x+.045, uy0, uy1, .06, uh, paint, .012)
for z in (.06, 1.02, uh-.05): box(ux0, ux1, uy0, uy1, z, z+.05, paint, .012)
for x in (ux0+.06, ux1-.1): box(x, x+.05, uy0+.05, uy1-.05, 0, .06, dark)
uc = (ux0+ux1)/2
# ballon ECS ouvert
ty = uy0+.3
def half_shell(cx, cy, r, z0, z1, m, n=40):
    v, f = [], []
    for i in range(n+1):
        a = math.pi*i/n
        v += [(cx+r*math.cos(a), cy+r*math.sin(a)*.8, z0), (cx+r*math.cos(a), cy+r*math.sin(a)*.8, z1)]
    for i in range(n): f.append((2*i, 2*i+2, 2*i+3, 2*i+1))
    obj("shell", v, f, m, smooth=True)
half_shell(uc, ty, .44, .16, .95, steel)
half_shell(uc, ty, .41, .19, .92, water)
for z, s in ((.16, -1), (.95, 1)):
    for k in range(5):
        rr = .44*math.cos(k*math.pi/2/5.2)
        half_shell(uc, ty, rr, z+s*k*.012, z+s*(k+1)*.012, steel)
coil = [(uc+.27*math.cos(t), ty-.02+.2*math.sin(t), .24+.55*t/(2*math.pi*7)) for t in [i*2*math.pi/28 for i in range(28*7+1)]]
tube(coil, .022, copper)
tube([(uc, ty-.2, .82), (uc, ty-.2, .99)], .02, brass)
# partie hydraulique
fy = uy0+.14
ex = (ux0+.19, fy+.06)                                   # échangeur à plaques
box(ex[0]-.1, ex[0]+.08, ex[1]-.04, ex[1]+.1, 1.38, 2.02, alu, .03)
for k in range(17): box(ex[0]-.09, ex[0]+.07, ex[1]-.048, ex[1]-.04, 1.42+k*.034, 1.435+k*.034, steel, .002)
for dx in (-.055, .035):
    for z in (1.42, 1.98): cyl((ex[0]+dx, ex[1]-.06, z), .026, .05, brass, "y")
cyl((uc-.03, fy+.12, 1.76), .095, .52, steel, bevel=.04)          # corps de chauffe (appoint)
cyl((uc-.03, fy+.12, 2.04), .06, .07, red)
cyl((uc-.03, fy+.12, 1.5), .06, .05, brass)
def circulator(x, z):
    cyl((x, fy+.07, z), .105, .1, dark, "y", bevel=.02)
    cyl((x, fy, z), .082, .06, red, "y", bevel=.015)
    cyl((x, fy-.035, z), .045, .012, steel, "y")
    cyl((x, fy-.045, z), .016, .012, dark, "y")
    box(x-.11, x+.11, fy+.06, fy+.12, z-.045, z+.045, mat("fonte", (60,62,66), .5, .6), .015)
pump1, pump2 = (ux1-.21, 1.83), (ux1-.21, 1.54)
circulator(*pump1); circulator(*pump2)
vx, vz = uc-.03, 1.2                                        # vanne 3 voies
tube([(vx-.17, fy, vz), (vx+.17, fy, vz)], .048, brass)
tube([(vx, fy, vz), (vx, fy, vz-.15)], .046, brass)
for dx in (-.16, .16): cyl((vx+dx, fy, vz), .064, .05, brass, "x", 6)
cyl((vx, fy, vz-.14), .064, .045, brass, "z", 6)
box(vx-.08, vx+.08, fy-.07, fy+.06, vz+.055, vz+.2, dark, .025)
box(vx-.082, vx+.082, fy-.075, fy+.062, vz+.16, vz+.2, red, .012)
cyl((ux1-.14, uy1-.17, 1.24), .1, .14, red, "y", bevel=.045)  # vase d'expansion
for pts in ([(ex[0]-.055, fy+.0, 1.98), (ex[0]-.055, fy, 2.1), (vx-.03, fy, 2.1), (vx-.03, fy+.1, 2.05)],
            [(ex[0]+.035, fy, 1.42), (ex[0]+.035, fy, 1.3), (vx-.17, fy, 1.2)],
            [(vx+.17, fy, vz), (pump2[0], fy+.09, vz), (pump2[0], fy+.09, 1.5)],
            [(pump2[0], fy+.09, 1.58), (pump2[0], fy+.09, 1.8)],
            [(pump1[0], fy+.09, 1.88), (pump1[0], fy+.09, 2.08), (ux1-.1, fy+.1, 2.08)],
            [(vx, fy, vz-.15), (vx, fy, .98), (vx+.2, ty-.2, .9)],
            [(uc-.03, fy+.12, 1.48), (uc-.03, fy+.12, 1.36), (vx+.09, fy+.05, 1.24)]):
    tube(fillet(pts, .05), .024, copper)
box(ux0+.1, ux0+.42, uy0-.012, uy0, 1.07, 1.19, dark, .008)   # régulateur
box(ux0+.12, ux0+.3, uy0-.018, uy0-.012, 1.09, 1.17, mat("ecran", (120,210,235), .2, emit=(90,200,235), es=1.6))

for o in set(col.objects)-before:
    o.location.z *= KZ; o.scale.z *= (KZ if o.rotation_euler.x == 0 and o.rotation_euler.y == 0 else 1)
def kz(p): return (p[0], p[1], p[2]*KZ)
paths["prim"] = [kz(p) for p in ((ex[0]+.035, fy, 1.42), (ex[0]+.035, fy, 1.3), (vx-.17, fy, 1.2), (vx, fy, vz))]
paths["ecs"] = [kz(p) for p in [(vx, fy, vz), (vx, fy, .98), (vx+.2, ty-.2, .9)] + coil[::-1]]
paths["dist"] = [kz(p) for p in ((vx+.17, fy, vz), (pump2[0], fy+.09, vz), (pump2[0], fy+.09, 1.8), (pump1[0], fy+.09, 1.88), (pump1[0], fy+.09, 2.08), (ux1-.1, fy+.1, 2.08))]
# ---------- tuyauteries ----------
def run(key, pts, m=redpipe, r=.027):
    paths[key] = fillet(pts); tube(paths[key], r, m)
    for p in (pts[0], pts[-1]): cyl(p, r*1.45, .05, brass, "z")
def circuit(level, top, head_go, head_back, loop_go, loop_back):
    """Du module à la saignée, à plat dans le sol, puis plongée vers le serpentin."""
    z, zr = top-.135, top-(.035 if top else .07)   # étage : vu plus rasant, tuyaux plus hauts
    for name, head, loop_pts, m in (("_go", head_go, loop_go, redpipe), ("_back", head_back, loop_back, pex)):
        sx, sy, _ = loop_pts[0]; x = head[-1][0]
        pts = head + [(x, sy, zr), (CX0-.15, sy, zr), (CX0+.05, sy, z), (sx, sy, z)]
        paths[level+name] = fillet(pts) + loop_pts[1:]
        tube(paths[level+name], .027, m)
g, b = paths.pop("c1_go"), paths.pop("c1_back")
circuit("c1", 0., [(x, uy0+.05, z) for x, z in ((1.97, 1.02), (1.97, .1))],
        [(x, uy0+.05, z) for x, z in ((1.87, 1.02), (1.87, .14))], g, b)
g, b = paths.pop("c2_go"), paths.pop("c2_back")
# étage : montée droite au travers du plafond, puis dans le sol
circuit("c2", Z1, [(1.72, fy+.1, uh*KZ), (1.72, 1.66, uh*KZ+.14), (1.72, 1.66, Z1-.14)],
        [(1.52, fy+.1, uh*KZ), (1.52, 1.46, uh*KZ+.14), (1.52, 1.46, Z1-.14)], g, b)
# liaisons frigorifiques
for key, z, x_in, zin in (("gaz", .66, .66, 1.62), ("liquide", .48, .74, 1.3)):
    pts = [(-1.02, 1.35, z), (x_in, 1.35, z), (x_in, 2.05, z), (x_in, 2.05, zin), (ux0+.02, 2.05, zin)]
    paths[key] = fillet(pts, .07); tube(paths[key], .034, foam_a)
    cyl((-.01, 1.35, z), .055, .05, rubber, "x")

# ---------- unité extérieure ----------
ox0, ox1, oy0, oy1, oz0, oz1 = -2.42, -1.0, 1.1, 1.62, .2, 1.22
box(ox0, ox1, oy0, oy1, oz0, oz1, paint, .045)
fc = (ox0+.55, oy0, (oz0+oz1)/2)
cyl((fc[0], oy0-.004, fc[2]), .43, .02, dark, "y")
for a in (0, 120, 240):
    a = math.radians(a)
    pts = [(0, 0), (.14, -.14), (.36, -.16), (.38, .02), (.22, .1)]
    v = [(fc[0]+x*math.cos(a)-z*math.sin(a), oy0-.022, fc[2]+x*math.sin(a)+z*math.cos(a)) for x, z in pts]
    obj("pale", v, [tuple(range(len(v)))], mat("pale", (84,90,98), .4, .4))
cyl((fc[0], oy0-.04, fc[2]), .1, .04, alu, "y")
for rr in [.11+.04*i for i in range(9)]:
    tube([(fc[0]+rr*math.cos(t/48*2*math.pi), oy0-.055, fc[2]+rr*math.sin(t/48*2*math.pi)) for t in range(49)], .0045, dark, res=2)
for k in range(10):
    a = k*math.pi/5
    tube([(fc[0]+.1*math.cos(a), oy0-.06, fc[2]+.1*math.sin(a)), (fc[0]+.44*math.cos(a), oy0-.06, fc[2]+.44*math.sin(a))], .006, dark, res=2)
for k in range(9): box(ox1-.3, ox1-.08, oy0-.006, oy0, .38+k*.08, .4+k*.08, alu)
for x in (ox0+.14, ox1-.34): box(x, x+.2, oy0-.04, oy1, .08, .2, rubber, .02)
box(-2.75, -.25, .6, 2.05, -.02, .08, concrete, .015)

# ---------- jardin ----------
soil = mat("terre", (84, 62, 44), 1, bump=.8, bscale=30, var=.25, vscale=12)
lawn = mat("pelouse", (74, 108, 40), 1, bump=1., bscale=60, var=.3, vscale=3)
box(-9, 0, -.0, 12, -.62, -.09, soil); box(-9, 0, 0, 12, -.09, -.04, lawn)
box(-9, XR+2, 12, 12.1, -.62, -.04, lawn)
blades = [mat(f"herbe{i}", c, .7) for i, c in enumerate([(92,132,44), (110,148,54), (74,112,38), (128,156,66)])]
def gen_mesh(name, verts, faces, m):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(m); return me
tufts = []
for m in blades:
    v, f = [], []
    for k in range(26):
        x, y = R.uniform(-.09, .09), R.uniform(-.09, .09); h = R.uniform(.05, .11); dx, dy = R.uniform(-.04, .04), R.uniform(-.04, .04)
        n = len(v); v += [(x-.006, y, 0), (x+.006, y, 0), (x+dx, y+dy, h)]; f.append((n, n+1, n+2))
    tufts.append(gen_mesh("touffe", v, f, m))
def inst(me, loc, s=1., rot=None):
    o = bpy.data.objects.new("i", me); col.objects.link(o); o.location = loc; o.scale = (s, s, s)
    o.rotation_euler = rot or (0, 0, R.uniform(0, 6.3)); return o
for _ in range(5200):
    x, y = R.uniform(-6.5, -.04), R.uniform(0, 7)
    if -2.8 < x < -.2 and .55 < y < 2.1: continue
    inst(R.choice(tufts), (x, y, -.045), R.uniform(.8, 1.2))
gravel = [mat(f"gravier{i}", c, .9) for i, c in enumerate([(186,180,170), (158,152,142), (206,202,194)])]
pebbles = []
for m in gravel:
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.035)
    me = bpy.data.meshes.new("caillou"); bm.to_mesh(me); bm.free(); me.materials.append(m); pebbles.append(me)
for _ in range(2200):
    inst(R.choice(pebbles), (R.uniform(-2.72, -.28), R.uniform(.63, 2.02), .085), R.uniform(.5, 1.1), (R.random(), R.random(), R.random()*6))
leafm = [mat(f"feuille{i}", c, .55) for i, c in enumerate([(62,100,38), (80,122,44), (50,84,34), (100,136,58), (126,146,104), (148,164,126)])]
def cluster(m, lw, ll):
    v, f = [], []
    for k in range(150):
        while True:
            p = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))
            if p.length <= 1: break
        u = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))).normalized(); w = u.orthogonal().normalized()
        n = len(v); v += [tuple(p+u*ll), tuple(p+w*lw), tuple(p-u*ll), tuple(p-w*lw)]; f.append((n, n+1, n+2, n+3))
    return gen_mesh("touffe_f", v, f, m)
green = [cluster(m, .08, .16) for m in leafm[:4]]; olive = [cluster(m, .04, .17) for m in leafm[4:]]
for k in range(70):                                  # haie
    x = -7+k*.11
    for z in (.2, .55, .9): inst(R.choice(green), (x+R.uniform(-.06, .06), 6.2+R.uniform(-.2, .2), z), .34)
for cx, cy, cz, rr in ((-6.0, 9, 2.3, 1.5), (-4.3, 10, 2.9, 1.7), (-2.6, 9.3, 2.0, 1.3), (-1.0, 10.5, 2.6, 1.6), (-7.4, 8, 2.0, 1.3)):
    tube([(cx, cy, 0), (cx, cy, cz)], .12, timber)
    for k in range(55):
        d = Vector((R.gauss(0, .45), R.gauss(0, .45), R.gauss(0, .4)))
        inst(R.choice(green), tuple(Vector((cx, cy, cz))+d*rr), rr*R.uniform(.22, .34))
ob = (-3.0, 2.9)
tube([(ob[0], ob[1], 0), (ob[0]+.05, ob[1], .5), (ob[0]-.05, ob[1], .95)], .07, timber)
for k in range(34):
    d = Vector((R.gauss(0, .22), R.gauss(0, .2), R.gauss(0, .17)))
    inst(R.choice(olive), tuple(Vector((ob[0], ob[1], 1.25))+d), R.uniform(.14, .22))
for x, y in ((-2.95, .7), (-.55, 3.3)):              # bornes lumineuses
    cyl((x, y, .17), .045, .36, zinc)
    cyl((x, y, .38), .06, .07, mat("borne", (255,220,160), .5, emit=(255,206,130), es=18 if NIGHT else 0))

# ---------- toiture ----------
RZ = Z1+H+.06
def roof_z(x): return RZ+.30+(x+.7)*.085
poly_prism([(0, RZ), (XR, RZ), (XR, roof_z(XR)-.14), (0, roof_z(0)-.14)], .12, D+.3, wool)
box(0, XR, -.02, .14, RZ, RZ+.14, timber, .006)
for k in range(12): box(.3+k*.62, .42+k*.62, -.06, .1, RZ+.14, RZ+.3, timber, .008)
ang = -math.atan(.085)
for row in range(7):
    y = -.16+row*.24
    x = -.72; i = 0
    while x < XR:
        s = .2
        tube([(x, y, roof_z(x)+row*.085), (x+s, y, roof_z(x+s)+row*.085+.018)], .085, R.choice(tile), res=4)
        x += s-.012
tube([(-.74, -.24, roof_z(-.74)-.09), (XR, -.24, roof_z(XR)-.09)], .06, zinc)
poly_prism([(-.72, roof_z(-.72)-.15), (XR, roof_z(XR)-.15), (XR, roof_z(XR)-.08), (-.72, roof_z(-.72)-.08)], -.16, D+.3, timber)

# ---------- ciel, lumières, caméra ----------
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree
bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sep.inputs[0])
ramp = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(sep.outputs["Z"], ramp.inputs[0])
e = ramp.color_ramp.elements
e[0].position = 0; e[1].position = .45
e[0].color = (.012, .02, .045, 1) if NIGHT else (.56, .72, .9, 1)
e[1].color = (.002, .004, .014, 1) if NIGHT else (.14, .33, .72, 1)
out_col = ramp.outputs["Color"]
def mix(a, fac, colb):
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; nt.links.new(a, m.inputs[6]); m.inputs[7].default_value = colb
    nt.links.new(fac, m.inputs[0]); return m.outputs[2]
def noise_fac(scale, lo, hi, stretch):
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 8; n.inputs["Roughness"].default_value = .62
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = lo; r.inputs["From Max"].default_value = hi
    nt.links.new(n.outputs["Fac"], r.inputs["Value"]); return r.outputs["Result"]
if NIGHT: out_col = mix(out_col, noise_fac(330, .74, .78, (1, 1, 1)), (1.6, 1.7, 2.0, 1))
else: out_col = mix(out_col, noise_fac(3.2, .5, .72, (1, 1, 2.6)), (.95, .96, .98, 1))
nt.links.new(out_col, bg.inputs["Color"]); bg.inputs["Strength"].default_value = 1.0

def light(kind, loc, energy, color, size=1., rot=(0, 0, 0)):
    l = bpy.data.lights.new("l", kind); l.energy = energy; l.color = color
    if kind == "AREA": l.size = size
    if kind == "SUN": l.angle = .05
    if kind == "POINT": l.shadow_soft_size = size
    o = bpy.data.objects.new("l", l); col.objects.link(o); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False; return o
if NIGHT:
    light("SUN", (0, 0, 9), .25, (.45, .56, 1.), rot=(math.radians(48), math.radians(-25), 0))
    for z0 in (0., Z1):
        for x in (1.9, 4.3, 6.2): light("AREA", (x, 1.1, z0+H-.06), 16, (1., .82, .6), .25)
        light("AREA", (3.4, -.5, z0+1.7), 8, (1., .86, .7), 1.6, (math.radians(90), 0, 0))
    for x, y in ((-2.95, .7), (-.55, 3.3)): light("POINT", (x, y-.02, .47), 14, (1., .72, .4), .06)
    light("POINT", (-4.5, 4.5, 1.2), 30, (1., .75, .45), .2)
else:
    light("SUN", (0, 0, 9), 2.6, (1., .95, .86), rot=(math.radians(50), math.radians(-32), 0))
    for z0 in (0., Z1):
        light("AREA", (3.4, -.6, z0+1.6), 24, (.95, .97, 1.), 2.2, (math.radians(90), 0, 0))
        light("AREA", (3.6, 1.2, z0+H-.06), 16, (1., .96, .9), 1.4)
light("AREA", ((ux0+ux1)/2, .9, 1.6), 5 if NIGHT else 3, (1., .95, .9), .6, (math.radians(90), 0, 0))

cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); col.objects.link(co); sc.camera = co
DIST, CAMZ = 17.0, 7.1
co.location = (1.35, -DIST, CAMZ); co.rotation_euler = (math.pi/2, 0, 0)
cam.sensor_width = 36; VIEW = 9.7
cam.lens = 36*DIST/VIEW
sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
cam.shift_y = (3.0-CAMZ)/VIEW
sc.render.resolution_percentage = PCT
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = SPP; sc.cycles.use_denoising = True
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03
sc.cycles.max_bounces = 5
sc.view_settings.view_transform = "Khronos PBR Neutral"
sc.view_settings.exposure = .4 if NIGHT else 0
sc.render.image_settings.file_format = "PNG"
OUT = os.environ.get("OUT", "/tmp/decor3d"); os.makedirs(OUT, exist_ok=True)
sc.render.filepath = f"{OUT}/{MODE}.png"
bpy.context.view_layer.update()
def proj(p):
    v = world_to_camera_view(sc, co, Vector(p)); return [round(v.x*1600, 1), round((1-v.y)*1200, 1)]
pts = {k: [proj(p) for p in v] for k, v in paths.items()}
anchors = {"fan": proj((fc[0], oy0-.06, fc[2])), "fan_r": abs(proj((fc[0]+.42, oy0-.06, fc[2]))[0]-proj((fc[0], oy0-.06, fc[2]))[0]),
 "ext": proj(((ox0+ox1)/2, oy0, oz1)), "corps": proj(kz((uc-.03, fy, 1.76))), "ech": proj(kz((ex[0], fy, 1.7))),
 "p1": proj(kz((pump1[0], fy-.05, pump1[1]))), "p2": proj(kz((pump2[0], fy-.05, pump2[1]))), "v3v": proj(kz((vx, fy-.07, vz))),
 "ecs": proj(kz((uc, uy0, .55))), "c1": proj((5.2, .6, 0)), "c2": proj((5.2, .6, Z1))}
json.dump({"paths": pts, "anchors": anchors}, open(f"{OUT}/geo.json", "w"))
bpy.ops.render.render(write_still=True)
