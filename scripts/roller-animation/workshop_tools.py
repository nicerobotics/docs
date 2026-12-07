"""Illustrative hand-operated arbor press and bent-tip external circlip pliers."""
from math import cos, sin, pi, radians, asin, hypot
import bpy
from mathutils import Vector, Matrix

ENAMEL = (.096, .215, .206, 1)
RIB = (.13, .28, .265, 1)
BLACK = (.08, .091, .10, 1)
STEEL = (.55, .61, .66, 1)
BRIGHT = (.76, .80, .83, 1)
GRIP = (.64, .115, .055, 1)

def smooth_edges(obj, radius):
    mod = obj.modifiers.new('Radiused edges', 'BEVEL')
    mod.width, mod.segments = radius, 4
    mod.limit_method = 'ANGLE'
    normals = obj.modifiers.new('Machined faces', 'WEIGHTED_NORMAL')
    normals.keep_sharp = True
    return obj

def solid(name, verts, faces, color):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.color = color
    return obj

def turned_part(name, profile, color):
    """Turn a closed (radius, z) cross-section, including flat faces at the axis."""
    count = 128
    points, rings, faces = [], [], []
    for radius, z in profile:
        ring = []
        for i in range(count if radius else 1):
            a = 2*pi*i/count
            ring.append(len(points))
            points.append((radius*cos(a),radius*sin(a),z))
        rings.append(ring)
    for lower, upper in zip(rings,rings[1:]):
        for i in range(count):
            j = (i+1) % count
            if len(lower) == 1:
                faces.append((lower[0],upper[j],upper[i]))
            elif len(upper) == 1:
                faces.append((lower[i],lower[j],upper[0]))
            else:
                faces.append((lower[i],lower[j],upper[j],upper[i]))
    obj = solid(name, points, faces, color)
    for face in obj.data.polygons:
        face.use_smooth = abs(face.normal.z) < .995
    return obj


def box(name, xyz, size, radius, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.name, obj.color, obj.dimensions = name, color, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return smooth_edges(obj, radius)

def pin(name, start, end, radius, color, sides=48):
    delta = Vector(end)-Vector(start)
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=delta.length,
                                        location=(Vector(start)+Vector(end))/2)
    obj = bpy.context.object
    obj.name, obj.color = name, color
    obj.rotation_euler = delta.to_track_quat('Z','Y').to_euler()
    return smooth_edges(obj,min(.28,radius*.15))

def ball(name, location, radius, color):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius, location=location)
    obj=bpy.context.object
    obj.name, obj.color = name, color
    for face in obj.data.polygons:
        face.use_smooth=True
    return obj

def casting(name, yz, halfwidth, color, radius):
    n=len(yz)
    vertices=[(x,y,z) for x in (-halfwidth,halfwidth) for y,z in yz]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return smooth_edges(solid(name,vertices,faces,color),radius)

def reveal(objects):
    for obj in objects:
        obj.hide_render=False

