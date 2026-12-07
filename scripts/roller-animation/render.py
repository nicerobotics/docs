"""Run with Blender -b -P render.py -- MESH_DIRECTORY FRAME_DIRECTORY CONFIG STEP [sample seconds...]."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from workshop_tools import ArborPress, CirclipPliers, thin_spanner, socket_key
from cad_appearance import cad_up, edge_drawing, rim_markings, apply_finishes


args = sys.argv[sys.argv.index("--") + 1:]
mesh_dir, frame_dir = map(Path, args[:2])
names = ('plug','single','double')
pulley_count = names.index(args[2])
step = int(args[3])
action = ((1,3,4) if pulley_count == 0 else (1,2,3,4))[step-1]
face_z = -13.5*pulley_count
ring_z = face_z-1.5
shaft_tip_z = face_z-5.15
axial_length = (45,60,80)[pulley_count]
m3_length = 22 if pulley_count == 1 else 35
FPS = 24
PI = math.pi
GRAPHITE = (.038, .038, .038, 1)
PULLEY = GRAPHITE
STEEL = (0.64, 0.68, 0.72, 1)
ORANGE = (1, 0.35, 0.075, 1)
TOOL = (0.21, 0.315, 0.35, 1)
TUBE = (.41,.42,.43,1)
DURATION = {1: 12, 2: 9, 3: 10, 4: 16}

def ease(t, a, b):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)

def mix(a, b, u):
    return a + (b - a) * u

def unit(v):
    return Vector(v).normalized()

def place(obj, position, rotation=(0, 0, 0), scale=(1, 1, 1)):
    obj.hide_render = False
    obj.location = position
    obj.rotation_euler = rotation
    obj.scale = scale
    return obj

def thread_profile(obj, major, pitch, start, finish):
    """Cosmetic ISO pitch helix, local shank points down -Z from the head."""
    import bmesh
    root = major - .48*pitch
    for v in obj.data.vertices:
        radius = math.hypot(v.co.x, v.co.y)
        if v.co.z < start-.04 and radius > root:
            v.co.x *= root/major
            v.co.y *= root/major
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    count = math.floor((start-finish-pitch)/pitch*28)
    previous = []
    for i in range(count+1):
        angle = -2*PI*i/28
        z = start-.5*pitch-i*pitch/28
        crest = root+(major-root)*min(1,i/18,(count-i)/18)
        section = [bm.verts.new((radius*math.cos(angle),radius*math.sin(angle),z+p*pitch))
                   for radius,p in [(root,-.46),(crest,-.065),(crest,.065),(root,.46)]]
        if previous:
            for j in range(3):
                face=bm.faces.new((previous[j+1],section[j+1],section[j],previous[j]))
                face.smooth=True
        previous=section
    bm.to_mesh(obj.data)
    bm.free()


def mesh(name, source, color, axial_screw=False):
    bpy.ops.wm.stl_import(filepath=str(mesh_dir / (source + ".stl")))
    obj = bpy.context.object
    obj.name = name
    obj.color = color
    if axial_screw or source == "short":
        length_ratio = axial_length/10 if axial_screw else .8
        for vertex in obj.data.vertices:
            if vertex.co.z < 0:
                vertex.co.z *= length_ratio
    if source.startswith('m3'):
        thread_profile(obj,1.5,.5,-1.85,-m3_length-1.5)
    elif axial_screw:
        thread_profile(obj,2.5,.8,-axial_length+24,-axial_length)
    elif source=='short':
        thread_profile(obj,2.5,.8,-.3,-8)
    return obj

def stack(gap=0):
    place(hub,(0,0,0))
    for i,pulley in enumerate(pulleys,1):
        place(pulley,(0,0,-i*(13.5+gap)))

def bearings(outer_z=None):
    if outer_z is None:
        outer_z=face_z+2.15
    place(rear_bearing, (0, 0, 24.35), (0, PI/2, 0))
    place(front_bearing, (0, 0, outer_z), (0, PI/2, 0))

# Annular support for the workpiece on the press table.
def support_mesh(name, outside, inside, height, color):
    count = 72
    vertices = [(r*math.cos(2*PI*i/count), r*math.sin(2*PI*i/count), z)
                for r,z in [(outside,0),(outside,height),(inside,height),(inside,0)]
                for i in range(count)]
    faces = [(j*count+i, j*count+(i+1)%count, (j+1)%4*count+(i+1)%count,
              (j+1)%4*count+i) for j in range(4) for i in range(count)]
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.color = color
    return obj

def press(outer_end, u, retract):
    body = pulleys[-1] if outer_end and pulleys else hub
    height = 15.5 if outer_end and pulleys else 26.5
    if outer_end:
        place(body, (0,0,height), (PI,0,0))
    else:
        place(body, (0,0,0))
    if outer_end and not pulleys:
        place(rear_bearing,(0,0,2.15),(0,PI/2,0))
    z = height + 2 - 4.15*u
    place(front_bearing if outer_end else rear_bearing, (0,0,z), (0,PI/2,0))
    tool_base = z + 2 + 13*retract
    place(support, (0,0,-1), scale=(1,1,.25))
    arbor.show(tool_base, (.75*(1-retract)+.25*u))

# A right / left diagonal pair followed by the opposite pair.
HOLES = [(8.8388,8.8388),(-8.8388,-8.8388),(-8.8388,8.8388),(8.8388,-8.8388)]
def bolts(t=None):
    # The screw starts with its whole shank outside the entry face.
    for i, ((x,y), obj) in enumerate(zip(HOLES, cap_screws)):
        start = 3.50 + i*1.0
        enter = 1 if t is None else ease(t,0.95,3.30)
        tighten = 1 if t is None else ease(t,start,start+.90)
        engagement = m3_length+face_z
        distance = (m3_length+19)*(1-enter) + engagement*enter*(1-tighten)
        z = face_z-1.65-distance
        place(obj, (x,y,z), (PI,0,2*PI*engagement/.5*tighten))
        obj.color = ORANGE if t is not None and start <= t <= start+.90 else STEEL

def shaft_and_ring():
    place(shaft, (0,0,26.35), (PI,0,0))
    place(ring, (0,0,ring_z), (0,0,math.radians(-48)))

def animate(step,t):
    for obj in parts:
        obj.hide_render=True
    if step == 1:
        if t < 2 or t >= 10:
            gap = 9 if t < 2 else 9*(1-ease(t,10,11.3))
            stack(gap)
            loose = 13 if t < 2 else 0
            bearings(face_z+2.15-pulley_count*gap-loose)
            rear_bearing.location.z += 2.2*loose
        else:
            outside = t >= 6
            local = t-6 if outside else t-2
            press(outside,ease(local,0.75,2.65),1-ease(local,0.1,0.75)+ease(local,2.75,3.6))
    elif step == 2:
        stack()
        bearings()
        bolts(t)
    elif step == 3:
        stack()
        bearings()
        bolts()
        insert=ease(t,0.7,3.2)
        place(shaft, (0,0,26.35+(36+13.5*pulley_count)*(1-insert)), (PI,0,0))
        approach=ease(t,5.65,7.2)
        spread=1+.13*(ease(t,5.1,5.65)-ease(t,7.2,7.8))
        z=ring_z-13*(1-approach)
        place(ring,(0,0,z),(0,0,math.radians(-48)),(spread,spread,1))
        if t>=3.30:
            engage=ease(t,3.65,4.95)
            leave=ease(t,7.9,8.65)
            offset=Vector((-7*(1-engage)-12*leave,-8*(1-engage)-13*leave,
                           -6*(1-engage)-9*leave))
            if t<8.75:
                clip_pliers.show(z,spread,offset)
    else:
        stack()
        bearings()
        bolts()
        shaft_and_ring()
        slip=ease(t,0.65,2.5)
        place(tube,(0,0,29*(1-slip)))
        for i,(obj,direction) in enumerate(zip(wall_screws,[(1,0,0),(0,-1,0),(-1,0,0),(0,1,0)])):
            start=3.1+i*1.08
            progress=ease(t,start,start+0.87)
            radius=17.5+13*(1-progress)
            dx,dy,_=direction
            orient=Vector(direction).to_track_quat('Z','Y').to_euler()
            if t>=2.7:
                place(obj,(radius*dx,radius*dy,11.5),orient)
            obj.color=ORANGE if start<=t<=start+0.87 else STEEL
        # The STEP flats lie at y=±5.475 on the 3.1–3.2 mm land beyond
        # the ring groove. The 1.6 mm plate is centred on that land.
        if 7.5 <= t < 15.5:
            offset=20*(1-ease(t,7.65,8.9)+ease(t,14.65,15.45))
            place(spanner,(offset,0,shaft_tip_z+1.55))
        if t >= 9.5:
            feed=ease(t,9.75,12.25)
            torque=ease(t,13.05,14.12)
            # Free insertion through the hollow shaft, then a final 90° turn
            # advances 0.2 mm at M5 coarse pitch while the spanner holds still.
            z=shaft_tip_z-(axial_length+8)*(1-feed)-.2*(1-torque)
            rotation=4*PI*feed+PI/2*torque
            place(axial,(0,0,z),(PI,0,rotation))
            axial.color=ORANGE if 13.05<t<14.12 else STEEL
            if 12.25 <= t < 14.65:
                seat_depth=1.75 if not pulley_count else 3.0
                clearance=8*(1-ease(t,12.25,12.95)+ease(t,14.14,14.62))
                place(hex_key,(0,0,z-seat_depth-.05-clearance),(0,0,rotation+2*PI/3))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH'
sh=sc.display.shading
sh.light='STUDIO'
sh.color_type='MATERIAL'
sh.studio_light='studio.sl'
sh.show_cavity=True
sh.cavity_type='WORLD'
sh.cavity_ridge_factor=1.1
sh.cavity_valley_factor=1.25
sh.show_specular_highlight=True
sh.show_object_outline=False
sh.background_type='WORLD'
sc.world=bpy.data.worlds.new('Neutral background')
sc.world.color=(1,1,1)
sc.view_settings.view_transform='Standard'
sc.render.resolution_x,sc.render.resolution_y=960,540
sc.render.resolution_percentage=100
sc.render.fps=FPS
sc.display.render_aa='8'
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.compression=12
hub=mesh('31 mm roller end plug','hub',GRAPHITE)
pulleys=[mesh(f'Pulley {i+1}','pulley',PULLEY) for i in range(pulley_count)]
shaft=mesh(f'Shaft NICE-07-05-00{4+pulley_count}',f'shaft-{pulley_count}',GRAPHITE)
ring=mesh('Retaining ring','ring',(.028,.028,.028,1))
front_bearing=mesh('Pulley bearing','bearing',STEEL)
rear_bearing=mesh('Plug bearing','bearing',STEEL)
cap_screws=[mesh(f'M3 x {m3_length} · {i+1}','m3-22' if pulley_count==1 else 'm3',STEEL) for i in range(4)] if pulley_count else []
wall_screws=[mesh(f'M5 x 8 · {i+1}','short',STEEL) for i in range(4)]
axial=mesh(f'M5 x {axial_length}','axial' if pulley_count else 'short',STEEL,axial_screw=True)
tube=mesh('Roller tube','tube',TUBE)
arbor=ArborPress()
clip_pliers=CirclipPliers()
if action == 4:
    spanner=thin_spanner()
    hex_key=socket_key(4 if pulley_count else 3)
support=support_mesh('Support fixture',15,9.6,4,TOOL)
parts=list(bpy.context.scene.objects)
logo_file=Path(__file__).resolve().parents[2]/'src/assets/logos/nice-text.svg'
overlays={}
for part in [hub,*pulleys,shaft,ring,front_bearing,rear_bearing,tube]:
    overlays[part]=[edge_drawing(part,.047)]
for part,legend in [(hub,'OD-31'),*((pulley,'22T-HTD5M') for pulley in pulleys)]:
    overlays[part].extend(rim_markings(part,legend,logo_file))

fasteners=[*cap_screws,*wall_screws,axial]
apply_finishes(bpy.context.scene.objects,[hub,*pulleys,shaft,ring],[tube,arbor.driver]+([spanner] if action==4 else []),
               [front_bearing,rear_bearing],fasteners)
if action == 4:
    # Mark only the two machined flats outboard of the actual STEP groove.
    land=shaft.data.materials[0].copy()
    shaft.data.materials.append(land)
    local_tip=26.35-shaft_tip_z
    for face in shaft.data.polygons:
        if (face.center.z > local_tip-3.2 and abs(face.normal.y)>.9999
                and abs(abs(face.center.y)-5.475)<.002):
            face.material_index=len(shaft.data.materials)-1
    text=bpy.data.curves.new('Wrench size stamp','FONT')
    text.body='11'
    text.size=4
    text.align_x='CENTER'
    text.align_y='CENTER'
    stamp=bpy.data.objects.new('Stamped wrench size',text)
    bpy.context.collection.objects.link(stamp)
    stamp.parent=spanner
    stamp.rotation_euler.x=PI
    stamp.location=(13,0,-.815)
    text.materials.append(shaft.data.materials[0])
    overlays[spanner]=[stamp]
bpy.ops.object.camera_add()
cam=bpy.context.object
cam.data.type='ORTHO'
cam.data.clip_end=700
sc.camera=cam

from framing import render_sequence

def shot(t):
    if action == 1:
        if t<2: return 'exploded'
        if t<6: return 'press-back'
        if t<10: return 'press-front'
        return 'seated'
    if action == 2:
        return 'screw-entry' if t<3.45 else 'cross-tightening'
    if action == 3:
        if t<3.3: return 'shaft-entry'
        if t<8.75: return 'pliers'
        return 'ring-seated'
    if t<2.7: return 'tube-entry'
    if t<7.5: return 'wall-screws'
    if t<9.5: return 'spanner-seat'
    if t<12.25: return 'axial-entry'
    if t<15.5: return 'counterhold'
    return 'finished'

def view(name,t):
    if name.startswith('press-'):
        return (-.46,-1,.41),(0,0,1)
    if name=='wall-screws':
        theta=-.45-1.5*PI*ease(t,3.1,7.2)
        direction=(math.cos(theta),math.sin(theta),-.45)
        return direction,cad_up(direction)
    directions={'exploded':(.73,-.69,-.90),'seated':(.73,-.69,-.90),
                'screw-entry':(1,-.32,-.43),'cross-tightening':(.20,-.18,-1),
                'shaft-entry':(1,-.3,-.45),'pliers':(.62,-.34,-1.06),
                'ring-seated':(.4,-.36,-1),'tube-entry':(1,-.32,-.38),
                'spanner-seat':(.22,-1,-.85),'counterhold':(.22,-1,-.85),
                'axial-entry':(.3,-1,-.4),'finished':(.8,-.36,-.83)}
    return directions[name],cad_up(directions[name])

def detail(name):
    if name in ('spanner-seat','counterhold'):
        # Focus on the installed ring and exposed shaft end. Keep the complete
        # wrench and the long screw in the adjacent overview.
        direction=(.10,-.87,-1.05)
        return direction,cad_up(direction),[ring,front_bearing]
    if name.startswith('press-'):
        # Show the entire workpiece and the interfaces above and below it.
        subjects=[hub,*pulleys,front_bearing,rear_bearing,arbor.driver,arbor.socket,support]
        return (0,-1,.41),(0,0,1),subjects
    if name=='pliers':
        pins=[o for o in parts if o.name.startswith('Replaceable fine pin')]
        return (.52,-.25,-1),cad_up((.52,-.25,-1)),[hub,*pulleys,shaft,ring,front_bearing,*pins,*cap_screws]
    return None

sc.camera.data.sensor_fit='HORIZONTAL'
def pose(t):
    animate(action,t)
    if action == 4:
        land.diffuse_color=ORANGE if 7.5<=t<8.85 else GRAPHITE
    for screw in fasteners:
        screw.data.materials[0].diffuse_color=screw.color
    for part,marks in overlays.items():
        for mark in marks:
            mark.hide_render=part.hide_render

render_sequence(sc, cam, parts, pose, shot, view, detail,
                DURATION[action]*FPS,FPS,frame_dir/args[2]/str(step),
                [round(float(t)*FPS) for t in args[4:]])
