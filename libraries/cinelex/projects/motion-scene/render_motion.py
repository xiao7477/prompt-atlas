import bpy, bmesh, math, os, json, random
from mathutils import Vector, Matrix

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL = os.environ.get('MOTION_MODEL_PATH', os.path.join(PROJECT_ROOT, 'assets/creative-presets/motion-v1/model-assets/ara3d/exports/Detective.glb'))
SCRATCH = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('MOTION_RENDER_OUTPUT', os.path.join(PROJECT_ROOT, 'outputs/motion-scene'))
MODE = os.environ.get('MOTION_RENDER_MODE', 'still')
random.seed(3107)

# Clear startup scene and orphaned data.
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for datablock in list(datablocks):
        if datablock.users == 0: datablocks.remove(datablock)


def lin(v):
    v=v/255.0
    return v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4

def color(hexstr, alpha=1.0):
    h=hexstr.lstrip('#')
    return (lin(int(h[0:2],16)),lin(int(h[2:4],16)),lin(int(h[4:6],16)),alpha)

def material(name, hx, rough=.62, metal=0.0, emission=None, emission_strength=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=color(hx); m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    if bs is None: bs=m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value=color(hx)
    bs.inputs['Roughness'].default_value=rough; bs.inputs['Metallic'].default_value=metal
    if emission:
        if 'Emission Color' in bs.inputs: bs.inputs['Emission Color'].default_value=color(emission)
        elif 'Emission' in bs.inputs: bs.inputs['Emission'].default_value=color(emission)
        if 'Emission Strength' in bs.inputs: bs.inputs['Emission Strength'].default_value=emission_strength
    return m

M={}
M['asphalt']=material('Wet slate asphalt','#252F3A',.22,.28)
M['cobble']=[material('Cobble %02d'%i,h,.34,.18) for i,h in enumerate(['#51575A','#454C53','#5D5B56','#3B454D','#68615A','#4D5657'])]
M['curb']=material('Worn basalt curb','#39444A',.38,.14)
M['left_wall']=material('Dusty rose plaster','#705C59',.79)
M['left_wall_light']=material('Sun faded rose plaster','#806965',.82)
M['right_wall']=material('Deep teal plaster','#29464A',.76)
M['far_wall']=material('Ochre stone','#8B765F',.78)
M['stone']=material('Warm limestone','#C2A782',.55)
M['stone_dark']=material('Aged limestone','#806B57',.72)
M['trim']=material('Muted brass trim','#A98858',.32,.68)
M['iron']=material('Forged iron','#17252D',.27,.72)
M['wood']=material('Dark stained oak','#312D2C',.56,.08)
M['glass_warm']=material('Dim amber interior glass','#3B2E27',.22,.08,'#D88A55',.10)
M['display']=material('Teal ceramic display','#31515A',.30,.18)
M['glass_cool']=material('Window blue glass','#27515A',.22,.38,'#327D8D',.16)
M['glass_dark']=material('Window dark glass','#182B36',.2,.55,'#254653',.08)
M['awning']=material('Canvas awning','#9C563F',.76)
M['pot']=material('Terracotta planters','#8C523E',.74)
M['leaf']=material('Olive leaves','#32463A',.72)
M['leaf_light']=material('Leaf highlights','#596347',.72)
M['water']=material('Shallow rainwater','#354852',.11,.62)
M['lamp_glow']=material('Warm lamp glass','#F5B96C',.24,.05,'#FFC36F',5.0)
M['blue_glow']=material('Blue lamp glass','#8FD3DB',.2,.18,'#71C4D3',3.4)
M['sky']=material('Distant blue night','#1B2937',.88)

ASSETS=os.path.join(SCRATCH,'assets')

def image_node(nodes, path, colorspace, projection='FLAT'):
    img=bpy.data.images.load(path,check_existing=True)
    img.colorspace_settings.name=colorspace
    node=nodes.new('ShaderNodeTexImage'); node.image=img; node.projection=projection
    node.extension='REPEAT'; node.interpolation='Linear'
    return node

def pbr_material(name, stem, tint='#FFFFFF', box_projected=False, uv_scale=(1.0,1.0,1.0)):
    m=bpy.data.materials.new(name); m.diffuse_color=color(tint); m.use_nodes=True
    nodes=m.node_tree.nodes; links=m.node_tree.links; nodes.clear()
    out=nodes.new('ShaderNodeOutputMaterial'); out.location=(760,80)
    bs=nodes.new('ShaderNodeBsdfPrincipled'); bs.location=(520,80); bs.inputs['Roughness'].default_value=.76
    tc=nodes.new('ShaderNodeTexCoord'); tc.location=(-850,120)
    mapping=nodes.new('ShaderNodeMapping'); mapping.location=(-650,120); mapping.inputs['Scale'].default_value=uv_scale
    links.new(tc.outputs['Generated' if box_projected else 'UV'],mapping.inputs['Vector'])
    diff=image_node(nodes,os.path.join(ASSETS,stem+'_diff_1k.jpg'),'sRGB','BOX' if box_projected else 'FLAT'); diff.location=(-420,300)
    if box_projected and 'Blend' in diff.inputs: diff.inputs['Blend'].default_value=.16
    links.new(mapping.outputs['Vector'],diff.inputs['Vector'])
    if tint!='#FFFFFF':
        mul=nodes.new('ShaderNodeMixRGB'); mul.blend_type='MULTIPLY'; mul.inputs[0].default_value=1.0; mul.inputs[2].default_value=color(tint); mul.location=(-120,300)
        links.new(diff.outputs['Color'],mul.inputs[1]); links.new(mul.outputs['Color'],bs.inputs['Base Color'])
    else: links.new(diff.outputs['Color'],bs.inputs['Base Color'])
    rough=image_node(nodes,os.path.join(ASSETS,stem+'_rough_1k.jpg'),'Non-Color'); rough.location=(-390,-20)
    links.new(mapping.outputs['Vector'],rough.inputs['Vector']); links.new(rough.outputs['Color'],bs.inputs['Roughness'])
    normal=image_node(nodes,os.path.join(ASSETS,stem+'_normal_1k.jpg'),'Non-Color'); normal.location=(-390,-260)
    links.new(mapping.outputs['Vector'],normal.inputs['Vector'])
    normal_map=nodes.new('ShaderNodeNormalMap'); normal_map.location=(180,-180); normal_map.inputs['Strength'].default_value=.30
    links.new(normal.outputs['Color'],normal_map.inputs['Color']); links.new(normal_map.outputs['Normal'],bs.inputs['Normal'])
    links.new(bs.outputs['BSDF'],out.inputs['Surface'])
    return m

# CC0 Poly Haven maps add real roughness, seams and surface relief to the street set.
M['pavers']=pbr_material('CC0 worn cobblestone PBR','cobblestone_floor_05','#A3B1BD',False,(1,1,1))
M['left_wall']=pbr_material('CC0 worn plaster, muted rose tint','worn_plaster_wall','#A89B93',True,(5.8,5.8,5.8))
M['left_wall_light']=pbr_material('CC0 worn plaster, sandstone tint','worn_plaster_wall','#C4B39B',True,(5.8,5.8,5.8))
M['right_wall']=pbr_material('CC0 worn plaster, deep teal tint','worn_plaster_wall','#8CA2A0',True,(5.8,5.8,5.8))
M['far_wall']=pbr_material('CC0 worn plaster, ochre tint','worn_plaster_wall','#D2C0A3',True,(5.8,5.8,5.8))


def cube(name, loc, dims, mat, bevel=0.0, bevel_segments=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat: o.data.materials.append(mat)
    if bevel>0:
        b=o.modifiers.new('Soft worn edges','BEVEL'); b.width=bevel; b.segments=bevel_segments
        b.profile=.5
        n=o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL'); n.keep_sharp=True
    return o

def cylinder(name, loc, radius, depth, mat, vertices=12, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    o=bpy.context.object; o.name=name
    if mat: o.data.materials.append(mat)
    if bevel>0:
        b=o.modifiers.new('Rounded rim','BEVEL'); b.width=bevel; b.segments=2
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o

def ico(name, loc, scale, mat, subdivisions=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=1, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    if mat: o.data.materials.append(mat)
    return o

def sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    for poly in o.data.polygons: poly.use_smooth=True
    if mat: o.data.materials.append(mat)
    return o

def curve(name, pts, mat, bevel=.035, resolution=2):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.resolution_u=resolution; c.bevel_depth=bevel; c.bevel_resolution=2
    s=c.splines.new('POLY'); s.points.add(len(pts)-1)
    for p,co in zip(s.points,pts): p.co=(co[0],co[1],co[2],1)
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o)
    if mat: c.materials.append(mat)
    return o

# Street bed and raised edges.
cube('Rain-dark street bed',(0,0,-.16),(6.5,25,.25),M['asphalt'],.06,3)
for side in (-1,1):
    cube('Raised stone curb',(side*2.98,0,-.025),(.34,25,.25),M['curb'],.035,2)

# UV-mapped CC0 paving material replaces toy-like individual bricks.
road_mesh=bpy.data.meshes.new('PBR cobbled street mesh')
road_mesh.from_pydata([(-3.08,-12.5,-.025),(3.08,-12.5,-.025),(3.08,12.5,-.025),(-3.08,12.5,-.025)],[],[(0,1,2,3)])
uv=road_mesh.uv_layers.new(name='UVMap')
for i,coord in enumerate(((0,0),(3.05,0),(3.05,12.5),(0,12.5))): uv.data[i].uv=coord
road=bpy.data.objects.new('Real worn cobblestone road',road_mesh); bpy.context.collection.objects.link(road); road.data.materials.append(M['pavers'])

# Long, narrow street-facing facades. The side walls are broken into blocks for depth.
cube('Left plaster facade',(-3.24,3.1,4.25),(.52,9.2,8.5),M['left_wall'],.06,3)
cube('Left distant facade',(-3.24,11.0,4.8),(.52,7.6,9.6),M['far_wall'],.05,2)
cube('Right shop facade',(3.24,2.5,4.15),(.52,8.4,8.3),M['right_wall'],.06,3)
cube('Right distant facade',(3.24,10.5,4.8),(.52,8.6,9.6),M['left_wall_light'],.05,2)
# Rooflines, cornices, pilasters, and low stone bases.
for side,wallmat in [(-1,M['stone']),(1,M['stone_dark'])]:
    x=side*2.94
    for yy in (-1.25,5.85,12.4):
        cube('Facade pilaster',(x,yy,4.1),(.18,.20,8.0),wallmat,.045,3)
    for yy in (3.0,10.8):
        cube('Projecting cornice',(side*3.04,yy,7.55),(.5,8.7,.26),M['stone'],.055,3)
    cube('Stone base course',(side*2.99,2.9,.38),(.20,8.9,.68),M['stone_dark'],.035,2)

# Tall windows and shutters, three floors deep on each facade.
for side in (-1,1):
    x=side*2.91
    for yy in (-.45,2.7,5.85,9.0,12.1):
        for zz in (2.25,4.75,6.75):
            pane_mat=M['glass_warm'] if random.random()<.22 else (M['glass_cool'] if random.random()<.20 else M['glass_dark'])
            width=random.choice([.94,1.08,1.18]); height=1.43 if zz<6 else 1.25
            # glass inset, frame, sill and lintel
            cube('Recessed luminous sash',(x,yy,zz),(.09,width,height),pane_mat,.025,2)
            for dy in (-width/2-.07,width/2+.07):
                cube('Window jamb',(x-side*.07,yy+dy,zz),(.17,.12,height+.24),M['stone'],.025,2)
            for dz in (-height/2-.07,height/2+.07):
                cube('Window head / sill',(x-side*.07,yy,zz+dz),(.22,width+.28,.13),M['stone'],.025,2)
            cube('Window mullion',(x-side*.12,yy,zz),(.10,.055,height),M['wood'],.012,1)
            # Subtle projecting wrought-iron rail and brackets.
            if zz in (4.75,6.75) and yy in (-.45,5.85,9.0):
                cube('Balcony slab',(side*2.74,yy,.18+zz),(.46,1.45,.13),M['stone_dark'],.035,2)
                for dy in (-.65,.65):
                    cube('Balcony iron upright',(side*2.50,yy+dy,zz+.47),(.045,.045,.78),M['iron'],.018,2)
                cube('Balcony rail',(side*2.50,yy,zz+.83),(.055,1.36,.06),M['trim'],.02,2)
                for i in range(5):
                    cube('Baluster',(side*2.50,yy-.52+i*.26,zz+.34),(.035,.035,.55),M['iron'],.012,1)

# Ground-floor boutique windows, door, and striped canvas awning on the right.
for yy in (-.9,.9):
    cube('Boutique display window',(2.91,yy,1.55),(.09,1.42,2.42),M['glass_warm'],.04,3)
    for dy in (-.76,.76): cube('Boutique brass jamb',(2.82,yy+dy,1.55),(.17,.10,2.58),M['trim'],.025,2)
    for zz in (.28,2.82): cube('Boutique brass lintel',(2.82,yy,zz),(.18,1.62,.12),M['trim'],.025,2)
    cube('Display shelf',(2.63,yy,1.12),(.28,1.13,.075),M['wood'],.025,2)
    for i in range(3):
        sphere('Ceramic display vessel',(2.55,yy-.36+i*.32,1.36),(.09,.09,.15),M['display'])
# Door
cube('Boutique recessed door',(2.90,2.22,1.38),(.12,.82,2.7),M['wood'],.04,3)
cube('Door glass inset',(2.82,2.22,1.76),(.06,.54,1.55),M['glass_cool'],.025,2)
for z in (0.16,2.62): cube('Door brass edge',(2.80,2.22,z),(.10,.92,.11),M['trim'],.02,2)
for y in (1.78,2.66): cube('Door vertical trim',(2.80,y,1.38),(.1,.10,2.56),M['trim'],.02,2)
ico('Door handle',(2.72,1.97,1.25),(.045,.045,.09),M['trim'],2)
# Awning, valance and brackets.
cube('Boutique canopy',(2.56,.15,3.12),(.94,3.6,.14),M['awning'],.035,2)
for i in range(9):
    cube('Awning pleat',(2.12,-1.55+i*.43,3.0),(.14,.10,.31),M['stone'],.025,2)
for yy in (-1.55,1.85):
    curve('Awning iron brace',[(2.93,yy,3.3),(2.50,yy,3.48),(2.12,yy,3.13)],M['iron'],.035)

# A deep stone arch closes the far end and gives the alley a clear vanishing point.
for side in (-1,1):
    cube('Arch pier',(side*2.77,8.55,1.65),(.48,.72,3.3),M['stone'],.09,4)
pts=[]
for i in range(25):
    a=math.pi*i/24
    pts.append((2.78*math.cos(a),8.55,3.3+2.65*math.sin(a)))
curve('Carved limestone arch',pts,M['stone'],.22,3)
curve('Inner arch reveal',[(2.52*math.cos(math.pi*i/24),8.50,3.30+2.35*math.sin(math.pi*i/24)) for i in range(25)],M['stone_dark'],.055,3)
# Distant building and softly lit opening beyond the arch.
cube('Distant worn stone facade',(0,13.0,4.4),(5.8,.5,8.8),M['far_wall'],.04,2)
cube('Distant entry door',(0,12.67,1.52),(1.18,.08,2.95),M['wood'],.055,3)
cube('Distant door inset',(0,12.61,1.78),(.78,.05,2.30),M['glass_warm'],.04,2)
for x in (-.69,.69): cube('Distant entry stone jamb',(x,12.61,1.52),(.12,.12,3.08),M['stone'],.025,2)
cube('Distant entry lintel',(0,12.61,3.06),(1.55,.12,.16),M['stone'],.035,2)
bpy.ops.object.light_add(type='POINT',location=(0,12.0,2.6)); farlight=bpy.context.object; farlight.name='Distant doorway glow'; farlight.data.energy=72; farlight.data.color=(1.0,.60,.30); farlight.data.shadow_soft_size=1.5

# Detailed CC0 street lamps and potted plants from Poly Haven.
def import_cc0_model(path, label, location, scale=1.0, rotation=0.0):
    before=set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    parts=list(set(bpy.context.scene.objects)-before)
    root_obj=bpy.data.objects.new(label+' staging root',None); bpy.context.collection.objects.link(root_obj)
    root_obj.empty_display_type='PLAIN_AXES'; root_obj.location=location; root_obj.scale=(scale,scale,scale); root_obj.rotation_euler[2]=rotation
    for obj in parts:
        matrix=obj.matrix_world.copy(); obj.parent=root_obj; obj.matrix_parent_inverse=Matrix.Identity(4); obj.matrix_world=matrix
        if obj.type=='MESH':
            for poly in obj.data.polygons: poly.use_smooth=True
    return root_obj, parts

LAMP=os.path.join(ASSETS,'models','street_lamp_01','street_lamp_01_1k.gltf')
PLANT=os.path.join(ASSETS,'models','potted_plant_01','potted_plant_01_1k.gltf')
import_cc0_model(LAMP,'CC0 ornate street lamp left',(-2.16,-1.35,0),.78,0.0)
import_cc0_model(LAMP,'CC0 ornate street lamp right',(2.48,4.15,0),.68,math.pi)
for x,y,z,energy in [(-1.93,-1.35,2.88,210),(2.25,4.15,2.52,170)]:
    bpy.ops.object.light_add(type='POINT',location=(x,y,z)); l=bpy.context.object; l.name='Street lamp warm spill'; l.data.energy=energy; l.data.color=(1.0,.54,.29); l.data.shadow_soft_size=1.25
import_cc0_model(PLANT,'CC0 potted plant foreground',(-2.18,-.25,0),.62,math.radians(22))
import_cc0_model(PLANT,'CC0 potted plant by shop',(2.22,-2.05,0),.56,math.radians(-14))
import_cc0_model(PLANT,'CC0 potted plant mid alley',(-2.28,5.95,0),.52,math.radians(35))

# Suspended utility cables with small warm bulbs for scale and depth.
for yy in (-1.6,4.7):
    curve('Overhead street cable',[(-3.1,yy,5.6),(-1.6,yy+.2,5.25),(0,yy+.25,5.1),(1.7,yy+.2,5.25),(3.1,yy,5.6)],M['iron'],.018)
    for x in (-1.7,0,1.7):
        z=5.15+abs(x)*.16
        curve('Bulb cord',[(x,yy+.23,z),(x,yy+.23,z-.25)],M['iron'],.012)
        ico('Suspended warm bulb',(x,yy+.23,z-.32),(.09,.09,.11),M['lamp_glow'],2)
        if x==0:
            bpy.ops.object.light_add(type='POINT',location=(x,yy-.05,z-.35)); l=bpy.context.object; l.name='Cable bulb spill'; l.data.energy=18; l.data.color=(1.0,.59,.28); l.data.shadow_soft_size=.55

# Character imported from the CC0 MakeHuman-based Ara 3D Gen export.
new_before=set(bpy.context.scene.objects)
bpy.ops.import_scene.gltf(filepath=MODEL)
character_parts=list(set(bpy.context.scene.objects)-new_before)
root=bpy.data.objects.new('Character staging root',None); bpy.context.collection.objects.link(root)
root.empty_display_type='PLAIN_AXES'; root.location=(0.0,.55,0.0)
for obj in character_parts:
    matrix=obj.matrix_world.copy(); obj.parent=root; obj.matrix_parent_inverse=Matrix.Identity(4); obj.matrix_world=matrix
    if obj.type=='MESH':
        obj.hide_render=False
        for p in obj.data.polygons: p.use_smooth=True
armatures=[o for o in character_parts if o.type=='ARMATURE']
idle=next((a for a in bpy.data.actions if a.name.lower()=='idle'),None)
if idle and armatures:
    armatures[0].animation_data_create(); armatures[0].animation_data.action=idle

# Lighting: broad soft warm key, cool edge, and low bounce.
bpy.ops.object.light_add(type='AREA', location=(-2.8,-4.2,7.8))
key=bpy.context.object; key.name='Warm cinematic key'; key.data.energy=1180; key.data.shape='DISK'; key.data.size=4.6; key.data.color=(1.0,.62,.40); key.rotation_euler=(math.radians(24),0,math.radians(-18))
bpy.ops.object.light_add(type='AREA', location=(2.3,3.7,6.6))
rim=bpy.context.object; rim.name='Cool alley rim'; rim.data.energy=760; rim.data.shape='DISK'; rim.data.size=4.2; rim.data.color=(.34,.62,1.0); rim.rotation_euler=(math.radians(18),0,math.radians(156))
bpy.ops.object.light_add(type='AREA', location=(0,-5.2,3.4))
fill=bpy.context.object; fill.name='Soft frontal fill'; fill.data.energy=260; fill.data.shape='RECTANGLE'; fill.data.size=4.5; fill.data.size_y=3.0; fill.data.color=(.68,.78,1.0); fill.rotation_euler=(math.radians(15),0,0)
for loc,energy in [((2.35,-.2,2.25),190),((2.35,1.25,2.15),135)]:
    bpy.ops.object.light_add(type='POINT',location=loc); l=bpy.context.object; l.name='Boutique warm interior spill'; l.data.energy=energy; l.data.color=(1.0,.47,.22); l.data.shadow_soft_size=1.35

# Camera and render settings.
cam_data=bpy.data.cameras.new('Cinematic camera'); cam=bpy.data.objects.new('Cinematic camera',cam_data); bpy.context.collection.objects.link(cam)
cam.data.lens=50; cam.data.sensor_width=36; cam.data.dof.use_dof=True; cam.data.dof.focus_object=None; cam.data.dof.focus_distance=8.7; cam.data.dof.aperture_fstop=5.6; cam.data.dof.aperture_blades=7
scene=bpy.context.scene; scene.camera=cam
world=bpy.data.worlds.new('Poly Haven modern evening street ambience'); scene.world=world; world.use_nodes=True
wn=world.node_tree.nodes; wl=world.node_tree.links; wn.clear()
world_out=wn.new('ShaderNodeOutputWorld'); world_out.location=(560,80)
light_path=wn.new('ShaderNodeLightPath'); light_path.location=(-360,-120)
envcoord=wn.new('ShaderNodeTexCoord'); envcoord.location=(-760,180)
envmap=wn.new('ShaderNodeMapping'); envmap.location=(-560,180); envmap.inputs['Rotation'].default_value[2]=1.25
wl.new(envcoord.outputs['Generated'],envmap.inputs['Vector'])
env=wn.new('ShaderNodeTexEnvironment'); env.location=(-350,180); env.image=bpy.data.images.load(os.path.join(ASSETS,'modern_evening_street_1k.hdr'),check_existing=True); env.projection='EQUIRECTANGULAR'
wl.new(envmap.outputs['Vector'],env.inputs['Vector'])
env_bg=wn.new('ShaderNodeBackground'); env_bg.location=(-100,180); env_bg.inputs['Strength'].default_value=.14; wl.new(env.outputs['Color'],env_bg.inputs['Color'])
camera_bg=wn.new('ShaderNodeBackground'); camera_bg.location=(-100,-40); camera_bg.inputs['Color'].default_value=color('#17232E'); camera_bg.inputs['Strength'].default_value=.22
mix=wn.new('ShaderNodeMixShader'); mix.location=(300,80); wl.new(light_path.outputs['Is Camera Ray'],mix.inputs[0]); wl.new(env_bg.outputs['Background'],mix.inputs[1]); wl.new(camera_bg.outputs['Background'],mix.inputs[2]); wl.new(mix.outputs['Shader'],world_out.inputs['Surface'])
scene.render.engine='BLENDER_EEVEE'
scene.eevee.taa_render_samples=48
scene.render.resolution_x=960; scene.render.resolution_y=540; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'; scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'; scene.view_settings.look='AgX - Medium High Contrast'; scene.view_settings.exposure=0.18; scene.view_settings.gamma=1.0
scene.render.image_settings.file_format='PNG'; scene.render.filepath=os.environ.get('MOTION_STILL_OUTPUT',os.path.join(SCRATCH,'preview.png'))

# Static setup shows a balanced full-body subject at the beginning of a push-in.
def look_at(camera, target):
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
cam.location=(0,-8.2,1.63); look_at(cam,(0,.55,1.02))
scene.frame_set(1)

os.makedirs(OUT,exist_ok=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'motion-scene-v2.blend'))

if MODE=='still':
    bpy.ops.render.render(write_still=True)
else:
    os.makedirs(OUT,exist_ok=True)
    fps=(10 if MODE=='batch' else 20); frames=(40 if MODE=='batch' else 80); scene.render.fps=fps; scene.render.resolution_x=640; scene.render.resolution_y=360; scene.render.resolution_percentage=100; scene.eevee.taa_render_samples=24
    scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=os.path.join(SCRATCH,'frames','frame_')
    if MODE=='dolly':
        movements=('dolly-in',)
    elif MODE=='orbit':
        movements=('orbit-left',)
    elif MODE=='batch':
        movements=tuple(item for item in os.environ.get('MOTION_MOVEMENTS','').split(',') if item)
    elif MODE=='full':
        movements=('dolly-in','pan-right')
    else:
        movements=('pan-right',)
    for movement in movements:
        folder=os.path.join(SCRATCH,'frames',movement); os.makedirs(folder,exist_ok=True)
        for stale_frame in os.listdir(folder):
            if stale_frame.startswith('frame_') and stale_frame.endswith('.png'):
                os.remove(os.path.join(folder,stale_frame))
        scene.render.resolution_x=640; scene.render.resolution_y=360; scene.render.resolution_percentage=100
        scene.render.filepath=os.path.join(folder,'frame_')
        scene.frame_start=1; scene.frame_end=frames
        for i in range(frames):
            t=i/(frames-1); ease=t*t*(3-2*t)
            movement_id=movement.removeprefix('motion.')
            cam.location=(0,-8.2,1.63); cam.data.lens=50
            target=(0,.55,1.02); yaw=0.0
            # Camera motion presets are rendered as distinct physical moves in one shared alley.
            if movement_id in ('pan-left','pan-right','whip-pan-left','whip-pan-right'):
                direction=-1 if movement_id.endswith('left') else 1
                amount=(.18 if 'whip' in movement_id else .22)
                yaw=direction*amount*(1-(1-t)**3 if 'whip' in movement_id else ease)
                target=(math.sin(yaw)*8.7,-8.2+math.cos(yaw)*8.7,1.02)
                look_at(cam,target)
            elif movement_id in ('tilt-up','tilt-down'):
                dz=(1 if movement_id.endswith('up') else -1)*1.8*ease
                look_at(cam,(0,.55,1.02+dz))
            elif movement_id in ('roll-clockwise','roll-counterclockwise'):
                look_at(cam,target); cam.rotation_euler.rotate_axis('Z',(1 if movement_id=='roll-clockwise' else -1)*math.tau*ease)
            elif movement_id in ('dolly-in','fast-dolly-in','dolly-out','fast-dolly-out'):
                sign=1 if movement_id.endswith('in') else -1
                power=3.0 if 'fast' in movement_id else 2.1
                cam.location.y += sign*power*ease; look_at(cam,target)
            elif movement_id in ('truck-left','truck-right','slider-reveal','side-tracking','pass-by'):
                sign=-1 if movement_id.endswith('left') else 1
                if movement_id=='slider-reveal': sign=1
                cam.location.x=sign*2.2*ease; look_at(cam,target)
            elif movement_id in ('pedestal-up','pedestal-down','crane-up','crane-down','drone-rise-reveal'):
                sign=1 if movement_id.endswith('up') or movement_id.endswith('reveal') else -1
                cam.location.z+=sign*(2.4 if movement_id.startswith('crane') or movement_id.startswith('drone') else 1.4)*ease; look_at(cam,target)
            elif movement_id in ('arc-left','arc-right','orbit-180-cw','orbit-180-ccw','orbit-360-cw','orbit-360-ccw','spiral-up'):
                if movement_id.startswith('arc-'): angle=(-.55 if movement_id.endswith('left') else .55)*ease
                elif movement_id.startswith('orbit-180'): angle=(math.pi/2-math.pi*ease) if movement_id.endswith('ccw') else (-math.pi/2+math.pi*ease)
                elif movement_id.startswith('orbit-360'): angle=(-math.tau if movement_id.endswith('ccw') else math.tau)*ease
                else: angle=math.tau*ease
                radius=(2.8 if movement_id.startswith('orbit-180') else (7.8 if movement_id.startswith('orbit') else 7.3))
                if movement_id.startswith('orbit-180'): cam.data.lens=35
                cam.location=(math.sin(angle)*radius,-math.cos(angle)*radius,1.63+(1.5*ease if movement_id=='spiral-up' else 0)); look_at(cam,(0,.55,1.02))
            elif movement_id in ('zoom-in','zoom-out','crash-zoom-in','crash-zoom-out'):
                sign=1 if movement_id.endswith('in') else -1
                strength=1.0 if movement_id.startswith('crash') else .45
                cam.data.lens=50*(1+sign*strength*ease); look_at(cam,target)
            elif movement_id in ('rack-focus-near-far','rack-focus-far-near'):
                look_at(cam,target); cam.data.dof.use_dof=True; cam.data.dof.focus_distance=(5.0+7.0*ease if movement_id.endswith('near-far') else 12.0-7.0*ease)
            elif movement_id in ('dolly-zoom-in','dolly-zoom-out'):
                sign=1 if movement_id.endswith('in') else -1
                cam.location.y+=sign*1.7*ease; cam.data.lens=50*(1-sign*.28*ease); look_at(cam,target)
            elif movement_id in ('crane-up','crane-down','drone-forward','drone-backward','fpv-flight','fly-through','follow-behind','front-tracking','chase','steadicam','handheld','body-mounted','pov-walk','drone-forward','drone-backward'):
                if movement_id=='drone-forward':
                    cam.location=(0,-13.0+6.0*ease,5.2-1.1*ease); cam.data.lens=28; look_at(cam,(0,.55,1.02))
                elif movement_id=='drone-backward':
                    cam.location=(0,-8.2-4.2*ease,1.63+3.2*ease); cam.data.lens=32; look_at(cam,(0,.55,1.02))
                elif movement_id=='fpv-flight' or movement_id=='fly-through': cam.location.y+=5.0*ease; cam.location.z+=.4*math.sin(math.pi*ease)
                elif movement_id in ('chase','follow-behind','front-tracking','steadicam'): cam.location.y+=2.0*ease
                elif movement_id=='pov-walk': cam.location.y+=1.5*ease; cam.location.z+=.09*math.sin(t*math.tau*2)
                elif movement_id in ('handheld','body-mounted'): cam.location.x+=.07*math.sin(t*math.tau*7); cam.location.z+=.05*math.sin(t*math.tau*5)
                look_at(cam,target)
            else:
                look_at(cam,target)
            scene.frame_set(round((i/(frames-1))*76.8))
            scene.render.resolution_x=640; scene.render.resolution_y=360; scene.render.resolution_percentage=100
            scene.render.filepath=os.path.join(folder,f'frame_{i:03d}.png')
            bpy.ops.render.render(write_still=True)
    manifest={
        'format':'H.264 MP4, silent, 640x360, 20 fps, 4 seconds',
        'sourceModel':'Ara 3D Gen Detective.glb',
        'sourceModelLicense':'CC0 1.0 MakeHuman character data; exported characters may be used commercially and non-commercially without attribution.',
        'renderEngine':'Blender 5.2.4 LTS EEVEE',
        'scene':'Detailed rain-wet alley with CC0 Poly Haven cobblestone and weathered plaster PBR maps, ornate street-lamp models, potted plants, warm shop windows, limestone arch and one CC0 idle character.',
        'environmentAssets':[{'name':'Modern Evening Street HDRI','license':'CC0','url':'https://polyhaven.com/a/modern_evening_street'},{'name':'Cobblestone Floor 05 PBR','license':'CC0','url':'https://polyhaven.com/a/cobblestone_floor_05'},{'name':'Worn Plaster Wall PBR','license':'CC0','url':'https://polyhaven.com/a/worn_plaster_wall'},{'name':'Street Lamp 01 model','license':'CC0','url':'https://polyhaven.com/a/street_lamp_01'},{'name':'Potted Plant 01 model','license':'CC0','url':'https://polyhaven.com/a/potted_plant_01'}],
        'samples':[
            {'id':'motion.dolly-in','movement':'Slow forward dolly toward the subject; camera position changes, heading stays on subject.','frames':frames},
            {'id':'motion.pan-right','movement':'Camera stays in one position and pans right across the same street; subject travels from right toward left in frame.','frames':frames}
        ],
        'reviewStatus':'awaiting-user-review-before-bulk-production'
    }
    with open(os.path.join(OUT,'samples.json'),'w') as f: json.dump(manifest,f,ensure_ascii=False,indent=2)