class ArborPress:
    def __init__(self):
        before=set(bpy.context.scene.objects)
        # One continuous, load-bearing C casting. The web follows its inner curve.
        profile=[(-12,69),(-12,83),(-8,88),(10,90),(26,88),(39,83),(48,74),
                 (53,62),(55,46),(55,-3),(46,-9),(21,-9),(20,-3),(26,3),
                 (31,12),(33,26),(33,45),(31,56),(27,63),(20,68),(12,70)]
        casting('Arbor press • cast C frame',profile,10,ENAMEL,2.1)
        rib=[(22,82),(34,78),(43,69),(47,56),(48,43),(48,-1),(41,-2),
             (40,40),(39,54),(36,65),(29,72),(20,76)]
        casting('Cast side ribs',rib,11.15,RIB,1.1)
        box('Flared mounting foot',(0,14,-10),(71,98,9),3.4,ENAMEL)
        box('Machined table',(0,3,-5.8),(58,66,4.2),1.6,BLACK)
        pin('Circular anvil',(0,0,-4),(0,0,-1),20,STEEL)
        for x in [-28,28]:
            for y in [-25,54]:
                pin('Foot washer',(x,y,-5.6),(x,y,-4.8),2.75,BLACK)
                pin('Bench bolt',(x,y,-4.8),(x,y,-3.45),2.05,STEEL,6)
        box('Ram guide housing',(0,0,75),(28,25,25),2.6,ENAMEL)
        box('Adjustable guide plate',(0,-13.1,75),(23,2.6,20),1,BLACK)
        for x in [-8,8]:
            for z in [68.5,81.5]:
                pin('Guide plate screw',(x,-14.1,z),(x,-15.4,z),1.5,STEEL,6)
        pin('Pinion bearing',(12,0,76),(16,0,76),7.0,BLACK)
        pin('Lever boss',(15.7,0,76),(23,0,76),5.6,STEEL)
        pin('Lever boss cap',(23,0,76),(24,0,76),3.7,BLACK)
        self.fixed=list(set(bpy.context.scene.objects)-before)
        self.rack=box('Square steel rack',(0,0,0),(10,10,77),.55,STEEL)
        # The silver driver has a shallow relief on its working face, a solid
        # back and a locating spigot. Its shoulder seats against the socket rim.
        self.driver = turned_part('Bearing driver • relieved face and integral spigot', [
            (0,1.15),(8.18,1.15),(8.36,.95),(8.36,.06),(8.42,0),
            (8.80,0),(8.87,.07),(8.87,3.65),(8.62,3.90),(7.25,4.65),
            (7.05,4.75),(4.10,4.75),(4.10,7.25),(3.95,7.40),(0,7.40)
        ],BRIGHT)
        self.socket = turned_part('Ram socket • blind mounting bore', [
            (0,2.80),(4.15,2.80),(4.15,.15),(4.30,0),(6.12,0),
            (6.35,.23),(6.35,3.48),(6.12,3.72),(0,3.72)
        ],BLACK)
        self.teeth=[box('Rack tooth',(0,0,0),(1.15,8,.85),.18,BLACK) for _ in range(22)]
        self.lever=pin('Sliding steel handle',(0,0,-36),(0,0,36),1.45,BRIGHT)
        self.knobs=[ball('Handle stop',(0,0,0),2.9,BLACK) for _ in range(2)]

    def show(self, bottom, stroke):
        reveal(self.fixed+[self.rack,self.driver,self.socket,self.lever]+self.teeth+self.knobs)
        shoulder = bottom+4.75
        self.driver.location=(0,0,bottom)
        self.socket.location=(0,0,shoulder)
        self.rack.location=(0,0,shoulder+3.72+38.5)
        for i,tooth in enumerate(self.teeth):
            tooth.location=(5.0,0,bottom+23+i*2.35)
        center=Vector((19.5,0,76))
        angle=radians(8+44*stroke)
        axis=Vector((0,cos(angle),sin(angle)))
        self.lever.location=center - 19*axis
        self.lever.rotation_euler=axis.to_track_quat('Z','Y').to_euler()
        for knob,sign in zip(self.knobs,(-1,1)):
            knob.location=center+(sign*36-19)*axis

def loft(name, sections, color, sign):
    # Smooth elliptical sections along the forged arm or moulded handle.
    verts=[]
    sides=20
    for x,y,z,w,h in sections:
        for j in range(sides):
            a=2*pi*j/sides
            verts.append((sign*x+w*cos(a),y,z+h*sin(a)))
    n=len(sections)
    faces=[tuple(reversed(range(sides))),tuple(range((n-1)*sides,n*sides))]
    faces += [(k*sides+j,k*sides+(j+1)%sides,(k+1)*sides+(j+1)%sides,(k+1)*sides+j)
              for k in range(n-1) for j in range(sides)]
    o=solid(name,verts,faces,color)
    for f in o.data.polygons:
        f.use_smooth=True
    return o

class CirclipPliers:
    def __init__(self):
        self.arms=[]
        self.neutral_tip=1.951
        self.reach=33
        for sign in (-1,1):
            before=set(bpy.context.scene.objects)
            layer=.75*sign
            # Tip bends toward the ring along Z. The two shanks overlap at the rivet.
            loft('Forged offset jaw and tang',[
                (1.95,33,-3.95,1.04,1.0),(2.06,30.5,-4.3,1.18,1.4),
                (2.7,25,-4.45,1.55,1.72),(3.95,17,-4.65,2.25,2.05),
                (4.4,10,-5.25,3.0,2.05),(2.8,5,-5.5+layer,4.25,1.48),
                (1.5,0,-5.5+layer,5.7,1.43),(2.8,-5,-5.6+layer,4.1,1.55),
                (6.6,-13,-5.9,3.2,1.85),(9,-23,-6.2,2.85,1.9),
                (12,-34,-6.4,2.7,1.8)],BLACK,sign)
            x=sign*self.neutral_tip
            pin('Replaceable fine pin',(x,33,-4.1),(x,33,.55),.61,BRIGHT)
            loft('Contoured dipped grip',[
                (8,-17,-6.1,2.7,2.0),(8.7,-19,-6.2,4.2,3.1),
                (10.2,-23,-6.3,4.35,3.45),(12.7,-33,-6.5,4.5,3.65),
                (15.1,-47,-6.8,4.45,3.8),(16.5,-64,-7.3,4.25,3.7),
                (16.0,-78,-7.8,4.1,3.6),(14.65,-84,-8,3.85,3.45),
                (13.8,-86.4,-8,3.1,2.9),(13.5,-87.8,-8,1.5,1.55),
                (13.4,-88.2,-8,.32,.42)],GRIP,sign)
            arms=list(set(bpy.context.scene.objects)-before)
            self.arms.append((sign,[(o,o.location.copy(),o.rotation_euler.to_matrix().copy()) for o in arms]))
        self.pivot=pin('Polished pivot rivet',(0,0,-8),(0,0,-3),3.7,STEEL)
        self.cap=pin('Recessed pivot screw',(0,0,-8.5),(0,0,-7.9),2.05,BLACK,6)

    def show(self,z,spread,offset):
        # Rotate rigid forged arms about the common pivot. Locate the pins from the
        # two eye centres so they stay engaged as the external ring opens.
        tip_x=self.neutral_tip*spread
        swing=asin(tip_x/hypot(self.neutral_tip,self.reach))-asin(self.neutral_tip/hypot(self.neutral_tip,self.reach))
        yaw=Matrix.Rotation(radians(-48),3,'Z')
        # Orient the entire tool and ring together (including the eye positions).
        tip_y=self.reach*cos(swing)-self.neutral_tip*sin(swing)
        pivot=yaw @ Vector((0,-6.8815*spread-tip_y,0))+Vector((0,0,z))+offset
        for sign,arm in self.arms:
            twist=yaw @ Matrix.Rotation(-sign*swing,3,'Z')
            for obj,base,rotation in arm:
                obj.hide_render=False
                obj.location=pivot+twist@base
                obj.rotation_euler=(twist@rotation).to_euler()
        for obj,dz in [(self.pivot,-5.5),(self.cap,-8.2)]:
            obj.hide_render=False
            obj.location=pivot+Vector((0,0,dz))

def thin_spanner():
    """Single-ended stamped spanner; the 11 mm mouth opens to the left."""
    # A continuous outline keeps the polished cheek faces coplanar and the
    # parallel working faces at y = ±5.5. The back of the throat clears Ø12.
    outline = [(-7.2,5.5), (3.8,5.5), (6.25,2.4), (6.25,-2.4),
               (3.8,-5.5), (-7.2,-5.5), (-7.7,-5.95), (-7.65,-6.7),
               (-6.4,-8.0), (-4.4,-9.2), (-1.4,-10.0), (1.9,-9.95),
               (5.0,-9.1), (7.5,-7.6), (10.1,-5.4), (12.4,-4.2),
               (15.0,-3.85), (54,-3.85)]
    outline.extend((54+3.85*cos(a*pi/20),3.85*sin(a*pi/20)) for a in range(-9,11))
    outline.extend([(15,3.85),(12.4,4.2),(10.1,5.4),(7.5,7.6),(5,9.1),
                    (1.9,9.95),(-1.4,10),(-4.4,9.2),(-6.4,8),(-7.65,6.7),(-7.7,5.95)])
    n=len(outline)
    verts=[(x,y,z) for z in (-.8,.8) for x,y in outline]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    return smooth_edges(solid('11 mm thin open-end wrench',verts,faces,BRIGHT),.15)

def socket_key(across_flats):
    """Bent constant hex section, seated end at the local origin, pointing into +Z."""
    radius=across_flats*.49/cos(pi/6)
    bend_radius=4.5
    path=[(0,0,0), (0,-12,0)]
    for i in range(1,13):
        theta=pi*i/24
        path.append((bend_radius*(1-cos(theta)),-12-bend_radius*sin(theta),theta))
    path.append((34,-12-bend_radius,pi/2))
    verts=[]
    for x,z,theta in path:
        for i in range(6):
            a=(2*i+1)*pi/6
            verts.append((x+radius*cos(a)*cos(theta),radius*sin(a),z+radius*cos(a)*sin(theta)))
    faces=[tuple(range(6)),tuple(reversed(range(len(verts)-6,len(verts))))]
    for j in range(len(path)-1):
        for i in range(6):
            a=6*j+i
            b=6*j+(i+1)%6
            faces.append((a,a+6,b+6,b))
    return smooth_edges(solid(f'{across_flats} mm hex key',verts,faces,BLACK),.08)
